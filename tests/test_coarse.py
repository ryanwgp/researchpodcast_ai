import json

import pytest

from conftest import FakeModel, batch_ids, label_all
from researchpodcast.models import CostCeilingReached, CostTracker
from researchpodcast.schemas import schema_errors
from researchpodcast.selection.coarse import V13_DEFAULT_REASON, build_shortlist, run_coarse


def _papers(n):
    return [{"paper_id": f"arxiv:2612.{i:05d}", "title": f"T{i}", "abstract": f"A{i}", "categories": ["cs.LG"]}
            for i in range(n)]


def _run(papers, profile, model, config, quarantine, cost=None, **kw):
    return run_coarse(papers, profile, client=model, config=config, quarantine=quarantine,
                      cost=cost or CostTracker(8.0), run_id="run1", **kw)


def test_labels_every_paper_and_stamps_provenance(ml_profile, model_config, quarantine):
    model = FakeModel([label_all(lambda pid: "strong" if pid.endswith("1") else "no")])
    out = _run(_papers(5), ml_profile, model, model_config, quarantine)
    assert len(out.labels) == 5 and out.labels["arxiv:2612.00001"]["label"] == "strong"
    doc = out.documents[0]
    assert schema_errors("relevance_coarse.schema.json", doc) == []
    assert doc["batch_id"] == "run1-ml-001" and doc["tranche"] == "ml"
    assert doc["provenance"]["model"] == "claude-haiku-5-5"
    assert doc["provenance"]["prompt_version"] == "relevance-coarse-0.2.0"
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
    assert system.startswith("<!-- prompt_version: relevance-coarse-0.2.0 -->")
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
        return json.dumps({"results": [{"paper_id": i, "label": "no", "reason": "r"} for i in ids]})
    papers = _papers(4)
    out = _run(papers, ml_profile, FakeModel([drop_last]), model_config, quarantine)
    last = papers[-1]["paper_id"]
    assert out.defaulted == [last]
    assert out.labels[last] == {"label": "possible", "reason": V13_DEFAULT_REASON}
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


def test_shortlist_strong_first_then_possible_capped():
    papers = _papers(30)
    labels = {p["paper_id"]: {"label": ["strong", "possible", "no"][i % 3], "reason": "r"} for i, p in enumerate(papers)}
    sl = build_shortlist(papers, labels, size=12)
    assert [p["coarse_label"] for p in sl] == ["strong"] * 10 + ["possible"] * 2
    assert sl[0]["coarse_reason"] == "r"


def test_shortlist_keeps_room_for_possible_in_exploration_week():
    papers = _papers(30)
    labels = {p["paper_id"]: {"label": "strong" if i < 25 else "possible", "reason": "r"} for i, p in enumerate(papers)}
    assert [p["coarse_label"] for p in build_shortlist(papers, labels, size=20)].count("possible") == 0
    assert [p["coarse_label"] for p in build_shortlist(papers, labels, size=20, exploration_week=True)].count("possible") == 5
