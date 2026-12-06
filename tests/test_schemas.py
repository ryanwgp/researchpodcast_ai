"""Checks that every schema is valid, cross-file refs resolve, and key guardrail rules reject bad documents."""
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"
BASE = "https://researchpodcast.local/schemas/"


def _load(name):
    return json.loads((SCHEMA_DIR / name).read_text())


SCHEMAS = {p.name: json.loads(p.read_text()) for p in SCHEMA_DIR.glob("*.schema.json")}
REGISTRY = Registry().with_resources(
    [(BASE + name, Resource.from_contents(s)) for name, s in SCHEMAS.items()]
)


def validator(name):
    return Draft202012Validator(SCHEMAS[name], registry=REGISTRY)


def errors(name, doc):
    return list(validator(name).iter_errors(doc))


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_schema_is_valid(name):
    Draft202012Validator.check_schema(SCHEMAS[name])
    assert SCHEMAS[name]["$id"] == BASE + name


NOTE = json.loads((SCHEMA_DIR / "examples" / "paper_note.example.json").read_text())


def test_example_note_validates():
    assert errors("paper_note.schema.json", NOTE) == []


def test_rating_without_evidence_rejected():
    doc = copy.deepcopy(NOTE)
    doc["claims"][0]["evidence"] = []  # partially_supported with no quotes
    assert errors("paper_note.schema.json", doc)


def test_overclaimed_needs_a_named_check():
    doc = copy.deepcopy(NOTE)
    c = doc["claims"][0]
    c["rating"] = "overclaimed"
    c["field_checks"] = []
    c["overreach_flags"] = []
    assert errors("paper_note.schema.json", doc)


def test_more_than_five_claims_rejected():
    doc = copy.deepcopy(NOTE)
    doc["claims"] = [copy.deepcopy(NOTE["claims"][0]) for _ in range(6)]
    assert errors("paper_note.schema.json", doc)


SYNTH = {
    "schema_version": "0.1.0",
    "synthesis_id": "syn-1",
    "episode_id": "weekly-2026-12-06",
    "segment": "ml_weekly",
    "revision": 0,
    "provenance": {"stage": "synthesizer", "model": "m", "prompt_version": "p", "run_id": "r", "created_at": "2026-12-06T03:00:00Z"},
    "selection": {
        "mode": "pure_relevance",
        "papers": [{"paper_id": "arxiv:1", "role": "relevance"}, {"paper_id": "arxiv:2", "role": "relevance"}],
        "on_air_disclosure": "These were this week's most relevant papers; they were not chosen to fit together.",
    },
    "shared_theme_status": "no_shared_theme",
    "themes": [],
    "agreements": [],
    "conflicts": [],
    "comparisons": [],
    "outliers": [{"paper_id": "arxiv:1", "why_it_does_not_fit": "x"}, {"paper_id": "arxiv:2", "why_it_does_not_fit": "y"}],
    "scope_attestation": "claims_limited_to_selected_papers_no_field_trends",
}


def test_no_theme_synthesis_validates():
    assert errors("synthesis.schema.json", SYNTH) == []


def test_no_theme_with_themes_rejected():
    doc = copy.deepcopy(SYNTH)
    doc["themes"] = [{
        "theme_id": "T1", "statement": "s", "papers": ["arxiv:1", "arxiv:2"],
        "supporting_claims": [{"paper_id": "arxiv:1", "claim_id": "C1"}, {"paper_id": "arxiv:2", "claim_id": "C1"}],
        "support_level": "mixed", "caveats": [],
    }]
    assert errors("synthesis.schema.json", doc)


def test_single_paper_theme_rejected():
    doc = copy.deepcopy(SYNTH)
    doc["shared_theme_status"] = "themes_found"
    doc["themes"] = [{
        "theme_id": "T1", "statement": "s", "papers": ["arxiv:1"],
        "supporting_claims": [{"paper_id": "arxiv:1", "claim_id": "C1"}],
        "support_level": "mixed", "caveats": [],
    }]
    assert errors("synthesis.schema.json", doc)


def test_revision_requires_responses():
    doc = copy.deepcopy(SYNTH)
    doc["revision"] = 1
    assert errors("synthesis.schema.json", doc)


CRITIC = {
    "schema_version": "0.1.0",
    "review_id": "rev-1",
    "episode_id": "weekly-2026-12-06",
    "mode": "synthesis",
    "target": {"kind": "synthesis", "id": "syn-1", "revision": 0},
    "loop": 1,
    "provenance": {"stage": "critic", "model": "m2", "prompt_version": "p", "run_id": "r", "created_at": "2026-12-06T03:10:00Z"},
    "checks_performed": [{"check": "false_trend_check", "result": "fail"}],
    "findings": [{
        "finding_id": "F1", "severity": "blocking", "category": "false_trend",
        "location": {"pointer": "/themes/0/statement"}, "explanation": "e", "required_change": "c",
    }],
    "verdict": "revise",
    "approved_content": [],
    "sources_consulted": [],
}


def test_critic_revise_validates():
    assert errors("critic_findings.schema.json", CRITIC) == []


def test_critic_cannot_approve_with_blocking_finding():
    doc = copy.deepcopy(CRITIC)
    doc["verdict"] = "approve"
    assert errors("critic_findings.schema.json", doc)


def test_critic_cannot_request_third_loop():
    doc = copy.deepcopy(CRITIC)
    doc["loop"] = 2
    assert errors("critic_findings.schema.json", doc)


def test_wording_approval_needs_wording():
    doc = copy.deepcopy(CRITIC)
    doc["approved_content"] = [{"pointer": "/themes/0", "status": "approved_with_wording"}]
    assert errors("critic_findings.schema.json", doc)


