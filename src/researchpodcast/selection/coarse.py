"""[2a] Coarse relevance filter: label every guarded-in paper strong / possible / no (DECISIONS D14).

Papers go to the model in batches of title + categories + abstract. The system prompt (prompt
text + profile + watched topics) is identical for every batch of a run, so it can be cached.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date

from ..models import CostTracker, ModelClient, ModelConfig, ModelResponse
from ..profiles import Profile
from ..quarantine import QuarantineSink
from ..schemas import SCHEMA_VERSION, schema_errors
from ..stages.structured import load_prompt, run_structured
from ..validation.rules import v13_coarse_coverage
from .prompting import profile_for_prompt, watched_topics_block
from .scoring import RecencyConfig, age_days, rank_key, score

log = logging.getLogger(__name__)

PROMPT = "relevance/coarse.md"
DEFAULT_BATCH_SIZE = 50
V13_DEFAULT_REASON = "No result returned by the coarse filter; defaulted to alignment 1, possible (rule V13)."
V13_DEFAULT_ALIGNMENT = 1


def label_for(alignment: int) -> str:
    """D31: bands 3-4 are strong, 1-2 possible, 0 no."""
    return "strong" if alignment >= 3 else "possible" if alignment >= 1 else "no"


def _derive_labels(doc: dict) -> None:
    """Fill each result's label from its alignment band. Invalid bands are left for the schema to reject."""
    for r in doc.get("results") or []:
        a = r.get("alignment") if isinstance(r, dict) else None
        if isinstance(a, int) and not isinstance(a, bool) and 0 <= a <= 4:
            r["label"] = label_for(a)


@dataclass
class CoarseOutcome:
    labels: dict[str, dict] = field(default_factory=dict)   # paper_id -> {"alignment", "label", "reason"}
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
    repaired["results"] = [first.get(pid) or {"paper_id": pid, "alignment": V13_DEFAULT_ALIGNMENT,
                                              "label": label_for(V13_DEFAULT_ALIGNMENT), "reason": V13_DEFAULT_REASON}
                           for pid in input_ids]
    return repaired, missing


def run_coarse(papers: list[dict], profile: Profile, *, client: ModelClient, config: ModelConfig,
               quarantine: QuarantineSink, cost: CostTracker, run_id: str,
               watched_topics: list[dict] | None = None, batch_size: int = DEFAULT_BATCH_SIZE) -> CoarseOutcome:
    out = CoarseOutcome()
    if not papers:
        return out
    system, version = build_system_prompt(profile, watched_topics or [])
    batches = []
    for n, start in enumerate(range(0, len(papers), batch_size), 1):
        batch = papers[start:start + batch_size]
        batches.append((f"{run_id}-{profile.tranche}-{n:03d}", batch, batch_user_message(batch)))

    # D8: first attempts go through the Message Batches API (half price) when the client supports it.
    # Retries after a failed check are sent one by one at the normal price; they should be rare.
    first: dict[str, ModelResponse | None] = {}
    stage = config.stage("relevance_coarse")
    if stage.batch_api and hasattr(client, "complete_many"):
        cost.check()
        first = client.complete_many([
            {"custom_id": bid, "model": stage.model, "system": system, "max_tokens": stage.max_tokens,
             "effort": stage.effort, "messages": [{"role": "user", "content": user}]}
            for bid, _, user in batches])
        for resp in first.values():
            if resp is not None:
                spent = config.cost_usd(stage, resp, batched=True)
                cost.add(spent)
                out.cost_usd += spent

    for batch_id, batch, user in batches:
        ids = [p["paper_id"] for p in batch]
        res = run_structured(
            client=client, config=config, stage_key="relevance_coarse", system=system,
            user=user, schema_name="relevance_coarse.schema.json",
            code_fields={"schema_version": SCHEMA_VERSION, "tranche": profile.tranche, "batch_id": batch_id},
            provenance_stage="relevance_filter", prompt_version=version,
            rules=lambda d, ids=ids: v13_coarse_coverage(d, ids), quarantine=quarantine, cost=cost, run_id=run_id,
            transform=_derive_labels, first_response=first.get(batch_id),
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
            out.labels[r["paper_id"]] = {"alignment": r["alignment"], "label": r["label"], "reason": r["reason"]}
    return out


def build_shortlist(papers: list[dict], labels: dict[str, dict], *, on: date, recency: RecencyConfig = RecencyConfig(),
                    size: int = 20, exploration_week: bool = False, reserve_possible: int = 5) -> list[dict]:
    """Papers for the rerank, ordered by score = alignment x recency weight (D31), capped at `size`.

    Papers with alignment 0 or older than the recency window are left out. In an exploration week
    up to `reserve_possible` places are kept for the best-scoring 'possible' papers, because the
    exploration pick must come from them (D15). Each entry is the paper_metadata plus coarse_label,
    coarse_reason, alignment, age_days, score and origin (weekly or backlog).
    """
    entries = []
    for p in papers:
        lab = labels.get(p["paper_id"])
        if not lab or lab["alignment"] == 0:
            continue
        age = age_days(p["published"], on)
        s = score(lab["alignment"], age, recency)
        if s is None:
            continue
        entries.append({**p, "coarse_label": lab["label"], "coarse_reason": lab["reason"], "alignment": lab["alignment"],
                        "age_days": age, "score": s,
                        "origin": "backlog" if p.get("intake") == "backlog_harvest" else "weekly"})
    entries.sort(key=rank_key)
    reserved = []
    if exploration_week:
        reserved = [e for e in entries if e["coarse_label"] == "possible"][:reserve_possible]
    rest = [e for e in entries if e not in reserved][:max(size - len(reserved), 0)]
    chosen = sorted(rest + reserved, key=rank_key)
    strong = sum(1 for e in entries if e["coarse_label"] == "strong")
    if strong > size:
        log.warning("shortlist cap: %d papers with alignment 3-4, %d places; the coarse filter may be matching on words",
                    strong, size)
    return chosen
