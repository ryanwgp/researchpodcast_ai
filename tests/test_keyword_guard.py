import pytest

from researchpodcast.profiles import KeywordGuard, load_profile
from researchpodcast.selection.keyword_guard import category_in, check, matching_terms

ML = load_profile("ml")


@pytest.mark.parametrize("text,term", [
    ("A new AI system", "AI"),
    ("LLMs write code", "LLM"),
    ("LLM-generated code", "LLM"),
    ("multi-agent systems with many agents", "agent"),
    ("a latent world-model", "world model"),
    ("Self-Improving agents", "self-improv*"),
    ("joint embedding predictive", "joint-embedding"),
])
def test_terms_match(text, term):
    assert matching_terms(text, [term]) == [term]


@pytest.mark.parametrize("text,term", [
    # A substring match on "AI" would pass nearly every abstract; whole words prevent that.
    ("As one driver said, we maintain the detail", "AI"),
    ("reagents and management", "agent"),
    ("the self-improvised dance", "self-improvement"),
])
def test_terms_do_not_match_inside_words(text, term):
    assert matching_terms(text, [term]) == []


def test_category_in_archive_and_exact():
    assert category_in("cond-mat.str-el", ["cond-mat"])
    assert category_in("quant-ph", ["quant-ph"])
    assert not category_in("quant-ph", ["quant"])
    assert not category_in("cs.CVX", ["cs.CV"])


def _paper(cats, title="Plain title", abstract="Nothing to see."):
    return {"categories": cats, "title": title, "abstract": abstract}


def test_guard_not_applied_to_unguarded_category():
    r = check(_paper(["cs.LG"]), ML.arxiv_categories, ML.keyword_guard)
    assert (r.applies, r.passed, r.keyword_guard_passed) == (False, True, None)


def test_guard_not_applied_when_cross_listed_in_unguarded_category():
    r = check(_paper(["cs.CV", "cs.LG"]), ML.arxiv_categories, ML.keyword_guard)
    assert not r.applies and r.passed


def test_guarded_only_paper_without_terms_is_stopped():
    r = check(_paper(["cs.CV", "eess.IV"]), ML.arxiv_categories, ML.keyword_guard)
    assert (r.applies, r.passed, r.keyword_guard_passed) == (True, False, False)


def test_guarded_only_paper_with_term_passes():
    r = check(_paper(["cs.SE"], title="Testing LLM-written programs"), ML.arxiv_categories, ML.keyword_guard)
    assert r.applies and r.passed and r.matched == ("LLM",)


def test_no_guard_in_profile():
    r = check(_paper(["hep-th"]), ("hep-th",), None)
    assert r.passed and not r.applies


def test_custom_guard():
    g = KeywordGuard(categories=("quant-ph",), match_any=("brain", "consciousness"))
    assert not check(_paper(["quant-ph"]), ("q-bio.NC", "quant-ph"), g).passed
    assert check(_paper(["quant-ph"], abstract="quantum models of consciousness"), ("q-bio.NC", "quant-ph"), g).passed
