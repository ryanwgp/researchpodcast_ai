import json

import pytest

from conftest import FakeModel, batch_ids, label_all
from researchpodcast.models import CostCeilingReached, CostTracker
from researchpodcast.schemas import schema_errors
from datetime import date

from researchpodcast.selection.coarse import V13_DEFAULT_REASON, build_shortlist, label_for, run_coarse


def _papers(n, published="2026-12-01T00:00:00Z"):
    return [{"paper_id": f"arxiv:2612.{i:05d}", "title": f"T{i}", "abstract": f"A{i}", "categories": ["cs.LG"],
             "published": published} for i in range(n)]


def _run(papers, profile, model, config, quarantine, cost=None, **kw):
    return run_coarse(papers, profile, client=model, config=config, quarantine=quarantine,
                      cost=cost or CostTracker(8.0), run_id="run1", **kw)


def test_labels_every_paper_and_stamps_provenance(ml_profile, model_config, quarantine):
    model = FakeModel([label_all(lambda pid: "strong" if pid.endswith("1") else "no")])
    out = _run(_papers(5), ml_profile, model, model_config, quarantine)
    assert len(out.labels) == 5
    assert out.labels["arxiv:2612.00001"] == {"alignment": 4, "label": "strong", "reason": "test: band 4"}
    assert out.labels["arxiv:2612.00002"]["label"] == "no"
    doc = out.documents[0]
    assert schema_errors("relevance_coarse.schema.json", doc) == []
    assert doc["batch_id"] == "run1-ml-001" and doc["tranche"] == "ml"
    assert doc["provenance"]["model"] == "claude-haiku-5-5"
    assert doc["provenance"]["prompt_version"] == "relevance-coarse-0.3.0"
    assert quarantine.records == [] and out.cost_usd > 0


def test_batches_share_one_cacheable_system_prompt(ml_profile, model_config, quarantine):
    model = FakeModel([label_all(lambda pid: "no")])
    out = _run(_papers(120), ml_profile, model, model_config, quarantine, batch_size=50)
    assert [len(batch_ids(c)) for c in model.calls] == [50, 50, 20]
    assert len({c["system"] for c in model.calls}) == 1
    assert len(out.documents) == 3


def test_system_prompt_has_profile_without_unverified_examples(ml_profile, model_config, quarantine):
    model = FakeModel([label_all(lambda pid: "no")])
    _run(_papers(1), ml_profile, model, model_config, quarantine, watched_topics=[{"phrase": "JEPA", "weight": "high"}])
    system = model.calls[0]["system"]
    assert system.startswith("<!-- prompt_version: relevance-coarse-0.3.0 -->")
    assert "Recursive self-improvement is a major interest" in system
    assert "arXiv:2612.05882" in system
    assert "2612.00239" not in system and "2612.05792" not in system
    assert "- JEPA (weight: high)" in system


def test_code_fence_and_provenance_from_model_are_handled(ml_profile, model_config, quarantine):
    def reply(call):
        body = json.loads(label_all(lambda pid: "possible")(call))
        body["provenance"] = {"stage": "made up"}
        return "```json\n" + json.dumps(body) + "\n```"
    out = _run(_papers(2), ml_profile, FakeModel([reply]), model_config, quarantine)
    assert out.documents[0]["provenance"]["stage"] == "relevance_filter"
    assert quarantine.records == []


def test_retry_sends_errors_back_and_quarantines_repaired_output(ml_profile, model_config, quarantine):
    model = FakeModel(["not json at all", label_all(lambda pid: "no")])
    out = _run(_papers(3), ml_profile, model, model_config, quarantine)
    assert len(model.calls) == 2 and len(out.labels) == 3
    retry_msgs = model.calls[1]["messages"]
    assert [m["role"] for m in retry_msgs] == ["user", "assistant", "user"]
    assert "failed validation" in retry_msgs[2]["content"]
    [rec] = quarantine.records
    assert rec["outcome"] == "repaired_on_retry" and rec["errors"][0]["kind"] == "parse"
    assert rec["raw_output"] == "not json at all"


def test_missing_results_default_to_possible_after_three_attempts(ml_profile, model_config, quarantine):
    def drop_last(call):
        ids = batch_ids(call)[:-1]
        return json.dumps({"results": [{"paper_id": i, "alignment": 0, "reason": "r"} for i in ids]})
    papers = _papers(4)
    out = _run(papers, ml_profile, FakeModel([drop_last]), model_config, quarantine)
    last = papers[-1]["paper_id"]
    assert out.defaulted == [last]
    assert out.labels[last] == {"alignment": 1, "label": "possible", "reason": V13_DEFAULT_REASON}
    assert schema_errors("relevance_coarse.schema.json", out.documents[0]) == []
    assert [r["outcome"] for r in quarantine.records] == ["failed_after_retries"] * 3
    assert quarantine.records[0]["errors"][0]["rule_id"] == "V13"


