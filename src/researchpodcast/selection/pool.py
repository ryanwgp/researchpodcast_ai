"""Candidate pool: backlog and weekly papers with their alignment, competing for slots (DECISIONS D31).

One item per paper and tranche. The DynamoDB version (D31 section 5) comes with the AWS build;
MemoryPool implements the same rules for tests and local runs. Lifecycle:
- selected by the rerank          -> status 'selected', leaves the pool
- excluded by the rerank          -> status 'excluded', leaves the pool
- ranked but not selected         -> shortlist_appearances + 1; 'retired' at the configured maximum
- older than the recency window   -> no longer returned (DynamoDB TTL deletes it)
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from ..profiles import Profile
from .scoring import RecencyConfig, age_days

AVAILABLE, SELECTED, EXCLUDED, RETIRED = "available", "selected", "excluded", "retired"


def profile_version(profile: Profile) -> str:
    """Short content hash of the profile file, recorded with every score so re-scoring is traceable."""
    return hashlib.sha256(profile.raw_yaml.encode()).hexdigest()[:12]


def pool_item(paper: dict, tranche: str, coarse: dict, *, prompt_version: str, profile_ver: str, scored_at: str) -> dict:
    """The D31 pool item for one paper. `paper` is its paper_metadata (kept whole in memory; S3 in AWS)."""
    return {
        "paper_id": paper["paper_id"], "tranche": tranche, "paper": paper, "submitted": paper["published"],
        "alignment": coarse["alignment"], "label": coarse["label"], "reason": coarse["reason"],
        "prompt_version": prompt_version, "profile_version": profile_ver, "scored_at": scored_at,
        "status": AVAILABLE, "shortlist_appearances": 0,
    }


class PoolStore(Protocol):
    def add(self, items: list[dict]) -> int: ...
    def available(self, tranche: str, on: date) -> list[dict]: ...
    def apply_rerank(self, tranche: str, rerank_doc: dict) -> None: ...
    def known_ids(self) -> set[str]: ...


@dataclass
class MemoryPool:
    recency: RecencyConfig = field(default_factory=RecencyConfig)
    max_appearances: int = 4
    items: dict[tuple[str, str], dict] = field(default_factory=dict)

    @classmethod
    def from_config(cls, path=None) -> "MemoryPool":
        import yaml

        from .scoring import CONFIG_PATH
        path = path or CONFIG_PATH
        return cls(RecencyConfig.load(path), int(yaml.safe_load(path.read_text())["max_shortlist_appearances"]))

    def add(self, items: list[dict]) -> int:
        """Insert new items. An existing paper keeps its status and appearance count (never re-opened)."""
        added = 0
        for it in items:
            key = (it["paper_id"], it["tranche"])
            if key not in self.items:
                self.items[key] = dict(it)
                added += 1
        return added

    def available(self, tranche: str, on: date) -> list[dict]:
        """Available items with alignment >= 1 inside the recency window (the GSI query in D31)."""
        return [it for (pid, t), it in self.items.items()
                if t == tranche and it["status"] == AVAILABLE and it["alignment"] >= 1
                and age_days(it["submitted"], on) <= self.recency.window_days]

    def apply_rerank(self, tranche: str, rerank_doc: dict) -> None:
        selected = {s["paper_id"] for s in rerank_doc["selected"]}
        for x in rerank_doc["excluded"]:
            self._set(x["paper_id"], tranche, EXCLUDED)
        for r in rerank_doc["ranked"]:
            it = self.items.get((r["paper_id"], tranche))
            if it is None:
                continue
            if r["paper_id"] in selected:
                it["status"] = SELECTED
            else:
                it["shortlist_appearances"] += 1
                if it["shortlist_appearances"] >= self.max_appearances:
                    it["status"] = RETIRED

    def known_ids(self) -> set[str]:
        return {pid for pid, _ in self.items}

    def _set(self, pid: str, tranche: str, status: str) -> None:
        if (pid, tranche) in self.items:
            self.items[(pid, tranche)]["status"] = status
