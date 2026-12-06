"""ModelClient backed by the Anthropic API: Messages for single calls, Message Batches for bulk first
attempts (DECISIONS D8). Credentials come from the environment (ANTHROPIC_API_KEY; in AWS, from the
secret manager, P1). Tests replace the SDK object with a fake, so nothing here runs without a key.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable

from .models import ModelResponse

log = logging.getLogger(__name__)


def _params(*, model: str, system: str, messages: list[dict], max_tokens: int, effort: str | None) -> dict:
    params = {
        "model": model,
        "max_tokens": max_tokens,
        # The system prompt (instructions + profile) is identical across a run's requests: cache it.
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": messages,
    }
    if effort:
        params["output_config"] = {"effort": effort}
    return params


def _to_response(message) -> ModelResponse:
    text = "".join(b.text for b in message.content if getattr(b, "type", None) == "text")
    u = message.usage
    return ModelResponse(
        text=text, input_tokens=u.input_tokens, output_tokens=u.output_tokens,
        stop_reason=message.stop_reason or "",
        cache_write_tokens=getattr(u, "cache_creation_input_tokens", None) or 0,
        cache_read_tokens=getattr(u, "cache_read_input_tokens", None) or 0,
    )


class AnthropicClient:
    def __init__(self, sdk=None, *, sleep: Callable[[float], None] = time.sleep, poll_seconds: float = 60.0,
                 max_wait_seconds: float = 6 * 3600):
        if sdk is None:
            import anthropic
            sdk = anthropic.Anthropic()  # retries transient errors itself (default 2)
        self._sdk = sdk
        self._sleep = sleep
        self.poll_seconds = poll_seconds
        self.max_wait_seconds = max_wait_seconds

    def complete(self, *, model: str, system: str, messages: list[dict], max_tokens: int,
                 effort: str | None = None) -> ModelResponse:
        msg = self._sdk.messages.create(**_params(model=model, system=system, messages=messages,
                                                  max_tokens=max_tokens, effort=effort))
        resp = _to_response(msg)
        if resp.stop_reason in ("refusal", "max_tokens"):
            log.warning("%s stopped with %s", model, resp.stop_reason)  # output then fails validation and is retried
        return resp

    def complete_many(self, requests: list[dict]) -> dict[str, ModelResponse | None]:
        """Submit one Message Batch and wait for it. Failed, expired or cancelled requests map to None,
        so the caller falls back to a normal request for them."""
        if not requests:
            return {}
        batch = self._sdk.messages.batches.create(requests=[
            {"custom_id": r["custom_id"],
             "params": _params(model=r["model"], system=r["system"], messages=r["messages"],
                               max_tokens=r["max_tokens"], effort=r.get("effort"))}
            for r in requests])
        waited = 0.0
        while batch.processing_status != "ended":
            if waited >= self.max_wait_seconds:
                log.error("batch %s not finished after %.0f s; cancelling", batch.id, waited)
                self._sdk.messages.batches.cancel(batch.id)
                return {r["custom_id"]: None for r in requests}
            self._sleep(self.poll_seconds)
            waited += self.poll_seconds
            batch = self._sdk.messages.batches.retrieve(batch.id)

        out: dict[str, ModelResponse | None] = {r["custom_id"]: None for r in requests}
        for item in self._sdk.messages.batches.results(batch.id):
            if item.result.type == "succeeded":
                out[item.custom_id] = _to_response(item.result.message)
            else:
                log.warning("batch request %s: %s", item.custom_id, item.result.type)
        return out