SCRIPT_BLOCK_OK = {"block_id": "S1B1", "block_type": "content", "text": "The authors report a small gain.", "sources": ["rev-1#/claims/0"]}


def _script(block):
    return {
        "schema_version": "0.1.0", "episode_id": "weekly-2026-12-06", "episode_type": "weekly",
        "title": "t", "episode_date": "2026-12-06", "target_minutes": 25,
        "provenance": {"stage": "script_writer", "model": "m", "prompt_version": "p", "run_id": "r", "created_at": "2026-12-06T03:20:00Z"},
        "critic_reviews": ["rev-1"],
        "segments": [{"segment_id": "S1", "kind": "intro", "chapter_title": "Intro", "papers": [], "blocks": [block]}],
        "pronunciations": [], "show_notes": {"summary": "s", "papers": []},
    }


def test_script_validates():
    assert errors("script.schema.json", _script(SCRIPT_BLOCK_OK)) == []


def test_content_block_must_cite_sources():
    b = dict(SCRIPT_BLOCK_OK, sources=[])
    assert errors("script.schema.json", _script(b))


def test_latex_rejected_in_spoken_text():
    b = dict(SCRIPT_BLOCK_OK, text="significance of $5\\sigma$")
    assert errors("script.schema.json", _script(b))


def test_percent_allowed_in_spoken_text():
    b = dict(SCRIPT_BLOCK_OK, text="Accuracy rose by 5% on the held-out set.")
    assert errors("script.schema.json", _script(b)) == []


def test_focus_response_validates():
    doc = copy.deepcopy(NOTE)
    doc["focus_response"] = {"question": "Does it scale?", "answerable": "partly", "answer": "Only tested to 1B parameters.",
                             "claim_refs": [{"paper_id": "arxiv:0000.00000", "claim_id": "C1"}]}
    assert errors("paper_note.schema.json", doc) == []


def test_quarantine_record_validates():
    rec = {"schema_version": "0.1.0", "record_id": "q1", "stage": "reader", "run_id": "r", "attempt": 1,
           "model": "m", "prompt_version": "reader-0.1.0", "target_schema": "paper_note.schema.json@0.1.0",
           "outcome": "repaired_on_retry", "raw_output": "{...}",
           "errors": [{"kind": "rule", "rule_id": "V1", "message": "quote not found in source"}],
           "created_at": "2026-12-06T02:00:00Z"}
    assert errors("quarantine_record.schema.json", rec) == []


def test_prompt_check_ids_match_schema():
    """Field-module check IDs and critic check names in prompts must be valid against the schemas."""
    import re
    root = SCHEMA_DIR.parent
    pattern = re.compile(SCHEMAS["paper_note.schema.json"]["$defs"]["claim"]["properties"]["field_checks"]["items"]["properties"]["check_id"]["pattern"])
    for module, prefix in [("ml", "ml"), ("physics_theory", "theory"), ("physics_experiment", "experiment"), ("brain", "brain")]:
        text = (root / f"prompts/reader/modules/{module}.md").read_text()
        ids = re.findall(r"^\| `([a-z_]+\.[a-z_]+)` \|", text, re.M)
        assert ids and all(pattern.match(i) and i.startswith(prefix + ".") for i in ids), module
        assert f"`{module}`" in text or module == "ml", f"{module} module must name its field_module value"
    allowed = set(SCHEMAS["critic_findings.schema.json"]["properties"]["checks_performed"]["items"]["properties"]["check"]["enum"])
    brief = (root / "prompts/critic/brief.md").read_text()
    used = set(re.findall(r"^\| `([a-z_]+)` \|", brief, re.M))
    assert used and used <= allowed
    assert allowed <= used, f"checks missing from brief: {allowed - used}"


def test_relevance_outputs_validate():
    prov = {"stage": "relevance_filter", "model": "m", "prompt_version": "p", "run_id": "r", "created_at": "2026-12-06T01:00:00Z"}
    coarse = {"schema_version": "0.1.0", "tranche": "brain", "batch_id": "b1", "provenance": prov,
              "results": [{"paper_id": "arxiv:2512.00001", "alignment": 4, "label": "strong", "reason": "high: predictive coding, human MEG"}]}
    assert errors("relevance_coarse.schema.json", coarse) == []
    mismatched = copy.deepcopy(coarse)
    mismatched["results"][0]["label"] = "no"  # label must follow the alignment band (D31)
    assert errors("relevance_coarse.schema.json", mismatched)
    coarse["results"][0]["label"] = "maybe"
    assert errors("relevance_coarse.schema.json", coarse)
    rerank = {"schema_version": "0.1.0", "episode_id": "weekly-2026-12-06", "tranche": "physics",
              "selection_mode": "pure_relevance", "mode_reason": "single-paper explainers", "provenance": prov,
              "selected": [{"paper_id": "arxiv:2512.00002", "role": "relevance", "rationale": "r", "significance": "q"}],
              "empty_slots_reason": "only one paper plausibly clears the bar",
              "ranked": [{"paper_id": "arxiv:2512.00002", "rank": 1, "note": "n"}],
              "excluded": [{"paper_id": "arxiv:2512.00003", "reason": "belongs_to_other_tranche", "other_tranche": "brain", "note": "criticality in cortex"}]}
    assert errors("rerank.schema.json", rerank) == []
    del rerank["excluded"][0]["other_tranche"]
    assert errors("rerank.schema.json", rerank), "belongs_to_other_tranche must name the tranche"
