"""Named validation rules that JSON Schema cannot express (DECISIONS D18, schemas/README.md).

Each rule returns a list of RuleError; empty means the document passes. Stage code never
re-implements these checks inline, so a failure can always be traced to its rule ID.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class RuleError:
    rule_id: str
    message: str
    pointer: str | None = None

    def __str__(self) -> str:
        return f"{self.rule_id}: {self.message}"


def v8_strip_provenance(doc: dict) -> list[RuleError]:
    """V8: model output must not carry provenance; code adds it. Strips in place and reports it."""
    if "provenance" in doc:
        del doc["provenance"]
        return [RuleError("V8", "model output included provenance; stripped", "/provenance")]
    return []


def v13_coarse_coverage(doc: dict, input_ids: list[str]) -> list[RuleError]:
    """V13: exactly one result per input paper, no unknown IDs, in input order."""
    got = [r.get("paper_id") for r in doc.get("results", [])]
    errs = []
    known = set(input_ids)
    for pid, n in Counter(got).items():
        if n > 1:
            errs.append(RuleError("V13", f"{pid} has {n} results; give exactly one"))
    for pid in got:
        if pid not in known:
            errs.append(RuleError("V13", f"{pid} is not in this batch"))
    missing = [pid for pid in input_ids if pid not in set(got)]
    if missing:
        errs.append(RuleError("V13", f"no result for {len(missing)} paper(s): {', '.join(missing)}"))
    if not errs and got != input_ids:
        errs.append(RuleError("V13", "results are not in input order"))
    return errs


def v14_rerank(doc: dict, *, shortlist: dict[str, str], slots: int, exploration_week: bool,
               selected_elsewhere: set[str] = frozenset()) -> list[RuleError]:
    """V14: slot count, shortlist membership, one tranche per paper per episode, empty-slot reason.

    Also checks the shape the rerank prompt asks for, so a malformed selection is retried rather
    than passed on: every shortlisted paper is either ranked or excluded (once); selected papers
    are ranked; ranks run 1..n; roles fit the selection mode; an exploration pick is a 'possible'
    paper and only happens in an exploration week.

    shortlist maps paper_id -> coarse label.
    """
    E = lambda msg: RuleError("V14", msg)  # noqa: E731
    errs: list[RuleError] = []
    selected = doc.get("selected", [])
    ranked = doc.get("ranked", [])
    excluded = doc.get("excluded", [])
    sel_ids = [s["paper_id"] for s in selected]
    rank_ids = [r["paper_id"] for r in ranked]
    excl_ids = [x["paper_id"] for x in excluded]

    if len(selected) > slots:
        errs.append(E(f"{len(selected)} papers selected for {slots} slot(s)"))
    for pid in set(sel_ids + rank_ids + excl_ids):
        if pid not in shortlist:
            errs.append(E(f"{pid} is not in the shortlist"))
    for pid, n in Counter(sel_ids).items():
        if n > 1:
            errs.append(E(f"{pid} selected {n} times"))
    for pid in sel_ids:
        if pid in selected_elsewhere:
            errs.append(E(f"{pid} is already selected in another tranche this episode"))
    if len(selected) < slots and not doc.get("empty_slots_reason"):
        errs.append(E(f"{slots - len(selected)} slot(s) empty but empty_slots_reason is missing"))

    counts = Counter(rank_ids + excl_ids)
    for pid in shortlist:
        if counts[pid] == 0:
            errs.append(E(f"{pid} is neither ranked nor excluded"))
        elif counts[pid] > 1:
            errs.append(E(f"{pid} appears {counts[pid]} times across ranked and excluded"))
    for pid in sel_ids:
        if pid not in rank_ids:
            errs.append(E(f"selected paper {pid} must also be ranked"))
    if sorted(r["rank"] for r in ranked) != list(range(1, len(ranked) + 1)):
        errs.append(E("ranks must run 1..n without gaps or repeats"))

    roles = [s["role"] for s in selected]
    mode = doc.get("selection_mode")
    content_roles = [r for r in roles if r != "exploration"]
    if mode == "anchor_plus_context":
        if content_roles.count("anchor") != 1:
            errs.append(E("anchor_plus_context needs exactly one anchor"))
        if any(r not in ("anchor", "supporting", "challenging") for r in content_roles):
            errs.append(E("anchor_plus_context allows roles anchor, supporting, challenging (plus exploration)"))
    elif mode == "pure_relevance":
        if any(r != "relevance" for r in content_roles):
            errs.append(E("pure_relevance allows role relevance (plus exploration)"))

    explorers = [s["paper_id"] for s in selected if s["role"] == "exploration"]
    if explorers and not exploration_week:
        errs.append(E("exploration pick made, but this is not an exploration week"))
    if len(explorers) > 1:
        errs.append(E("at most one exploration pick"))
    for pid in explorers:
        if shortlist.get(pid) != "possible":
            errs.append(E(f"exploration pick {pid} must be labelled 'possible' by the coarse pass"))
    if bool(doc.get("exploration_pick", False)) != bool(explorers):
        errs.append(E("exploration_pick must be true exactly when a paper has role exploration"))
    return errs
