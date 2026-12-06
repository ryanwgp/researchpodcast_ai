"""[2b] Rerank the shortlist and fill the tranche's slots (DECISIONS D14, D15, D20, D26)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date

from ..models import CostTracker, ModelClient, ModelConfig
from ..profiles import Profile
from ..quarantine import QuarantineSink, now_iso
from ..schemas import SCHEMA_VERSION, schema_errors
from ..stages.structured import load_prompt, run_structured
from ..validation.rules import v14_rerank
from .prompting import profile_for_prompt, watched_topics_block

PROMPT = "relevance/rerank.md"


def is_exploration_week(day: date, every: int = 4) -> bool:  # every: config/selection.yaml
    """About one week in four (D15): ISO weeks divisible by `every`. Deterministic, so reruns agree."""
    return day.isocalendar().week % every == 0


@dataclass
class RerankOutcome:
    doc: dict | None
    errors: list[dict] = field(default_factory=list)
    attempts: int = 0
    cost_usd: float = 0.0


def build_system_prompt(profile: Profile, watched_topics: list[dict], exploration_week: bool) -> tuple[str, str]:
    text, version = load_prompt(PROMPT)
    tail = (f"{profile_for_prompt(profile)}\nSlot count: {profile.slots}\n{watched_topics_block(watched_topics)}\n"
            f"Exploration week: {'yes' if exploration_week else 'no'}\n")
    return f"{text}\n{tail}", version


def shortlist_user_message(shortlist: list[dict], previously_covered: set[str]) -> str:
    items = [{
        "paper_id": p["paper_id"], "title": p["title"], "categories": p["categories"], "abstract": p["abstract"],
        "submitted": p["published"][:10], "source": p["source"], "age_days": p["age_days"],
        "alignment": p["alignment"], "score": p["score"],
        "code_signals": p.get("code_signals") or {}, "coarse_label": p["coarse_label"],
        "coarse_reason": p["coarse_reason"], "previously_covered": p["paper_id"] in previously_covered,
    } for p in shortlist]
    return json.dumps({"shortlist": items}, ensure_ascii=False, indent=1)


def run_rerank(shortlist: list[dict], profile: Profile, *, episode_id: str, client: ModelClient,
               config: ModelConfig, quarantine: QuarantineSink, cost: CostTracker, run_id: str,
               exploration_week: bool = False, watched_topics: list[dict] | None = None,
               previously_covered: set[str] = frozenset(),
               selected_elsewhere: set[str] = frozenset()) -> RerankOutcome:
    code_fields = {"schema_version": SCHEMA_VERSION, "episode_id": episode_id, "tranche": profile.tranche}
    if not shortlist:
        _, version = load_prompt(PROMPT)
        # Nothing passed the coarse filter: no model call needed, and an empty slot is a valid result.
        doc = {**code_fields, "selection_mode": "pure_relevance",
               "mode_reason": "No paper passed the coarse filter this week.", "exploration_pick": False,
               "selected": [], "ranked": [], "excluded": [],
               "empty_slots_reason": "No paper passed the coarse filter this week.",
               "provenance": {"stage": "relevance_filter", "model": None, "prompt_version": version,
                              "run_id": run_id, "created_at": now_iso()}}
        assert not schema_errors("rerank.schema.json", doc)
        return RerankOutcome(doc=doc)

    system, version = build_system_prompt(profile, watched_topics or [], exploration_week)
    labels = {p["paper_id"]: p["coarse_label"] for p in shortlist}
    res = run_structured(
        client=client, config=config, stage_key="relevance_rerank", system=system,
        user=shortlist_user_message(shortlist, set(previously_covered)), schema_name="rerank.schema.json",
        code_fields=code_fields, provenance_stage="relevance_filter", prompt_version=version,
        rules=lambda d: v14_rerank(d, shortlist=labels, slots=profile.slots, exploration_week=exploration_week,
                                   selected_elsewhere=set(selected_elsewhere)),
        quarantine=quarantine, cost=cost, run_id=run_id, episode_id=episode_id,
    )
    return RerankOutcome(doc=res.doc, errors=res.errors, attempts=res.attempts, cost_usd=res.cost_usd)


def record_selection(paper: dict, *, episode_id: str, coarse: dict, guard_passed: bool | None,
                     rerank_doc: dict | None) -> dict:
    """Copy this episode's selection result into paper_metadata.selection (code writes it, D19)."""
    sel: dict = {"episode_id": episode_id, "keyword_guard_passed": guard_passed, "coarse_label": coarse["label"],
                 "coarse_alignment": coarse["alignment"], "coarse_reason": coarse["reason"]}
    if rerank_doc is not None:
        chosen = {s["paper_id"]: s for s in rerank_doc["selected"]}
        considered = {r["paper_id"] for r in rerank_doc["ranked"]} | {x["paper_id"] for x in rerank_doc["excluded"]}
        if paper["paper_id"] in chosen:
            s = chosen[paper["paper_id"]]
            sel["rerank"] = {"selected": True, "role": s["role"], "rationale": s["rationale"]}
        elif paper["paper_id"] in considered:
            sel["rerank"] = {"selected": False, "rationale": ""}
    return {**paper, "selection": sel}
