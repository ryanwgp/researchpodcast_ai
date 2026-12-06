"""Shortlist ranking: alignment x linear recency weight (DECISIONS D31).

    score = alignment x recency_weight
    recency_weight = 1 - (1 - floor) x age_days / window_days

alignment is the coarse pass's band (0-4). age_days is counted from the paper's first submission
to the episode date. With the config values (window 91 days, floor 0.75) the weight falls in a
straight line from 1.0 for a paper submitted on the episode date to 0.75 at 91 days. Papers older
than the window are out of the pool (weight None).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "selection.yaml"


@dataclass(frozen=True)
class RecencyConfig:
    window_days: int = 91
    floor: float = 0.75

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> "RecencyConfig":
        r = yaml.safe_load(path.read_text())["recency"]
        return cls(int(r["window_days"]), float(r["floor"]))


def age_days(submitted: str, on: date) -> int:
    """Whole days from first submission (ISO timestamp) to the episode date; never negative."""
    sub = datetime.fromisoformat(submitted.replace("Z", "+00:00")).date()
    return max((on - sub).days, 0)


def recency_weight(age: int, cfg: RecencyConfig) -> float | None:
    """1.0 at age 0, falling linearly to cfg.floor at cfg.window_days. None if outside the window."""
    if age > cfg.window_days:
        return None
    return 1.0 - (1.0 - cfg.floor) * age / cfg.window_days


def score(alignment: int, age: int, cfg: RecencyConfig) -> float | None:
    w = recency_weight(age, cfg)
    return None if w is None else round(alignment * w, 4)


def rank_key(entry: dict) -> tuple:
    """Highest score first; ties go to higher alignment, then newer, then paper_id (deterministic)."""
    return (-entry["score"], -entry["alignment"], entry["age_days"], entry["paper_id"])
