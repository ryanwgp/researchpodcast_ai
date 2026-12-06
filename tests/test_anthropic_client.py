"""AnthropicClient against a fake SDK object: request shape, usage mapping, batch polling. No network."""
import json
from types import SimpleNamespace as NS

from conftest import FakeModel, batch_ids, label_all
from researchpodcast.anthropic_client import AnthropicClient
from researchpodcast.models import CostTracker
from researchpodcast.selection.coarse import run_coarse


def _message(text, stop="end_turn", inp=100, out=20, cw=0, cr=0):
    return NS(content=[NS(type="thinking", thinking=""), NS(type="text", text=text)], stop_reason=stop,
              usage=NS(input_tokens=inp, output_tokens=out, cache_creation_input_tokens=cw, cache_read_input_tokens=cr))


class FakeSDK:
    def __init__(self, reply=None, batch_results=None, polls=2):
        self.created, self.batch_created, self.retrieves, self.cancelled = [], [], 0, []
        self._reply, self._results, self._polls = reply, batch_results or {}, polls
        sdk = self
        self.messages = NS(create=self._create, batches=NS(
            create=self._bcreate, retrieve=self._bretrieve, results=self._bresults, cancel=sdk.cancelled.append))

    def _create(self, **params):
        self.created.append(params)
        return self._reply(params)

    def _bcreate(self, requests):
        self.batch_created.append(requests)
        return NS(id="msgbatch_1", processing_status="in_progress")

    def _bretrieve(self, bid):
        self.retrieves += 1
        return NS(id=bid, processing_status="ended" if self.retrieves >= self._polls else "in_progress")

    def _bresults(self, bid):
        for req in self.batch_created[-1]:
            cid = req["custom_id"]
            r = self._results.get(cid)
            if r is None:
                yield NS(custom_id=cid, result=NS(type="errored"))
            else:
                yield NS(custom_id=cid, result=NS(type="succeeded", message=r(req)))


def test_complete_request_shape_and_usage():
    sdk = FakeSDK(reply=lambda p: _message('{"a": 1}', cw=500, cr=1500))
    resp = AnthropicClient(sdk).complete(model="claude-haiku-5-5", system="SYS", max_tokens=100, effort="low",
                                         messages=[{"role": "user", "content": "hi"}])
    [p] = sdk.created
    assert p["system"] == [{"type": "text", "text": "SYS", "cache_control": {"type": "ephemeral"}}]
    assert p["output_config"] == {"effort": "low"} and p["model"] == "claude-haiku-5-5"
    assert "thinking" not in p and "temperature" not in p
    assert (resp.text, resp.input_tokens, resp.cache_write_tokens, resp.cache_read_tokens) == ('{"a": 1}', 100, 500, 1500)


def test_complete_many_polls_and_maps_results():
    sdk = FakeSDK(batch_results={"b1": lambda req: _message("one"), "b3": lambda req: _message("three")}, polls=3)
    sleeps = []
    out = AnthropicClient(sdk, sleep=sleeps.append, poll_seconds=30).complete_many([
        {"custom_id": c, "model": "m", "system": "S", "max_tokens": 10, "effort": "low",
         "messages": [{"role": "user", "content": c}]} for c in ("b1", "b2", "b3")])
    assert sleeps == [30, 30, 30]
    assert out["b1"].text == "one" and out["b2"] is None and out["b3"].text == "three"
    assert sdk.batch_created[0][0]["params"]["output_config"] == {"effort": "low"}


def test_complete_many_cancels_after_max_wait():
    sdk = FakeSDK(polls=10**6)
    out = AnthropicClient(sdk, sleep=lambda s: None, poll_seconds=60, max_wait_seconds=120).complete_many(
        [{"custom_id": "b1", "model": "m", "system": "S", "max_tokens": 10, "messages": []}])
    assert out == {"b1": None} and sdk.cancelled == ["msgbatch_1"]


def _papers(n):
    return [{"paper_id": f"arxiv:2612.{i:05d}", "title": f"T{i}", "abstract": f"A{i}", "categories": ["cs.LG"],
             "published": "2026-12-01T00:00:00Z"} for i in range(n)]


def test_coarse_uses_batch_first_then_sync_retry(ml_profile, model_config, quarantine):
    """Batch 1 succeeds in the Message Batch; batch 2 errors there and is sent as a normal request."""
    good = label_all(lambda pid: 3)

    def batch_reply(req):
        call = {"messages": req["params"]["messages"]}
        return _message(good(call), inp=10_000, out=1_000)

    def sync_reply(params):
        return _message(good({"messages": params["messages"]}), inp=10_000, out=1_000)

    sdk = FakeSDK(reply=sync_reply, batch_results={"run1-ml-001": batch_reply}, polls=1)
    cost = CostTracker(8.0)
    out = run_coarse(_papers(4), ml_profile, client=AnthropicClient(sdk, sleep=lambda s: None), config=model_config,
                     quarantine=quarantine, cost=cost, run_id="run1", batch_size=2)
    assert len(out.labels) == 4 and out.failed_batches == []
    assert [r["custom_id"] for r in sdk.batch_created[0]] == ["run1-ml-001", "run1-ml-002"]
    assert len(sdk.created) == 1                                   # only the errored batch went sync
    assert [p["paper_id"] for p in json.loads(sdk.created[0]["messages"][0]["content"])["papers"]] == \
        ["arxiv:2612.00002", "arxiv:2612.00003"]
    per_call = (10_000 * 0.10 + 1_000 * 0.50) / 1e6               # Haiku list price
    assert out.cost_usd == cost.spent_usd
    assert abs(out.cost_usd - (per_call * 0.5 + per_call)) < 1e-12  # batched half price + one full-price call


def test_fake_model_has_no_batch_path(ml_profile, model_config, quarantine):
    model = FakeModel([label_all(lambda pid: 0)])
    run_coarse(_papers(2), ml_profile, client=model, config=model_config, quarantine=quarantine,
               cost=CostTracker(8.0), run_id="r")
    assert len(model.calls) == 1 and batch_ids(model.calls[0]) == ["arxiv:2612.00000", "arxiv:2612.00001"]
