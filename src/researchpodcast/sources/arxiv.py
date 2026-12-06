"""arXiv source adapter: fetch a tranche's new papers and map them to paper_metadata (D18, handover [1]).

How the weekly fetch finds "new" papers
---------------------------------------
The arXiv API filters on submission date, but a paper only becomes visible in the API once arXiv
*announces* it, which can be up to about three days after submission (a paper submitted on
Friday afternoon is announced on Sunday evening). A window of exactly 7 days would therefore miss
papers submitted near its end: they are not visible yet this week and fall outside next week's
window. So the query window reaches back `window_days + overlap_days`, and papers already seen
in an earlier run are dropped by ID. The seen-ID set will come from DynamoDB (D21); for now the
caller passes it in.

"New" means the paper's first version was submitted inside the window. Later versions of older
papers are dropped (a revised paper is not news in this pipeline).

arXiv API terms (checked 2026-12-06, info.arxiv.org/help/api/tou.html): at most one request every
three seconds, one connection at a time. Results are paged, at most 2,000 per request.
"""
from __future__ import annotations

import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from ..profiles import normalise_paper_id
from ..schemas import SCHEMA_VERSION
from ..selection.keyword_guard import ARCHIVES_WITH_SUBJECTS, category_in

log = logging.getLogger(__name__)

API_URL = "https://export.arxiv.org/api/query"
MIN_INTERVAL_S = 3.0
PAGE_SIZE = 2000
USER_AGENT = "researchpodcast/0.0.1 (personal research digest)"

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
    "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
}


_VERSIONED_ID = re.compile(r"^(.+?)(?:v(\d+))?$")


class ArxivError(RuntimeError):
    pass


# ---------------------------------------------------------------- query

