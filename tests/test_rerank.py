import json
from datetime import date

from conftest import FakeModel, batch_ids, label_all
from researchpodcast.models import CostTracker
from researchpodcast.schemas import schema_errors
from researchpodcast.selection.pipeline import GUARD_REASON, select_for_tranche
from researchpodcast.selection.rerank import is_exploration_week, record_selection, run_rerank


def _shortlist(n, label="strong"):
    return [{"paper_id": f"arxiv:2612.{i:05d}", "title": f"T{i}", "abstract": f"A{i}", "categories": ["cs.LG"],
             "published": "2026-12-01T00:00:00Z", "source": "weekly", "age_days": 5, "alignment": 4, "score": 3.9863,
             "coarse_label": label, "coarse_reason": "r"} for i in range(n)]


def _reply(selected, ranked, excluded=(), mode="anchor_plus_context", **extra):
    return json.dumps({
        "selection_mode": mode, "mode_reason": "test", "exploration_pick": False,
        "selected": [{"paper_id": p, "role": r, "rationale": "Why it was chosen.", "significance": "Broad."}
                     for p, r in selected],
        "ranked": [{"paper_id": p, "rank": i, "note": "n"} for i, p in enumerate(ranked, 1)],
        "excluded": [{"paper_id": p, "reason": r, "note": "n"} for p, r in excluded], **extra})


def _run(shortlist, profile, model, config, quarantine, **kw):
    return run_rerank(shortlist, profile, episode_id="weekly-2026-12-06", client=model, config=config,
                      quarantine=quarantine, cost=CostTracker(8.0), run_id="run1", **kw)


IDS = [f"arxiv:2612.{i:05d}" for i in range(5)]
GOOD = _reply([(IDS[0], "anchor"), (IDS[1], "supporting"), (IDS[2], "challenging")], IDS[:4],
              excluded=[(IDS[4], "below_significance_bar")])


def test_valid_selection(ml_profile, model_config, quarantine):
    model = FakeModel([GOOD])
    out = _run(_shortlist(5), ml_profile, model, model_config, quarantine)
    assert out.doc and schema_errors("rerank.schema.json", out.doc) == []
    assert out.doc["episode_id"] == "weekly-2026-12-06" and out.doc["tranche"] == "ml"
    assert out.doc["provenance"]["model"] == "claude-sonnet-5-5"
    system = model.calls[0]["system"]
    assert "Slot count: 3" in system and "Exploration week: no" in system
    sent = json.loads(model.calls[0]["messages"][0]["content"])["shortlist"]
    assert sent[0]["coarse_label"] == "strong" and sent[0]["previously_covered"] is False
    assert (sent[0]["alignment"], sent[0]["score"], sent[0]["source"], sent[0]["submitted"]) == (4, 3.9863, "weekly", "2026-12-01")


def test_too_many_selected_is_retried(ml_profile, model_config, quarantine):
    four = _reply([(i, "relevance") for i in IDS[:4]], IDS, mode="pure_relevance")
    model = FakeModel([four, GOOD])
    out = _run(_shortlist(5), ml_profile, model, model_config, quarantine)
    assert out.doc and out.attempts == 2
    [rec] = quarantine.records
    assert rec["errors"][0]["kind"] == "schema"  # maxItems 3 in the schema catches it before V14
    assert rec["episode_id"] == "weekly-2026-12-06"


def test_paper_selected_in_other_tranche_is_rejected(ml_profile, model_config, quarantine):
    model = FakeModel([GOOD])
    out = _run(_shortlist(5), ml_profile, model, model_config, quarantine, selected_elsewhere={IDS[0]})
    assert out.doc is None and out.attempts == 3
    assert any("another tranche" in e["message"] for e in out.errors)
    assert {r["outcome"] for r in quarantine.records} == {"failed_after_retries"}


def test_previously_covered_flag_is_sent(ml_profile, model_config, quarantine):
    model = FakeModel([GOOD])
    _run(_shortlist(5), ml_profile, model, model_config, quarantine, previously_covered={IDS[3]})
    sent = json.loads(model.calls[0]["messages"][0]["content"])["shortlist"]
    assert [p["previously_covered"] for p in sent] == [False, False, False, True, False]


