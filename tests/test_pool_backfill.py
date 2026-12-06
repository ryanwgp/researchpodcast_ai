import json
from datetime import date, datetime, timezone
from urllib.parse import parse_qs, urlparse

from conftest import FIX, FakeModel, batch_ids, label_all
from researchpodcast.backfill import backfill, chunks
from researchpodcast.models import CostTracker
from researchpodcast.schemas import schema_errors
from researchpodcast.selection.pipeline import select_for_tranche
from researchpodcast.selection.pool import AVAILABLE, EXCLUDED, RETIRED, SELECTED, MemoryPool, pool_item
from researchpodcast.sources.arxiv import ArxivClient

DAY = date(2026, 12, 6)
PAGES = {0: (FIX / "ml_listing_page1.xml").read_bytes(), 5: (FIX / "ml_listing_page2.xml").read_bytes()}
BANDS = {"arxiv:2612.99001": 4, "arxiv:2612.99003": 2, "arxiv:2612.99004": 4, "arxiv:2612.99006": 1,
         "arxiv:2612.99008": 3, "arxiv:2612.99009": 0}


def _arxiv():
    urls = []

    def get(url):
        urls.append(url)
        return PAGES[int(parse_qs(urlparse(url).query)["start"][0])]
    client = ArxivClient(http_get=get, sleep=lambda s: None, page_size=5)
    return client, urls


def _backfill(pool, model, model_config, quarantine):
    arxiv, urls = _arxiv()
    rep = backfill(_profile(), on=DAY, window_days=91, arxiv=arxiv, pool=pool, client=model,
                   config=model_config, quarantine=quarantine, cost=CostTracker(8.0), run_id="bf1")
    return rep, urls


def _profile():
    from researchpodcast.profiles import load_profile
    return load_profile("ml")


def test_chunks_cover_window_without_gaps():
    a = datetime(2026, 9, 6, tzinfo=timezone.utc)
    b = datetime(2026, 12, 6, tzinfo=timezone.utc)
    cs = chunks(a, b, 30)
    assert len(cs) == 4 and cs[0][0] == a and cs[-1][1] == b
    assert all(x[1] == y[0] for x, y in zip(cs, cs[1:]))


def test_backfill_scores_and_fills_pool(model_config, quarantine):
    pool = MemoryPool()
    model = FakeModel([label_all(lambda pid: BANDS.get(pid, 0))])
    rep, urls = _backfill(pool, model, model_config, quarantine)
    assert len(urls) == 8                                  # 4 monthly chunks x 2 pages
    assert "submittedDate:[202609060000 TO 202610060000]" in parse_qs(urlparse(urls[0]).query)["search_query"][0]
    assert (rep.fetched, rep.guard_stopped, rep.scored, rep.added_to_pool) == (8, 2, 6, 8)
    assert rep.by_alignment == {4: 2, 0: 3, 2: 1, 1: 1, 3: 1}
    it = pool.items[("arxiv:2612.99002", "ml")]           # stopped by the guard: kept with alignment 0
    assert it["alignment"] == 0 and it["label"] == "no"
    it = pool.items[("arxiv:2612.99001", "ml")]
    assert it["paper"]["intake"] == "backlog_harvest" and it["prompt_version"] == "relevance-coarse-0.3.0"
    assert len(it["profile_version"]) == 12 and it["status"] == AVAILABLE
    assert schema_errors("paper_metadata.schema.json", it["paper"]) == []


def test_backfill_rerun_skips_known_papers(model_config, quarantine):
    pool = MemoryPool()
    _backfill(pool, FakeModel([label_all(lambda pid: 3)]), model_config, quarantine)
    model = FakeModel([label_all(lambda pid: 3)])
    rep, _ = _backfill(pool, model, model_config, quarantine)
    assert rep.fetched == 0 and rep.added_to_pool == 0 and model.calls == []


def _item(pid, alignment, submitted="2026-11-01T00:00:00Z"):
    paper = {"paper_id": pid, "published": submitted, "title": "T", "abstract": "A", "categories": ["cs.LG"]}
    c = {"alignment": alignment, "label": "strong" if alignment >= 3 else "possible" if alignment else "no", "reason": "r"}
    return pool_item(paper, "ml", c, prompt_version="p", profile_ver="v", scored_at="2026-12-06T00:00:00Z")


def test_available_filters_alignment_age_and_status():
    pool = MemoryPool()
    pool.add([_item("arxiv:a", 3), _item("arxiv:zero", 0), _item("arxiv:old", 4, "2026-09-01T00:00:00Z"),
              _item("arxiv:b", 2)])
    pool.items[("arxiv:b", "ml")]["status"] = SELECTED
    assert [i["paper_id"] for i in pool.available("ml", DAY)] == ["arxiv:a"]
    assert pool.available("physics", DAY) == []