def test_unusable_batch_is_reported_not_guessed(ml_profile, model_config, quarantine):
    model = FakeModel([label_all(lambda pid: "no"), "garbage", "garbage", "garbage"])
    out = _run(_papers(4), ml_profile, model, model_config, quarantine, batch_size=2)
    assert out.failed_batches == ["run1-ml-002"]
    assert out.unlabelled == ["arxiv:2612.00002", "arxiv:2612.00003"]
    assert set(out.labels) == {"arxiv:2612.00000", "arxiv:2612.00001"}


def test_cost_ceiling_stops_new_calls(ml_profile, model_config, quarantine):
    model = FakeModel([label_all(lambda pid: "no")], input_tokens=50_000_000)
    with pytest.raises(CostCeilingReached):
        _run(_papers(4), ml_profile, model, model_config, quarantine, cost=CostTracker(1.0), batch_size=2)
    assert len(model.calls) == 1


def test_no_papers_no_calls(ml_profile, model_config, quarantine):
    model = FakeModel(["unused"])
    assert _run([], ml_profile, model, model_config, quarantine).labels == {}
    assert model.calls == []


DAY = date(2026, 12, 6)


def _labels(bands):
    return {pid: {"alignment": a, "label": label_for(a), "reason": "r"} for pid, a in bands.items()}


@pytest.mark.parametrize("band,label", [(4, "strong"), (3, "strong"), (2, "possible"), (1, "possible"), (0, "no")])
def test_label_derived_from_band(ml_profile, model_config, quarantine, band, label):
    out = _run(_papers(1), ml_profile, FakeModel([label_all(lambda pid: band)]), model_config, quarantine)
    assert out.labels["arxiv:2612.00000"]["label"] == label


def test_band_out_of_range_is_retried(ml_profile, model_config, quarantine):
    bad = json.dumps({"results": [{"paper_id": "arxiv:2612.00000", "alignment": 7, "reason": "r"}]})
    out = _run(_papers(1), ml_profile, FakeModel([bad, label_all(lambda pid: 3)]), model_config, quarantine)
    assert out.labels["arxiv:2612.00000"]["alignment"] == 3
    assert quarantine.records[0]["errors"][0]["kind"] == "schema"


def test_shortlist_orders_by_alignment_times_recency():
    papers = [
        {**_papers(1)[0], "paper_id": "arxiv:old4", "published": "2026-09-06T00:00:00Z"},    # 91 days: 4 x 0.75 = 3.0
        {**_papers(1)[0], "paper_id": "arxiv:new3", "published": "2026-12-06T00:00:00Z"},    # 3 x 1.0 = 3.0
        {**_papers(1)[0], "paper_id": "arxiv:mid4", "published": "2026-10-22T00:00:00Z"},    # 45 days: 3.5055
        {**_papers(1)[0], "paper_id": "arxiv:new2", "published": "2026-12-05T00:00:00Z"},    # 2 x 0.9973 = 1.9945
        {**_papers(1)[0], "paper_id": "arxiv:too_old", "published": "2026-09-05T00:00:00Z"}, # 92 days: out
        {**_papers(1)[0], "paper_id": "arxiv:zero", "published": "2026-12-06T00:00:00Z"},    # alignment 0: out
    ]
    labels = _labels({"arxiv:old4": 4, "arxiv:new3": 3, "arxiv:mid4": 4, "arxiv:new2": 2, "arxiv:too_old": 4, "arxiv:zero": 0})
    sl = build_shortlist(papers, labels, on=DAY)
    assert [(e["paper_id"], e["score"]) for e in sl] == [
        ("arxiv:mid4", 3.5055), ("arxiv:old4", 3.0), ("arxiv:new3", 3.0), ("arxiv:new2", 1.9945)]
    assert sl[0]["age_days"] == 45 and sl[0]["alignment"] == 4 and sl[0]["origin"] == "weekly"
    assert all(e["source"] == "arxiv" for e in sl if "source" in e)  # paper_metadata.source is not overwritten


def test_shortlist_capped_and_marks_backlog():
    papers = [{**p, "intake": "backlog_harvest"} for p in _papers(30)]
    labels = _labels({p["paper_id"]: 4 for p in papers})
    sl = build_shortlist(papers, labels, on=DAY, size=12)
    assert len(sl) == 12 and {e["origin"] for e in sl} == {"backlog"}


def test_shortlist_keeps_room_for_possible_in_exploration_week():
    papers = _papers(30)
    labels = _labels({p["paper_id"]: (4 if i < 25 else 2) for i, p in enumerate(papers)})
    assert [e["coarse_label"] for e in build_shortlist(papers, labels, on=DAY, size=20)].count("possible") == 0
    sl = build_shortlist(papers, labels, on=DAY, size=20, exploration_week=True)
    assert len(sl) == 20 and [e["coarse_label"] for e in sl].count("possible") == 5
