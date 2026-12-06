"""Assemble the profile part of the relevance prompts (prompts/README.md: code appends the profile)."""
from __future__ import annotations

import copy

import yaml

from ..profiles import Profile


def profile_for_prompt(profile: Profile) -> str:
    """The tranche profile as YAML, without examples marked verified: false.

    Unverified example IDs have not been checked against arXiv, so the model must not be told they
    are real examples of the listener's taste. YAML comments are dropped in the process.
    """
    data = copy.deepcopy(profile.data)
    for kind in ("wanted", "not_wanted"):
        exs = (data.get("examples") or {}).get(kind)
        if exs:
            data["examples"][kind] = [e for e in exs if e.get("verified") is not False]
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=10_000)


def watched_topics_block(topics: list[dict]) -> str:
    """Active watched topics (D11), e.g. [{'phrase': 'JEPA', 'weight': 'high'}]."""
    if not topics:
        return "Watched topics: none."
    lines = [f"- {t['phrase']} (weight: {t.get('weight', 'medium')})" for t in topics]
    return "Watched topics:\n" + "\n".join(lines)
