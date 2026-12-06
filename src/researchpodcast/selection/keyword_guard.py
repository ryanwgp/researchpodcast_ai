"""Keyword guard: a cheap code check in front of the LLM coarse filter (DECISIONS D17, D20, D27).

Some broad categories (ML: cs.CV, cs.SE) would flood the coarse filter with off-topic papers.
A paper whose tranche categories are *all* guarded only goes on to the model if its title or
abstract mentions one of the profile's guard terms. A paper that is also listed in an unguarded
tranche category (for example cs.CV and cs.LG) always goes on: the guard only exists to stop
the broad categories on their own.

Matching rules (chosen so short terms like "AI" do not match inside "said" or "maintain"):
- case-insensitive, whole words or phrases;
- a trailing "s" or "es" is allowed ("agent" matches "agents", "LLM" matches "LLMs");
- spaces and hyphens inside a phrase are interchangeable ("world model" matches "world-model");
- a term ending in "*" is a prefix ("self-improv*" matches "self-improvement", "self-improving").
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from ..profiles import KeywordGuard


# arXiv archives that are split into subject classes. Listing one of these in a profile means the
# whole archive ('cond-mat' covers 'cond-mat.str-el'). Archives such as quant-ph or hep-th have no
# subject classes and are matched exactly.
ARCHIVES_WITH_SUBJECTS = frozenset(
    {"astro-ph", "cond-mat", "cs", "econ", "eess", "math", "nlin", "physics", "q-bio", "q-fin", "stat"}
)


def category_in(category: str, listed: tuple[str, ...] | list[str]) -> bool:
    """True if category is listed, or its whole archive is listed."""
    return any(
        category == c or (c in ARCHIVES_WITH_SUBJECTS and category.startswith(c + "."))
        for c in listed
    )


@lru_cache(maxsize=512)
def _term_pattern(term: str) -> re.Pattern[str]:
    prefix = term.endswith("*")
    words = re.split(r"[\s\-]+", term.rstrip("*").strip())
    body = r"[\s\-]+".join(re.escape(w) for w in words if w)
    tail = r"" if prefix else r"(?:e?s)?(?![\w])"
    return re.compile(r"(?<![\w])" + body + tail, re.IGNORECASE)


def matching_terms(text: str, terms: tuple[str, ...] | list[str]) -> list[str]:
    return [t for t in terms if _term_pattern(t).search(text)]


@dataclass(frozen=True)
class GuardResult:
    applies: bool          # was the paper subject to the guard at all
    passed: bool           # may it go on to the coarse filter
    matched: tuple[str, ...]

    @property
    def keyword_guard_passed(self) -> bool | None:
        """Value for paper_metadata.selection.keyword_guard_passed: only set when the guard applied."""
        return self.passed if self.applies else None


def check(paper: dict, tranche_categories: tuple[str, ...], guard: KeywordGuard | None) -> GuardResult:
    """Apply the guard to one paper_metadata document."""
    if guard is None:
        return GuardResult(False, True, ())
    in_tranche = [c for c in paper["categories"] if category_in(c, tranche_categories)]
    unguarded = [c for c in in_tranche if not category_in(c, guard.categories)]
    if not in_tranche or unguarded:
        return GuardResult(False, True, ())
    matched = tuple(matching_terms(f"{paper['title']}\n{paper['abstract']}", guard.match_any))
    return GuardResult(True, bool(matched), matched)