def test_add_never_reopens_a_paper():
    pool = MemoryPool()
    pool.add([_item("arxiv:a", 3)])
    pool.items[("arxiv:a", "ml")]["status"] = EXCLUDED
    assert pool.add([_item("arxiv:a", 4)]) == 0
    assert pool.items[("arxiv:a", "ml")]["status"] == EXCLUDED


def test_apply_rerank_lifecycle():
    pool = MemoryPool(max_appearances=2)
    pool.add([_item(f"arxiv:{c}", 3) for c in "abcd"])
    doc = {"selected": [{"paper_id": "arxiv:a"}],
           "ranked": [{"paper_id": "arxiv:a"}, {"paper_id": "arxiv:b"}, {"paper_id": "arxiv:c"}],
           "excluded": [{"paper_id": "arxiv:d"}]}
    pool.apply_rerank("ml", doc)
    st = {pid: it["status"] for (pid, _), it in pool.items.items()}
    assert st == {"arxiv:a": SELECTED, "arxiv:b": AVAILABLE, "arxiv:c": AVAILABLE, "arxiv:d": EXCLUDED}
    pool.apply_rerank("ml", {"selected": [], "ranked": [{"paper_id": "arxiv:b"}], "excluded": []})
    assert pool.items[("arxiv:b", "ml")]["status"] == RETIRED
    assert pool.items[("arxiv:c", "ml")]["shortlist_appearances"] == 1


def test_from_config():
    pool = MemoryPool.from_config()
    assert pool.max_appearances == 4 and pool.recency.window_days == 91 and pool.recency.floor == 0.75


def test_weekly_and_backlog_compete_in_one_pool(fetched_papers, ml_profile, model_config, quarantine):
    """Backlog paper (alignment 4, 30 days old: score 3.67) outranks a new alignment-3 paper (3.0)."""
    pool = MemoryPool()
    backlog = _item("arxiv:2611.00042", 4, "2026-11-06T00:00:00Z")
    backlog["paper"] = {**fetched_papers[0], "paper_id": "arxiv:2611.00042", "source_id": "2611.00042",
                        "published": "2026-11-06T00:00:00Z", "intake": "backlog_harvest",
                        "links": {"abstract_page": "https://arxiv.org/abs/2611.00042", "html": None, "pdf": None}}
    pool.add([backlog])
    weekly_bands = {"arxiv:2612.99001": 3, "arxiv:2612.99008": 2}

    def rerank_reply(call):
        sent = json.loads(call["messages"][0]["content"])["shortlist"]
        ids = [p["paper_id"] for p in sent]
        assert ids[0] == "arxiv:2611.00042" and sent[0]["origin"] == "backlog" and sent[0]["age_days"] == 30
        return json.dumps({"selection_mode": "pure_relevance", "mode_reason": "t", "exploration_pick": False,
                           "selected": [{"paper_id": ids[0], "role": "relevance", "significance": "s",
                                         "rationale": "From November: ..."}],
                           "ranked": [{"paper_id": p, "rank": i, "note": "n"} for i, p in enumerate(ids, 1)],
                           "excluded": [], "empty_slots_reason": "Only one paper clears the bar."})

    model = FakeModel([label_all(lambda pid: weekly_bands.get(pid, 0)), rerank_reply])
    res = select_for_tranche(fetched_papers, ml_profile, episode_id="weekly-2026-12-06", episode_date=DAY,
                             client=model, config=model_config, quarantine=quarantine, cost=CostTracker(8.0),
                             run_id="run1", pool=pool)
    assert [e["paper_id"] for e in res.shortlist] == ["arxiv:2611.00042", "arxiv:2612.99001", "arxiv:2612.99008"]
    assert [e["score"] for e in res.shortlist] == [3.6703, 2.9588, 1.956]   # ages 30, 5 and 8 days
    assert pool.items[("arxiv:2611.00042", "ml")]["status"] == SELECTED
    assert pool.items[("arxiv:2612.99001", "ml")]["shortlist_appearances"] == 1
    assert len(pool.items) == 9                        # 8 weekly papers joined the pool
    by_id = {p["paper_id"]: p for p in res.papers}
    assert by_id["arxiv:2611.00042"]["selection"]["rerank"]["selected"] is True
    for p in res.papers:
        assert schema_errors("paper_metadata.schema.json", p) == [], p["paper_id"]
    assert len(batch_ids(model.calls[0])) == 6         # backlog paper is not re-scored
