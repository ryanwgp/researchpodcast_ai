"""arXiv fetch, on saved (synthetic) listings. No network: the HTTP call is replaced by fixtures."""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import urllib.error

import pytest

from researchpodcast.profiles import load_profile
from researchpodcast.schemas import schema_errors
from researchpodcast.selection.keyword_guard import check
from researchpodcast.sources.arxiv import (
    ArxivClient, ArxivError, build_search_query, fetch_new_papers, fetch_window, parse_feed,
)

FIX = Path(__file__).parent / "fixtures" / "arxiv"
ML = load_profile("ml")
NOW = datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)
START, END = fetch_window(NOW, ML.window_days)


class FakeHttp:
    """Serves fixture pages by the 'start' parameter; records every URL; can fail first."""

    def __init__(self, pages, failures=()):
        self.pages, self.failures, self.urls = pages, list(failures), []

    def __call__(self, url):
        self.urls.append(url)
        if self.failures:
            f = self.failures.pop(0)
            if isinstance(f, Exception):
                raise f
            return f
        start = int(parse_qs(urlparse(url).query)["start"][0])
        return self.pages[start]


class FakeClock:
    def __init__(self):
        self.t, self.sleeps = 0.0, []

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s

    def mono(self):
        return self.t


def _pages():
    return {0: (FIX / "ml_listing_page1.xml").read_bytes(), 5: (FIX / "ml_listing_page2.xml").read_bytes()}


def _client(http, clock=None):
    clock = clock or FakeClock()
    return ArxivClient(http_get=http, sleep=clock.sleep, monotonic=clock.mono, page_size=5)


def test_window_includes_announcement_overlap():
    assert (END - START).days == 10
    assert END == NOW


def test_build_query():
    q = build_search_query(["cs.LG", "cs.CV"], START, END)
    assert q == "(cat:cs.LG OR cat:cs.CV) AND submittedDate:[202611260600 TO 202612060600]"
    assert "cat:cond-mat.*" in build_search_query(["cond-mat", "quant-ph"], START, END)
    assert "cat:quant-ph)" in build_search_query(["cond-mat", "quant-ph"], START, END)


def test_parse_feed_fields():
    feed = parse_feed(_pages()[5])
    assert (feed.total_results, feed.start_index, len(feed.entries)) == (9, 5, 5)
    e = next(x for x in feed.entries if x["source_id"] == "2612.99008")
    assert e["version"] == "v2"
    assert e["doi"] == "10.0000/example.2026.001"
    assert e["journal_ref"].startswith("Fictional Journal")
    assert e["authors"][0] == {"name": "I. Synthetic", "affiliations": ["Example University"]}
    assert e["primary_category"] == "cs.AI"
    assert e["abstract"].startswith("We evaluate")  # whitespace normalised
    assert e["links"]["pdf"] == "https://arxiv.org/pdf/2612.99008v2"


def test_api_error_entry_raises_without_retry():
    clock = FakeClock()
    http = FakeHttp({}, failures=[(FIX / "api_error.xml").read_bytes()])
    with pytest.raises(ArxivError, match="arXiv API error"):
        _client(http, clock).search("bad")
    assert len(http.urls) == 1


def test_fetch_new_papers_filters_and_validates():
    http = FakeHttp(_pages())
    papers = fetch_new_papers(_client(http), tranche="ml", categories=ML.arxiv_categories,
                              start=START, end=END, now=NOW)
    ids = [p["paper_id"] for p in papers]
    # 2611.88007 is a new version of a 2025 paper: dropped. 2612.99001 appears on both pages: kept once.
    assert ids == ["arxiv:2612.99001", "arxiv:2612.99002", "arxiv:2612.99003", "arxiv:2612.99004",
                   "arxiv:2612.99005", "arxiv:2612.99006", "arxiv:2612.99008", "arxiv:2612.99009"]
    for p in papers:
        assert schema_errors("paper_metadata.schema.json", p) == [], p["paper_id"]
    assert papers[0]["links"]["abstract_page"] == "https://arxiv.org/abs/2612.99001"
    assert papers[0]["fetched_at"] == "2026-12-06T06:00:00Z"


def test_seen_ids_are_skipped():
    papers = fetch_new_papers(_client(FakeHttp(_pages())), tranche="ml", categories=ML.arxiv_categories,
                              start=START, end=END, seen_ids={"arxiv:2612.99001", "arxiv:2612.99008"}, now=NOW)
    assert "arxiv:2612.99001" not in [p["paper_id"] for p in papers]
    assert len(papers) == 6


def test_paper_outside_tranche_categories_dropped():
    papers = fetch_new_papers(_client(FakeHttp(_pages())), tranche="ml", categories=("cs.LG",),
                              start=START, end=END, now=NOW)
    assert {p["paper_id"] for p in papers} == {"arxiv:2612.99001", "arxiv:2612.99006"}


def test_requests_are_spaced_three_seconds_apart():
    clock = FakeClock()
    http = FakeHttp(_pages())
    _client(http, clock).search("q")
    assert len(http.urls) == 2
    assert clock.sleeps == [3.0]


def test_transient_failures_are_retried():
    clock = FakeClock()
    http = FakeHttp(_pages(), failures=[urllib.error.URLError("reset"), (FIX / "empty_page.xml").read_bytes()])
    entries = _client(http, clock).search("q")
    assert len(entries) == 10 and len(http.urls) == 4


def test_gives_up_after_max_attempts():
    http = FakeHttp({}, failures=[urllib.error.URLError("down")] * 4)
    with pytest.raises(ArxivError, match="after 4 attempts"):
        _client(http).search("q")


def test_keyword_guard_on_fetched_listing():
    papers = fetch_new_papers(_client(FakeHttp(_pages())), tranche="ml", categories=ML.arxiv_categories,
                              start=START, end=END, now=NOW)
    stopped = {p["paper_id"] for p in papers if not check(p, ML.arxiv_categories, ML.keyword_guard).passed}
    # Fog detection (cs.CV only, abstract says "said", "maintain", "detail") and build-system survey (cs.SE only).
    assert stopped == {"arxiv:2612.99002", "arxiv:2612.99005"}
