"""Shared test helpers. No test makes a network call or spends money: model calls are fakes."""
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from researchpodcast.models import CostTracker, ModelConfig, ModelResponse
from researchpodcast.profiles import load_profile
from researchpodcast.quarantine import MemoryQuarantine
from researchpodcast.sources.arxiv import ArxivClient, fetch_new_papers, fetch_window

FIX = Path(__file__).parent / "fixtures" / "arxiv"


@dataclass
class FakeModel:
    """Returns scripted outputs. `script` items are strings or callables(call) -> str."""
    script: list
    calls: list = field(default_factory=list)
    input_tokens: int = 10_000
    output_tokens: int = 1_000

    def complete(self, *, model, system, messages, max_tokens, effort=None):
        call = {"model": model, "system": system, "messages": [dict(m) for m in messages], "max_tokens": max_tokens}
        self.calls.append(call)
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        text = item(call) if callable(item) else item
        return ModelResponse(text=text, input_tokens=self.input_tokens, output_tokens=self.output_tokens)


def batch_ids(call) -> list[str]:
    """paper_ids in the batch the fake model was sent."""
    return [p["paper_id"] for p in json.loads(call["messages"][0]["content"])["papers"]]


BAND = {"strong": 4, "possible": 2, "no": 0}


def label_all(label_for):
    """A scripted coarse reply giving every paper in the batch an alignment band.

    label_for(paper_id) returns a band 0-4, or a label name (strong=4, possible=2, no=0).
    """
    def band(pid):
        v = label_for(pid)
        return BAND[v] if isinstance(v, str) else v

    def reply(call):
        return json.dumps({"results": [{"paper_id": pid, "alignment": band(pid), "reason": f"test: band {band(pid)}"}
                                       for pid in batch_ids(call)]})
    return reply


@pytest.fixture
def ml_profile():
    return load_profile("ml")


@pytest.fixture
def model_config():
    return ModelConfig()


@pytest.fixture
def quarantine():
    return MemoryQuarantine()


@pytest.fixture
def cost():
    return CostTracker(ceiling_usd=8.0)


@pytest.fixture
def fetched_papers(ml_profile):
    """The synthetic ML listing, fetched through the real adapter with a fake HTTP layer."""
    pages = {0: (FIX / "ml_listing_page1.xml").read_bytes(), 5: (FIX / "ml_listing_page2.xml").read_bytes()}

    def get(url):
        return pages[int(parse_qs(urlparse(url).query)["start"][0])]

    now = datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)
    start, end = fetch_window(now, ml_profile.window_days)
    client = ArxivClient(http_get=get, sleep=lambda s: None, page_size=5)
    return fetch_new_papers(client, tranche="ml", categories=ml_profile.arxiv_categories, start=start, end=end, now=now)
