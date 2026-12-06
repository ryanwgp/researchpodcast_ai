"""Load tranche interest profiles from /profiles (DECISIONS D14, D26, D27)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

PROFILE_DIR = Path(__file__).resolve().parents[2] / "profiles"

_ARXIV_ID = re.compile(r"^(?:arxiv:)?(\d{4}\.\d{4,5}|[a-z\-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?$", re.I)


def normalise_paper_id(raw: str) -> str:
    """'arXiv:2612.05882', '2612.05882v2' or 'arxiv:2612.05882' -> 'arxiv:2612.05882' (common.schema paper_id)."""
    m = _ARXIV_ID.match(raw.strip())
    if not m:
        raise ValueError(f"not an arXiv ID: {raw!r}")
    return f"arxiv:{m.group(1)}"


@dataclass(frozen=True)
class KeywordGuard:
    categories: tuple[str, ...]
    match_any: tuple[str, ...]


@dataclass(frozen=True)
class Profile:
    tranche: str
    slots: int
    arxiv_categories: tuple[str, ...]
    window_days: int
    keyword_guard: KeywordGuard | None
    raw_yaml: str  # appended verbatim to the relevance prompts (prompts/README.md)
    data: dict = field(repr=False)

    def example_ids(self, kind: str, *, verified_only: bool = True) -> list[str]:
        """IDs of 'wanted' or 'not_wanted' examples. Unverified IDs are left out by default (ml.yaml note)."""
        out = []
        for ex in (self.data.get("examples") or {}).get(kind) or []:
            if verified_only and ex.get("verified") is False:
                continue
            out.append(normalise_paper_id(ex["id"]))
        return out


def load_profile(tranche: str, profile_dir: Path = PROFILE_DIR) -> Profile:
    raw = (profile_dir / f"{tranche}.yaml").read_text()
    data = yaml.safe_load(raw)
    if data.get("tranche") != tranche:
        raise ValueError(f"{tranche}.yaml declares tranche {data.get('tranche')!r}")
    src = data.get("sources") or {}
    guard = src.get("keyword_guard")
    return Profile(
        tranche=tranche,
        slots=int(data["slots"]),
        arxiv_categories=tuple(src.get("arxiv_categories") or ()),
        window_days=int(src.get("window_days", 7)),
        keyword_guard=KeywordGuard(tuple(guard["categories"]), tuple(guard["match_any"])) if guard else None,
        raw_yaml=raw,
        data=data,
    )