def test_empty_shortlist_needs_no_model_call(ml_profile, model_config, quarantine):
    model = FakeModel(["unused"])
    out = _run([], ml_profile, model, model_config, quarantine)
    assert model.calls == [] and out.doc["selected"] == [] and out.doc["empty_slots_reason"]


def test_exploration_week_is_deterministic():
    assert is_exploration_week(date(2026, 1, 20))      # ISO week 4
    assert not is_exploration_week(date(2026, 1, 13))  # ISO week 3
    weeks = [is_exploration_week(date.fromisocalendar(2026, w, 1)) for w in range(1, 53)]
    assert sum(weeks) == 13


def test_record_selection_validates():
    paper = {"schema_version": "0.1.0", "paper_id": IDS[0]}
    doc = json.loads(GOOD)
    out = record_selection(paper, episode_id="weekly-2026-12-06", coarse={"alignment": 4, "label": "strong", "reason": "r"},
                           guard_passed=None, rerank_doc=doc)
    assert out["selection"]["rerank"] == {"selected": True, "role": "anchor", "rationale": "Why it was chosen."}
    out = record_selection({"paper_id": IDS[4]}, episode_id="weekly-2026-12-06",
                           coarse={"alignment": 3, "label": "strong", "reason": "r"}, guard_passed=None, rerank_doc=doc)
    assert out["selection"]["rerank"]["selected"] is False


def test_select_for_tranche_end_to_end(fetched_papers, ml_profile, model_config, quarantine):
    """Fetched synthetic listing -> guard -> coarse (fake Haiku) -> shortlist -> rerank (fake Sonnet)."""
    strong = {"arxiv:2612.99001", "arxiv:2612.99004", "arxiv:2612.99008"}

    def rerank_reply(call):
        ids = [p["paper_id"] for p in json.loads(call["messages"][0]["content"])["shortlist"]]
        others = [i for i in ids if i not in strong]
        return _reply([("arxiv:2612.99001", "relevance"), ("arxiv:2612.99008", "relevance"),
                       ("arxiv:2612.99004", "relevance")],
                      ["arxiv:2612.99001", "arxiv:2612.99008", "arxiv:2612.99004"],
                      excluded=[(i, "negative_signal") for i in others], mode="pure_relevance")

    coarse_reply = label_all(lambda pid: "strong" if pid in strong else ("possible" if pid == "arxiv:2612.99003" else "no"))
    model = FakeModel([coarse_reply, rerank_reply])
    res = select_for_tranche(fetched_papers, ml_profile, episode_id="weekly-2026-12-06",
                             episode_date=date(2026, 12, 6), client=model, config=model_config,
                             quarantine=quarantine, cost=CostTracker(8.0), run_id="run1")
    assert res.guard_stopped == ["arxiv:2612.99002", "arxiv:2612.99005"]
    assert len(batch_ids(model.calls[0])) == 6                      # guard-stopped papers never reach the model
    assert {p["paper_id"] for p in res.shortlist} == strong | {"arxiv:2612.99003"}
    assert [s["paper_id"] for s in res.rerank.doc["selected"]] == ["arxiv:2612.99001", "arxiv:2612.99008", "arxiv:2612.99004"]
    assert len(res.papers) == 8
    for p in res.papers:
        assert schema_errors("paper_metadata.schema.json", p) == [], p["paper_id"]
    by_id = {p["paper_id"]: p["selection"] for p in res.papers}
    assert by_id["arxiv:2612.99002"]["coarse_reason"] == GUARD_REASON
    assert by_id["arxiv:2612.99002"]["coarse_alignment"] == 0
    assert by_id["arxiv:2612.99001"]["coarse_alignment"] == 4
    assert by_id["arxiv:2612.99002"]["keyword_guard_passed"] is False
    assert by_id["arxiv:2612.99003"]["keyword_guard_passed"] is True
    assert by_id["arxiv:2612.99001"]["keyword_guard_passed"] is None
    assert by_id["arxiv:2612.99001"]["rerank"]["selected"] is True
    assert "rerank" not in by_id["arxiv:2612.99009"]               # labelled no: never shortlisted
    assert 0 < res.cost_usd < 0.5 and quarantine.records == []