def _fmt(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y%m%d%H%M")


def build_search_query(categories: Iterable[str], start: datetime, end: datetime) -> str:
    """arXiv search_query for papers in any of the categories, submitted in [start, end] (GMT)."""
    cats = []
    for c in categories:
        # A whole archive (physics profile: 'cond-mat') needs a wildcard. Not yet exercised
        # against the live API: verify before the physics tranche is built.
        cats.append(f"cat:{c}.*" if c in ARCHIVES_WITH_SUBJECTS else f"cat:{c}")
    if not cats:
        raise ValueError("no categories")
    return f"({' OR '.join(cats)}) AND submittedDate:[{_fmt(start)} TO {_fmt(end)}]"


def fetch_window(now: datetime, window_days: int, overlap_days: int = 3) -> tuple[datetime, datetime]:
    """The submission-date window to query, including the announcement-lag overlap (see module doc)."""
    return now - timedelta(days=window_days + overlap_days), now


# ---------------------------------------------------------------- parsing

@dataclass
class Feed:
    total_results: int
    start_index: int
    entries: list[dict] = field(default_factory=list)


def _text(el: ET.Element | None) -> str | None:
    if el is None or el.text is None:
        return None
    return " ".join(el.text.split())


def _https(url: str) -> str:
    return "https://" + url[len("http://"):] if url.startswith("http://") else url


def parse_feed(xml_bytes: bytes) -> Feed:
    """Parse one Atom page from the arXiv API into plain entry dicts."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as e:
        raise ArxivError(f"unparseable arXiv response: {e}") from e
    total = int(_text(root.find("opensearch:totalResults", NS)) or 0)
    start = int(_text(root.find("opensearch:startIndex", NS)) or 0)
    entries = []
    for e in root.findall("atom:entry", NS):
        id_url = _text(e.find("atom:id", NS)) or ""
        if "/api/errors" in id_url:  # the API reports query errors as a pseudo-entry
            raise ArxivError(f"arXiv API error: {_text(e.find('atom:summary', NS))}")
        m = _VERSIONED_ID.match(id_url.rsplit("/abs/", 1)[-1])
        base, ver = m.group(1), m.group(2)
        links = {"abstract_page": None, "pdf": None}
        for link in e.findall("atom:link", NS):
            if link.get("rel") == "alternate":
                links["abstract_page"] = _https(link.get("href", ""))
            elif link.get("title") == "pdf":
                links["pdf"] = _https(link.get("href", ""))
        authors = []
        for a in e.findall("atom:author", NS):
            author = {"name": _text(a.find("atom:name", NS))}
            affs = [_text(x) for x in a.findall("arxiv:affiliation", NS) if _text(x)]
            if affs:
                author["affiliations"] = affs
            authors.append(author)
        primary = e.find("arxiv:primary_category", NS)
        categories = [c.get("term") for c in e.findall("atom:category", NS) if c.get("term")]
        entries.append({
            "source_id": base,
            "version": f"v{ver}" if ver else "v1",
            "title": _text(e.find("atom:title", NS)),
            "abstract": _text(e.find("atom:summary", NS)),
            "authors": authors,
            "categories": categories,
            "primary_category": primary.get("term") if primary is not None else (categories[0] if categories else None),
            "published": _text(e.find("atom:published", NS)),
            "updated": _text(e.find("atom:updated", NS)),
            "doi": _text(e.find("arxiv:doi", NS)),
            "journal_ref": _text(e.find("arxiv:journal_ref", NS)),
            "comment": _text(e.find("arxiv:comment", NS)),
            "links": links,
        })
    return Feed(total, start, entries)


def _iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def to_paper_metadata(entry: dict, tranche: str, fetched_at: datetime) -> dict:
    """Map one parsed entry to a paper_metadata document (schemas/paper_metadata.schema.json)."""
    doc = {
        "schema_version": SCHEMA_VERSION,
        "paper_id": normalise_paper_id(entry["source_id"]),
        "source": "arxiv",
        "source_id": entry["source_id"],
        "version": entry["version"],
        "title": entry["title"],
        "abstract": entry["abstract"],
        "authors": entry["authors"],
        "categories": entry["categories"],
        "primary_category": entry["primary_category"],
        "published": entry["published"],
        "doi": entry["doi"],
        "journal_ref": entry["journal_ref"],
        "links": {
            "abstract_page": f"https://arxiv.org/abs/{entry['source_id']}",  # unversioned: always the latest
            # Not every paper has an HTML version; the reader stage resolves it (D7). Unknown here.
            "html": None,
            "pdf": entry["links"]["pdf"],
        },
        "tranche": tranche,
        "intake": "weekly_fetch",
        "fetched_at": fetched_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    if entry.get("updated"):
        doc["updated"] = entry["updated"]
    return doc


# ---------------------------------------------------------------- client

HttpGet = Callable[[str], bytes]


def _urllib_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


class ArxivClient:
    """Polite arXiv API client: one request at a time, at least 3 seconds apart, with retries.

    http_get, sleep and monotonic are injectable so tests run without network or real waiting.
    """

    def __init__(self, http_get: HttpGet = _urllib_get, sleep: Callable[[float], None] = time.sleep,
                 monotonic: Callable[[], float] = time.monotonic, max_attempts: int = 4,
                 page_size: int = PAGE_SIZE):
        self._get = http_get
        self._sleep = sleep
        self._mono = monotonic
        self._last: float | None = None
        self.max_attempts = max_attempts
        self.page_size = page_size
        self.requests_made = 0

    def _throttled_get(self, url: str) -> bytes:
        if self._last is not None:
            wait = MIN_INTERVAL_S - (self._mono() - self._last)
            if wait > 0:
                self._sleep(wait)
        try:
            return self._get(url)
        finally:
            self._last = self._mono()
            self.requests_made += 1

    def _page(self, query: str, start: int) -> Feed:
        params = {"search_query": query, "start": start, "max_results": self.page_size,
                  "sortBy": "submittedDate", "sortOrder": "ascending"}
        url = f"{API_URL}?{urllib.parse.urlencode(params)}"
        last_err: Exception | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                feed = parse_feed(self._throttled_get(url))
                # The API occasionally returns an empty page mid-result-set; treat as transient.
                if not feed.entries and start < feed.total_results:
                    raise ArxivError(f"empty page at start={start} of {feed.total_results}")
                return feed
            except (urllib.error.URLError, TimeoutError, ArxivError) as e:
                if isinstance(e, ArxivError) and str(e).startswith("arXiv API error"):
                    raise  # a bad query will not get better by retrying
                last_err = e
                log.warning("arXiv request failed (attempt %d/%d): %s", attempt, self.max_attempts, e)
                if attempt < self.max_attempts:
                    self._sleep(MIN_INTERVAL_S * 2 ** attempt)
        raise ArxivError(f"arXiv request failed after {self.max_attempts} attempts: {last_err}")

    def search(self, query: str) -> list[dict]:
        entries: list[dict] = []
        start = 0
        while True:
            feed = self._page(query, start)
            entries.extend(feed.entries)
            start += len(feed.entries)
            if not feed.entries or start >= feed.total_results:
                return entries


def fetch_new_papers(client: ArxivClient, *, tranche: str, categories: Iterable[str],
                     start: datetime, end: datetime, seen_ids: set[str] | frozenset[str] = frozenset(),
                     now: datetime | None = None) -> list[dict]:
    """New papers for one tranche as paper_metadata documents, deduplicated, oldest first.

    Keeps a paper only if its first version was submitted in [start, end], it has not been seen
    before, and at least one of its categories belongs to the tranche.
    """
    categories = tuple(categories)
    fetched_at = now or datetime.now(timezone.utc)
    out: dict[str, dict] = {}
    for entry in client.search(build_search_query(categories, start, end)):
        if not entry["published"] or not (start <= _iso(entry["published"]) <= end):
            continue  # a revised version of an older paper
        if not any(category_in(c, categories) for c in entry["categories"]):
            continue
        if not entry["title"] or not entry["abstract"] or not entry["authors"]:
            log.warning("skipping incomplete arXiv entry %s", entry["source_id"])
            continue
        doc = to_paper_metadata(entry, tranche, fetched_at)
        if doc["paper_id"] in seen_ids or doc["paper_id"] in out:
            continue
        out[doc["paper_id"]] = doc
    return list(out.values())
