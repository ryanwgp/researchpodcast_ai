"""Run one model call that must return a JSON document, with validation, retry and quarantine.

This is the loop described in schemas/README.md ("Retry and quarantine"):
1. Parse the output, fill code-owned fields, validate against the schema, run the stage's rules.
2. On failure, keep the raw output and errors for quarantine, send the errors back, retry
   (at most 3 attempts).
3. On success, quarantine records from earlier attempts are written as repaired_on_retry.
4. After the last failed attempt they are written as failed_after_retries, and the caller
   decides what to do (bad output is never passed on as if it were good).
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..models import CostTracker, ModelClient, ModelConfig, ModelResponse
from ..quarantine import QuarantineSink, now_iso
from ..schemas import SCHEMA_VERSION, schema_errors
from ..validation.rules import RuleError, v8_strip_provenance

log = logging.getLogger(__name__)

PROMPT_DIR = Path(__file__).resolve().parents[3] / "prompts"
MAX_ATTEMPTS = 3
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.S)


def load_prompt(relpath: str) -> tuple[str, str]:
    """Return (prompt text, prompt_version) for a file under /prompts."""
    text = (PROMPT_DIR / relpath).read_text()
    m = re.search(r"prompt_version:\s*(\S+)", text)
    if not m:
        raise ValueError(f"{relpath} has no prompt_version")
    return text, m.group(1)


def parse_json_document(raw: str) -> dict:
    text = raw.strip()
    m = _FENCE.match(text)
    if m:
        text = m.group(1)
    doc = json.loads(text)
    if not isinstance(doc, dict):
        raise ValueError("expected one JSON object")
    return doc


@dataclass
class StructuredResult:
    doc: dict | None                 # valid document, or None after the last failed attempt
    attempts: int
    errors: list[dict] = field(default_factory=list)   # errors of the last attempt
    last_schema_valid: dict | None = None               # last output that passed the schema (rules failed)
    cost_usd: float = 0.0


def run_structured(*, client: ModelClient, config: ModelConfig, stage_key: str, system: str, user: str,
                   schema_name: str, code_fields: dict, provenance_stage: str, prompt_version: str,
                   rules: Callable[[dict], list[RuleError]], quarantine: QuarantineSink, cost: CostTracker,
                   run_id: str, episode_id: str | None = None, max_attempts: int = MAX_ATTEMPTS,
                   transform: Callable[[dict], None] | None = None,
                   first_response: ModelResponse | None = None) -> StructuredResult:
    """first_response: attempt 1's output when it was already obtained through the Batches API."""
    stage = config.stage(stage_key)
    messages: list[dict] = [{"role": "user", "content": user}]
    pending: list[dict] = []
    result = StructuredResult(doc=None, attempts=0)

    for attempt in range(1, max_attempts + 1):
        batched = attempt == 1 and first_response is not None
        if batched:
            resp = first_response  # already counted against the ceiling by the caller
            spent = 0.0
        else:
            cost.check()
            resp = client.complete(model=stage.model, system=system, messages=messages,
                                   max_tokens=stage.max_tokens, effort=stage.effort)
            spent = config.cost_usd(stage, resp)
        cost.add(spent)
        result.cost_usd += spent
        result.attempts = attempt

        errors: list[dict] = []
        doc: dict | None = None
        try:
            doc = parse_json_document(resp.text)
        except (ValueError, json.JSONDecodeError) as e:
            errors.append({"kind": "parse", "message": f"output is not one JSON object: {e}"})
        if doc is not None:
            for note in v8_strip_provenance(doc):
                log.info("%s attempt %d: %s", stage_key, attempt, note)
            doc.update(code_fields)
            if transform is not None:
                transform(doc)  # code-derived fields, e.g. label from alignment (D31)
            doc["provenance"] = {"stage": provenance_stage, "model": stage.model, "prompt_version": prompt_version,
                                 "run_id": run_id, "created_at": now_iso()}
            errors += [{"kind": "schema", "message": m} for m in schema_errors(schema_name, doc)]
            if not errors:
                result.last_schema_valid = doc
                errors += [{"kind": "rule", "rule_id": e.rule_id, "message": e.message} for e in rules(doc)]

        if not errors:
            _flush(pending, "repaired_on_retry", quarantine)
            result.doc, result.errors = doc, []
            return result

        result.errors = errors
        record = {
            "schema_version": SCHEMA_VERSION, "record_id": str(uuid.uuid4()), "stage": provenance_stage,
            "run_id": run_id, "attempt": attempt, "model": stage.model, "prompt_version": prompt_version,
            "target_schema": f"{schema_name}@{SCHEMA_VERSION}", "raw_output": resp.text, "errors": errors,
            "created_at": now_iso(),
        }
        if episode_id:
            record["episode_id"] = episode_id
        pending.append(record)
        log.warning("%s attempt %d/%d failed: %s", stage_key, attempt, max_attempts,
                    "; ".join(e["message"] for e in errors[:5]))
        messages += [
            {"role": "assistant", "content": resp.text},
            {"role": "user", "content": "Your output failed validation:\n"
                + "\n".join(f"- {e.get('rule_id', e['kind'])}: {e['message']}" for e in errors)
                + "\nReturn the full corrected JSON document only."},
        ]

    _flush(pending, "failed_after_retries", quarantine)
    return result


def _flush(pending: list[dict], outcome: str, quarantine: QuarantineSink) -> None:
    for rec in pending:
        rec["outcome"] = outcome
        quarantine.write(rec)
    pending.clear()
