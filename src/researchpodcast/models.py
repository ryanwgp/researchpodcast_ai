"""Model access behind a small interface, so stages can be tested without network or spend.

The real Anthropic client (Messages and Message Batches API) is added in a later change; stages
only depend on the ModelClient protocol below. Model IDs and prices come from config/models.yaml
(DECISIONS D8: never in code). Every call reports its cost so the run can enforce the D30 ceiling.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "models.yaml"


@dataclass(frozen=True)
class StageModel:
    stage: str
    model: str
    batch_api: bool
    max_tokens: int


@dataclass(frozen=True)
class ModelResponse:
    text: str
    input_tokens: int
    output_tokens: int
    stop_reason: str = "end_turn"


class ModelClient(Protocol):
    def complete(self, *, model: str, system: str, messages: list[dict], max_tokens: int) -> ModelResponse:
        """One request. messages alternate user/assistant; the system prompt is cacheable."""


class ModelConfig:
    def __init__(self, path: Path = CONFIG_PATH):
        data = yaml.safe_load(path.read_text())
        self._stages = data["stages"]
        self._prices = data["prices_per_mtok"]
        self._batch_discount = float(data.get("batch_discount", 1.0))

    def stage(self, name: str) -> StageModel:
        s = self._stages[name]
        return StageModel(name, s["model"], bool(s.get("batch_api", False)), int(s["max_tokens"]))

    def cost_usd(self, stage: StageModel, resp: ModelResponse) -> float:
        p = self._prices[stage.model]
        cost = (resp.input_tokens * p["input"] + resp.output_tokens * p["output"]) / 1_000_000
        return cost * (self._batch_discount if stage.batch_api else 1.0)


class CostCeilingReached(RuntimeError):
    pass


@dataclass
class CostTracker:
    """Running spend for one run. Checked before each model call (D30)."""
    ceiling_usd: float
    spent_usd: float = 0.0

    def check(self) -> None:
        if self.spent_usd >= self.ceiling_usd:
            raise CostCeilingReached(f"spent ${self.spent_usd:.4f} of ${self.ceiling_usd:.2f}")

    def add(self, usd: float) -> None:
        self.spent_usd += usd
