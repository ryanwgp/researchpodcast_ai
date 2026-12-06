"""[2a] Coarse relevance filter: label every guarded-in paper strong / possible / no (DECISIONS D14).

Papers go to the model in batches of title + categories + abstract. The system prompt (prompt
text + profile + watched topics) is identical for every batch of a run, so it can be cached.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from ..models import CostTracker, ModelClient, ModelConfig
from ..profiles import Profile
from ..quarantine import QuarantineSink
from ..schemas import SCHEMA_VERSION, schema_errors
from ..stages.structured import load_prompt, run_structured
from ..validation.rules import v13_coarse_coverage
from .prompting import profile_for_prompt, watched_topics_block

log = logging.getLogger(__name__)

PROMPT = "relevance/coarse.md"
DEFAULT_BATCH_SIZE = 50
V13_DEFAULT_REASON = "No label returned by the coarse filter; defaulted to possible (rule V13)."


@dataclass
class CoarseOutcome:
    labels: dict[str, dict] = field(default_factory=dict)   # paper_id -> {"label", "reason"}
    documents: list[dict] = field(default_factory=list)     # one relevance_coarse document per batch
    defaulted: list[str] = field(default_factory=list)      # papers labelled possible by V13 fallback
    failed_batches: list[str] = field(default_factory=list) # batches with no usable output
    unlabelled: list[str] = field(default_factory=list)     # papers in failed batches
    cost_usd: float = 0.0


def build_system_prompt(profile: Profile, watched_topics: list[dict]) -> tuple[str, str]:
    text, version = load_prompt(PROMPT)
    return f"{text}\n{profile_for_prompt(profile)}\n{watched_topics_block(watched_topics)}\n", version


def batch_user_message(papers: list[dict]) -> str:
    items = [{"paper_id": p["paper_id"], "title": p["title"], "categories": p["categories"],
              "abstract": p["abstract"]} for p in papers]
    return json.dumps({"papers": items}, ensure_ascii=False, indent=1)


def _repair_v13(doc: dict, input_ids: list[str]) -> tuple[dict, list[str]]:
    """Keep the first result for each known paper, in input order; label missing ones possible."""
    first: dict[str, dict] = {}
    for r in doc["results"]:
        if r["paper_id"] in input_ids and r["paper_id"] not in first:
            first[r["paper_id"]] = r
    missing = [pid for pid in input_ids if pid not in first]
    repaired = dict(doc)
    repaired["results"] = [first.get(pid) or {"paper_id": pid, "label": "possible", "reason": V13_DEFAULT_REASON}
                           for pid in input_ids]
    return repaired, missing


def run_coarse(papers: list[dict], profile: Profile, *, client: ModelClient, config: ModelConfig,
               quarantine: QuarantineSink, cost: CostTracker, run_id: str,
               watched_topics: list[dict] | None = None, batch_size: int = DEFAULT_BATCH_SIZE) -> CoarseOutcome:
    out = CoarseOutcome()
    if not papers:
        return out
    system, version = build_system_prompt(profile, watched_topics or [])
    for n, start in enumerate(range(0, len(papers), batch_size), 1):
        batch = papers[start:start + batch_size]
        ids = [p["paper_id"] for p in batch]
        batch_id = f"{run_id}-{profile.tranche}-{n:03d}"
        res = run_structured(
            client=client, config=config, stage_key="relevance_coarse", system=system,
            user=batch_user_message(batch), schema_name="relevance_coarse.schema.json",
            code_fields={"schema_version": SCHEMA_VERSION, "tranche": profile.tranche, "batch_id": batch_id},
            provenance_stage="relevance_filter", prompt_version=version,
            rules=lambda d, ids=ids: v13_coarse_coverage(d, ids), quarantine=quarantine, cost=cost, run_id=run_id,
        )
        out.cost_usd += res.cost_usd
        doc = res.doc
        if doc is None and res.last_schema_valid is not None and all(e.get("rule_id") == "V13" for e in res.errors):
            doc, missing = _repair_v13(res.last_schema_valid, ids)
            assert not schema_errors("relevance_coarse.schema.json", doc)
            out.defaulted += missing
            log.warning("batch %s: %d paper(s) defaulted to possible (V13)", batch_id, len(missing))
        if doc is None:
            out.failed_batches.append(batch_id)
            out.unlabelled += ids
            log.error("batch %s failed after %d attempts; %d papers unlabelled", batch_id, res.attempts, len(ids))
            continue
        out.documents.append(doc)
        for r in doc["results"]:
            out.labels[r["paper_id"]] = {"label": r["label"], "reason": r["reason"]}
    return out


def build_shortlist(papers: list[dict], labels: dict[str, dict], *, size: int = 20,
                    exploration_week: bool = False, reserve_possible: int = 5) -> list[dict]:
    """Papers for the rerank: every 'strong' first, then 'possible', capped at `size`.

    In an exploration week up to `reserve_possible` places are kept for 'possible' papers, because
    the exploration pick must come from them (D15). Within a label, papers keep fetch order: the
    coarse pass gives labels, not a ranking. Each entry is the paper_metadata plus coarse_label and
    coarse_reason.
    """
    def with_label(p):
        return {**p, "coarse_label": labels[p["paper_id"]]["label"], "coarse_reason": labels[p["paper_id"]]["reason"]}

    strong = [with_label(p) for p in papers if labels.get(p["paper_id"], {}).get("label") == "strong"]
    possible = [with_label(p) for p in papers if labels.get(p["paper_id"], {}).get("label") == "possible"]
    keep_possible = min(len(possible), reserve_possible) if exploration_week else 0
    strong_room = max(size - keep_possible, 0)
    chosen = strong[:strong_room]
    chosen += possible[:size - len(chosen)]
    if len(strong) > strong_room:
        log.warning("shortlist cap: %d strong papers, %d kept; the coarse filter may be matching on words",
                    len(strong), strong_room)
    return chosen
