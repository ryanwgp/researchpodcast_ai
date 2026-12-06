"""One-off backlog harvest (DECISIONS D31): fetch the last 91 days, score alignment, fill the pool.

Runs once, in the same container image (on Fargate once AWS is ready; P1). The arXiv API returns at
most 30,000 results per query, so the window is fetched in chunks of `chunk_days`. Papers stopped by
the keyword guard go into the pool with alignment 0, so the pool records every paper it saw.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from .models import CostTracker, ModelClient, ModelConfig
from .profiles import Profile
from .quarantine import QuarantineSink, now_iso
from .selection import keyword_guard
from .selection.coarse import run_coarse
from .selection.pipeline import GUARD_REASON
from .selection.pool import PoolStore, pool_item, profile_version
from .sources.arxiv import ArxivClient, fetch_new_papers

log = logging.getLogger(__name__)


@dataclass
class BackfillReport:
    fetched: int = 0
    guard_stopped: int = 0
    scored: int = 0
    added_to_pool: int = 0
    unlabelled: list[str] = field(default_factory=list)  # in coarse batches that failed; rerun to retry
    cost_usd: float = 0.0
    by_alignment: dict[int, int] = field(default_factory=dict)


def chunks(start: datetime, end: datetime, chunk_days: int) -> list[tuple[datetime, datetime]]:
    out, cur = [], start
    while cur < end:
        nxt = min(cur + timedelta(days=chunk_days), end)
        out.append((cur, nxt))
        cur = nxt
    return out


def backfill(profile: Profile, *, on: date, window_days: int, arxiv: ArxivClient, pool: PoolStore,
             client: ModelClient, config: ModelConfig, quarantine: QuarantineSink, cost: CostTracker,
             run_id: str, chunk_days: int = 30) -> BackfillReport:
    """Harvest first versions submitted in the `window_days` before `on`, score them, add them to the pool.

    Safe to rerun: papers already in the pool are skipped before any model call.
    """
    report = BackfillReport()
    end = datetime.combine(on, time.min, tzinfo=timezone.utc)
    start = end - timedelta(days=window_days)
    seen = set(pool.known_ids())
    papers: list[dict] = []
    for a, b in chunks(start, end, chunk_days):
        got = fetch_new_papers(arxiv, tranche=profile.tranche, categories=profile.arxiv_categories,
                               start=a, end=b, seen_ids=seen, now=datetime.now(timezone.utc))
        for p in got:
            p["intake"] = "backlog_harvest"
            seen.add(p["paper_id"])
        papers += got
        log.info("backfill %s %s..%s: %d papers", profile.tranche, a.date(), b.date(), len(got))
    report.fetched = len(papers)

    guard = {p["paper_id"]: keyword_guard.check(p, profile.arxiv_categories, profile.keyword_guard) for p in papers}
    to_model = [p for p in papers if guard[p["paper_id"]].passed]
    report.guard_stopped = len(papers) - len(to_model)

    coarse = run_coarse(to_model, profile, client=client, config=config, quarantine=quarantine, cost=cost,
                        run_id=run_id)
    report.cost_usd = coarse.cost_usd
    report.unlabelled = coarse.unlabelled
    version = coarse.documents[0]["provenance"]["prompt_version"] if coarse.documents else "n/a"
    pver, stamp = profile_version(profile), now_iso()

    items = []
    for p in papers:
        pid = p["paper_id"]
        if not guard[pid].passed:
            c = {"alignment": 0, "label": "no", "reason": GUARD_REASON}
        elif pid in coarse.labels:
            c = coarse.labels[pid]
            report.scored += 1
        else:
            continue  # batch failed: left out so a rerun scores it
        report.by_alignment[c["alignment"]] = report.by_alignment.get(c["alignment"], 0) + 1
        items.append(pool_item(p, profile.tranche, c, prompt_version=version, profile_ver=pver, scored_at=stamp))
    report.added_to_pool = pool.add(items)
    return report
