"""Selection for one tranche: keyword guard, coarse filter, shortlist, rerank (build step 1)."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from ..models import CostTracker, ModelClient, ModelConfig
from ..profiles import Profile
from ..quarantine import QuarantineSink, now_iso
from . import keyword_guard
from .coarse import CoarseOutcome, build_shortlist, run_coarse
from .pool import PoolStore, pool_item, profile_version
from .rerank import RerankOutcome, is_exploration_week, record_selection, run_rerank
from .scoring import CONFIG_PATH, RecencyConfig

log = logging.getLogger(__name__)

SHORTLIST_FIELDS = {"coarse_label", "coarse_reason", "alignment", "age_days", "score", "origin"}
GUARD_REASON = "Stopped by the keyword guard: no guard term in title or abstract; not sent to the model."


@dataclass
class TrancheSelection:
    papers: list[dict]                 # paper_metadata with selection filled in (papers in failed batches left out)
    coarse: CoarseOutcome
    shortlist: list[dict]
    rerank: RerankOutcome
    guard_stopped: list[str] = field(default_factory=list)
    exploration_week: bool = False

    @property
    def cost_usd(self) -> float:
        return self.coarse.cost_usd + self.rerank.cost_usd


def select_for_tranche(papers: list[dict], profile: Profile, *, episode_id: str, episode_date: date,
                       client: ModelClient, config: ModelConfig, quarantine: QuarantineSink, cost: CostTracker,
                       run_id: str, watched_topics: list[dict] | None = None,
                       previously_covered: set[str] = frozenset(), selected_elsewhere: set[str] = frozenset(),
                       pool: PoolStore | None = None, config_path: Path = CONFIG_PATH) -> TrancheSelection:
    """Select this week's papers for one tranche.

    Without a pool, only `papers` (this week's fetch) compete. With a pool (D31), this week's papers
    are scored and added to it, and every available pool paper competes on alignment x recency.
    """
    cfg = yaml.safe_load(config_path.read_text())
    guard = {p["paper_id"]: keyword_guard.check(p, profile.arxiv_categories, profile.keyword_guard) for p in papers}
    to_model = [p for p in papers if guard[p["paper_id"]].passed]
    stopped = [p["paper_id"] for p in papers if not guard[p["paper_id"]].passed]
    log.info("%s: %d papers fetched, %d stopped by keyword guard", profile.tranche, len(papers), len(stopped))

    coarse = run_coarse(to_model, profile, client=client, config=config, quarantine=quarantine, cost=cost,
                        run_id=run_id, watched_topics=watched_topics)
    weekly_labels: dict[str, dict] = {}
    for p in papers:
        pid = p["paper_id"]
        if not guard[pid].passed:
            weekly_labels[pid] = {"alignment": 0, "label": "no", "reason": GUARD_REASON}
        elif pid in coarse.labels:
            weekly_labels[pid] = coarse.labels[pid]
        # else: its batch failed; it gets labelled on the next retry pass (D23)

    if pool is not None:
        version = coarse.documents[0]["provenance"]["prompt_version"] if coarse.documents else "n/a"
        pver, stamp = profile_version(profile), now_iso()
        pool.add([pool_item(p, profile.tranche, weekly_labels[p["paper_id"]], prompt_version=version,
                            profile_ver=pver, scored_at=stamp) for p in papers if p["paper_id"] in weekly_labels])
        available = pool.available(profile.tranche, episode_date)
        candidates = [it["paper"] for it in available]
        labels = {it["paper_id"]: {"alignment": it["alignment"], "label": it["label"], "reason": it["reason"]}
                  for it in available}
    else:
        candidates, labels = to_model, coarse.labels

    exploration = profile.tranche == "ml" and is_exploration_week(episode_date, cfg["exploration_every_n_weeks"])
    shortlist = build_shortlist(candidates, labels, on=episode_date, recency=RecencyConfig.load(config_path),
                                size=cfg["shortlist_size"], exploration_week=exploration,
                                reserve_possible=cfg["exploration_reserve"])
    rr = run_rerank(shortlist, profile, episode_id=episode_id, client=client, config=config, quarantine=quarantine,
                    cost=cost, run_id=run_id, exploration_week=exploration, watched_topics=watched_topics,
                    previously_covered=previously_covered, selected_elsewhere=selected_elsewhere)
    if pool is not None and rr.doc is not None:
        pool.apply_rerank(profile.tranche, rr.doc)

    recorded = []
    for p in papers:
        pid = p["paper_id"]
        if pid in weekly_labels:
            recorded.append(record_selection(p, episode_id=episode_id, coarse=weekly_labels[pid],
                                             guard_passed=guard[pid].keyword_guard_passed, rerank_doc=rr.doc))
    weekly_ids = {p["paper_id"] for p in papers}
    for e in shortlist:  # backlog papers considered this week also get this episode's selection recorded
        if e["paper_id"] not in weekly_ids:
            paper = {k: v for k, v in e.items() if k not in SHORTLIST_FIELDS}
            recorded.append(record_selection(paper, episode_id=episode_id, coarse=labels[e["paper_id"]],
                                             guard_passed=None, rerank_doc=rr.doc))
    return TrancheSelection(recorded, coarse, shortlist, rr, stopped, exploration)
