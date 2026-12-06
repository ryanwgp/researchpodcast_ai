import pytest

from researchpodcast.profiles import load_profile, normalise_paper_id


@pytest.mark.parametrize("raw", ["arXiv:2612.05882", "2612.05882", "arxiv:2612.05882v3", "2612.05882v1"])
def test_normalise_paper_id(raw):
    assert normalise_paper_id(raw) == "arxiv:2612.05882"


def test_normalise_rejects_non_arxiv():
    with pytest.raises(ValueError):
        normalise_paper_id("10.1101/2025.01.01.123456")


@pytest.mark.parametrize("tranche", ["ml", "physics", "brain"])
def test_profiles_load(tranche):
    p = load_profile(tranche)
    assert p.tranche == tranche and p.slots >= 1 and p.arxiv_categories


def test_ml_profile_sources():
    p = load_profile("ml")
    assert p.slots == 3 and p.window_days == 7
    assert set(p.keyword_guard.categories) == {"cs.CV", "cs.SE"}
    assert set(p.keyword_guard.categories) <= set(p.arxiv_categories)


def test_unverified_examples_left_out_by_default():
    p = load_profile("ml")
    assert "arxiv:2612.00239" not in p.example_ids("not_wanted")
    assert "arxiv:2612.00239" in p.example_ids("not_wanted", verified_only=False)
    assert "arxiv:2612.05882" in p.example_ids("wanted")
