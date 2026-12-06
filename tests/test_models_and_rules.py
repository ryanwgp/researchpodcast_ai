import pytest

from researchpodcast.models import CostCeilingReached, CostTracker, ModelConfig, ModelResponse
from researchpodcast.validation.rules import v8_strip_provenance, v13_coarse_coverage, v14_rerank


def test_model_ids_come_from_config():
    cfg = ModelConfig()
    assert cfg.stage("relevance_coarse").model == "claude-haiku-5-5"
    assert cfg.stage("relevance_rerank").model == "claude-sonnet-5-5"


def test_cost_uses_batch_discount():
    cfg = ModelConfig()
    r = ModelResponse("x", input_tokens=1_000_000, output_tokens=1_000_000)
    assert cfg.cost_usd(cfg.stage("relevance_coarse"), r, batched=True) == pytest.approx((0.10 + 0.50) * 0.5)
    assert cfg.cost_usd(cfg.stage("relevance_coarse"), r) == pytest.approx(0.60)  # retries are not batched
    assert cfg.cost_usd(cfg.stage("relevance_rerank"), r) == pytest.approx(12.0)


def test_cost_counts_cache_writes_and_reads():
    cfg = ModelConfig()
    r = ModelResponse("x", input_tokens=0, output_tokens=0, cache_write_tokens=1_000_000, cache_read_tokens=1_000_000)
    assert cfg.cost_usd(cfg.stage("relevance_rerank"), r) == pytest.approx(2.0 * 1.25 + 2.0 * 0.1)


def test_effort_from_config():
    cfg = ModelConfig()
    assert cfg.stage("relevance_coarse").effort == "low" and cfg.stage("relevance_rerank").effort == "medium"


def test_cost_tracker_stops_at_ceiling():
    t = CostTracker(ceiling_usd=1.0)
    t.add(0.99)
    t.check()
    t.add(0.02)
    with pytest.raises(CostCeilingReached):
        t.check()


def test_v8_strips_provenance():
    d = {"a": 1, "provenance": {}}
    assert [e.rule_id for e in v8_strip_provenance(d)] == ["V8"] and "provenance" not in d


IDS = ["arxiv:1", "arxiv:2", "arxiv:3"]


def _coarse(ids):
    return {"results": [{"paper_id": i, "label": "no", "reason": "r"} for i in ids]}


def test_v13_passes():
    assert v13_coarse_coverage(_coarse(IDS), IDS) == []


@pytest.mark.parametrize("ids,fragment", [
    (["arxiv:1", "arxiv:2"], "no result for 1"),
    (["arxiv:1", "arxiv:2", "arxiv:3", "arxiv:9"], "not in this batch"),
    (["arxiv:1", "arxiv:1", "arxiv:2", "arxiv:3"], "has 2 results"),
    (["arxiv:3", "arxiv:2", "arxiv:1"], "not in input order"),
])
def test_v13_failures(ids, fragment):
    errs = v13_coarse_coverage(_coarse(ids), IDS)
    assert errs and all(e.rule_id == "V13" for e in errs)
    assert any(fragment in e.message for e in errs)


SHORT = {"arxiv:1": "strong", "arxiv:2": "strong", "arxiv:3": "possible", "arxiv:4": "possible"}


def _rerank(selected, ranked=None, excluded=(), mode="anchor_plus_context", exploration=False, reason=None):
    ranked = ranked if ranked is not None else [p for p, _ in selected] + [
        p for p in SHORT if p not in [s for s, _ in selected] and p not in [x for x, _ in excluded]]
    d = {"selection_mode": mode, "exploration_pick": exploration,
         "selected": [{"paper_id": p, "role": r, "rationale": "x", "significance": "y"} for p, r in selected],
         "ranked": [{"paper_id": p, "rank": i, "note": "n"} for i, p in enumerate(ranked, 1)],
         "excluded": [{"paper_id": p, "reason": r, "note": "n"} for p, r in excluded]}
    if reason:
        d["empty_slots_reason"] = reason
    return d


def _v14(doc, **kw):
    kw.setdefault("slots", 3)
    kw.setdefault("exploration_week", False)
    return [e.message for e in v14_rerank(doc, shortlist=SHORT, **kw)]


def test_v14_valid_connected_set():
    doc = _rerank([("arxiv:1", "anchor"), ("arxiv:2", "supporting"), ("arxiv:3", "challenging")])
    assert _v14(doc) == []


def test_v14_valid_with_exclusion_and_empty_slot():
    doc = _rerank([("arxiv:1", "relevance"), ("arxiv:2", "relevance")], excluded=[("arxiv:4", "negative_signal")],
                  mode="pure_relevance", reason="Only two papers clear the bar.")
    assert _v14(doc) == []


@pytest.mark.parametrize("doc,kw,fragment", [
    (_rerank([("arxiv:1", "relevance")] * 1 + [("arxiv:2", "relevance"), ("arxiv:3", "relevance"), ("arxiv:4", "relevance")],
             mode="pure_relevance"), {}, "4 papers selected for 3"),
    (_rerank([("arxiv:1", "relevance")], mode="pure_relevance"), {}, "empty_slots_reason is missing"),
    (_rerank([("arxiv:9", "relevance")], ranked=["arxiv:9", "arxiv:1", "arxiv:2", "arxiv:3", "arxiv:4"],
             mode="pure_relevance", reason="r"), {}, "not in the shortlist"),
    (_rerank([("arxiv:1", "relevance")], ranked=["arxiv:1", "arxiv:2"], mode="pure_relevance", reason="r"), {},
     "neither ranked nor excluded"),
    (_rerank([("arxiv:1", "relevance")], mode="pure_relevance", reason="r"), {"selected_elsewhere": {"arxiv:1"}},
     "another tranche"),
    (_rerank([("arxiv:1", "supporting"), ("arxiv:2", "challenging")], reason="r"), {}, "exactly one anchor"),
    (_rerank([("arxiv:1", "anchor"), ("arxiv:2", "relevance")], reason="r"), {}, "allows roles anchor"),
    (_rerank([("arxiv:1", "relevance"), ("arxiv:2", "relevance"), ("arxiv:3", "exploration")], mode="pure_relevance",
             exploration=True), {}, "not an exploration week"),
    (_rerank([("arxiv:1", "relevance"), ("arxiv:3", "relevance"), ("arxiv:2", "exploration")], mode="pure_relevance",
             exploration=True), {"exploration_week": True}, "must be labelled 'possible'"),
    (_rerank([("arxiv:1", "relevance"), ("arxiv:2", "relevance"), ("arxiv:3", "exploration")], mode="pure_relevance",
             exploration=False), {"exploration_week": True}, "exploration_pick must be true"),
])
def test_v14_failures(doc, kw, fragment):
    msgs = _v14(doc, **kw)
    assert any(fragment in m for m in msgs), msgs


def test_v14_exploration_week_valid():
    doc = _rerank([("arxiv:1", "relevance"), ("arxiv:2", "relevance"), ("arxiv:3", "exploration")],
                  mode="pure_relevance", exploration=True)
    assert _v14(doc, exploration_week=True) == []


def test_v14_rank_gaps():
    doc = _rerank([("arxiv:1", "relevance")], mode="pure_relevance", reason="r")
    doc["ranked"][1]["rank"] = 7
    assert any("ranks must run" in m for m in _v14(doc))
