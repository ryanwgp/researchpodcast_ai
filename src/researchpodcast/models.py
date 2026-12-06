"""Model access behind a small interface, so stages can be tested without network or spend.

The real client is anthropic_client.AnthropicClient; stages only depend on the ModelClient protocol
below, so tests use a scripted fake. Model IDs and prices come from config/models.yaml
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
    effort: str | None = None


@dataclass(frozen=True)
class ModelResponse:
    text: str
    input_tokens: int
    output_tokens: int
    stop_reason: str = "end_turn"
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0


class ModelClient(Protocol):
    def complete(self, *, model: str, system: str, messages: list[dict], max_tokens: int,
                 effort: str | None = None) -> ModelResponse:
        """One request. messages alternate user/assistant; the system prompt is cacheable."""


class BatchModelClient(ModelClient, Protocol):
    def complete_many(self, requests: list[dict]) -> dict[str, ModelResponse | None]:
        """Many first-attempt requests at batch price. Each request dict has custom_id, model, system,
        messages, max_tokens, effort. Returns custom_id -> response, or None where the request failed."""


class ModelConfig:
    def __init__(self, path: Path = CONFIG_PATH):
        data = yaml.safe_load(path.read_text())
        self._stages = data["stages"]
        self._prices = data["prices_per_mtok"]
        self._batch_discount = float(data.get("batch_discount", 1.0))
        self._cache_write = float(data.get("cache_write_multiplier", 1.25))
        self._cache_read = float(data.get("cache_read_multiplier", 0.1))

    def stage(self, name: str) -> StageModel:
        s = self._stages[name]
        return StageModel(name, s["model"], bool(s.get("batch_api", False)), int(s["max_tokens"]), s.get("effort"))

    def cost_usd(self, stage: StageModel, resp: ModelResponse, *, batched: bool = False) -> float:
        """Cost of one response. `batched` applies the Message Batches discount (only batch requests get it)."""
        p = self._prices[stage.model]
        input_equiv = (resp.input_tokens + resp.cache_write_tokens * self._cache_write
                       + resp.cache_read_tokens * self._cache_read)
        cost = (input_equiv * p["input"] + resp.output_tokens * p["output"]) / 1_000_000
        return cost * (self._batch_discount if batched else 1.0)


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
