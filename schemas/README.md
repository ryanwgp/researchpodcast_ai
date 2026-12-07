# Stage contracts

JSON Schema (draft 2020-12) files are the source of truth for every handoff between stages (DECISIONS D7). Every stage output is validated against its schema before it is stored or passed on. Most multi-agent failures are handoff failures, so these contracts are where the guardrails start.

**Status:** draft v0.1.0, 2026-12-04 (revised same day: quarantine, named rules, focus response, symbol handling). Not yet exercised by real model output.

## Flow

```
[1] fetch + [3a] code signals + [2] filter labels  ->  paper_metadata      (code)
[3] paper reader                                    ->  paper_note          (one per paper, cached in S3)
[5] synthesizer (ML weekly, topic deep dives)       ->  synthesis           (reads notes only)
[6] critic, synthesis mode or explainer mode        ->  critic_findings     (gates what may be spoken)
[7] script writer                                   ->  script              (approved content only)
```

| File | Written by | Read by |
|---|---|---|
| `common.schema.json` | n/a | All schemas (shared types: IDs, ratings, overreach checks, quotes, provenance) |
| `paper_metadata.schema.json` | Code (fetch, code signals, filter labels copied in) | Reader, synthesizer, script (show notes), app |
| `paper_note.schema.json` | Reader | Synthesizer, critic (explainer mode), script writer, app digest |
| `synthesis.schema.json` | Synthesizer | Critic (synthesis mode), script writer |
| `critic_findings.schema.json` | Critic | Synthesizer (revision), script writer (`approved_content` gate) |
| `script.schema.json` | Script writer | TTS, feed builder (chapters, show notes), app digest |
| `quarantine_record.schema.json` | Code, on any failed model output | Ryan, when tuning prompts (never a pipeline stage) |

## Guardrails encoded in the schemas

- **Claims before ratings:** a claim's quote and evidence quotes are required fields; any rating except `cannot_assess` needs at least one evidence quote; `overclaimed` must name an overreach check or a `not_met` field check.
- **Categories, never scores:** ratings, support levels, confidence and filter labels are all enums.
- **No implications layer:** the note has no field for implications; summaries are scoped to the paper.
- **Synthesis scope (D6):** themes need at least two papers and two claim refs; `no_shared_theme` forbids themes; every unfitting paper goes in `outliers`; `scope_attestation` is a fixed commitment the critic checks; selection mode and on-air disclosure are required (D14).
- **Critic (D5, D8):** must record every check it performed; cannot `approve` with blocking or major findings; cannot ask for a revision on loop 2 (cap); `approved_content` is the item-level gate for the script.
- **Script:** every content and evidence-framing block must cite approved items; evidence-framing blocks state which rating they voice; spoken text rejects LaTeX, markup and code characters (ordinary symbols like % are expanded by code, V9); exactly three "what to remember" bullets per content segment.
- **Deep-dive focus:** paper notes and syntheses carry an optional `focus_response` answering the listener's question, including whether the paper actually addresses it.

## Validation rules (code, `validation/` module)

Rules that JSON Schema cannot express. Each is a named function with its own tests, in one module separate from the stage code (D18). A failing rule is reported with its ID, so failures can be traced and counted.

| ID | Stage | Rule | On failure |
|---|---|---|---|
| V1 | reader, critic | Every quote's text occurs in the fetched source text (normalised whitespace and hyphenation) | Retry with errors |
| V2 | synthesizer, critic, script | Every `claim_ref` points at an existing claim in the referenced paper note | Retry with errors |
| V3 | synthesizer | A theme's `support_level` is no stronger than its claims allow: `well_supported` needs every supporting claim `supported`; any `overclaimed` claim caps it at `weakly_supported` | Retry with errors |
| V4 | synthesizer | Every paper in `selection.papers` appears in a theme, comparison, agreement, conflict or `outliers` | Retry with errors |
| V5 | critic | The critic's model differs from the synthesizer's and is the configured critic model (D8) | Fail run (configuration error) |
| V6 | script | Every `sources` pointer resolves to an `approved_content` item with status `approved` or `approved_with_wording` | Retry with errors |
| V7 | script | A block's `evidence_rating` equals the rating of the claim it cites | Retry with errors |
| V8 | all | `provenance` is absent from model output; code adds it | Strip and log |
| V9 | script | Spoken text passes normalisation: no raw arXiv IDs or URLs; symbols such as % expanded to words; acronyms on the lexicon expanded | Auto-fix in code, then log |
| V10 | critic | Coverage: every theme, agreement, conflict, comparison and outlier (synthesis mode) or every claim and explainer field (explainer mode) appears in `approved_content` as approved, approved with wording, or excluded | Retry with errors; on final loop, missing items are treated as excluded and a warning is logged |
| V11 | reader, synthesizer | If the request carried a focus question, `focus_response` is present and its `question` matches the request | Retry with errors |
| V12 | reader | At most one note per `paper_id` + `paper_version`; a new version gets a new note | Reject write |
| V13 | relevance coarse | Exactly one result per input paper, no unknown IDs | Retry with errors; papers still missing are labelled `possible` and logged |
| V14 | rerank | `selected` has no more papers than the tranche's slots; every selected and ranked ID is in the shortlist; a paper is selected in at most one tranche per episode (D20); `empty_slots_reason` present when slots are left empty. Also: every shortlisted paper ranked or excluded once, selected papers ranked, ranks 1..n, roles fit the mode, exploration pick only in an exploration week and only from `possible` | Retry with errors |
| V15 | reader | A claim rated `overclaimed` has a flagged core overreach check or a `not_met` on a **gating** field-check item; every `not_met` field check has a `note` with a quote that passes V1 (D35). Roles are read from the field module table | Retry with errors |

## Retry and quarantine

1. Parse the model output, validate against the schema, run the stage's rules.
2. If anything fails: write a `quarantine_record` (raw output plus every error), then send the errors back to the model and retry. Maximum 3 attempts.
3. Success: store the document. Quarantine records from earlier attempts are marked `repaired_on_retry`.
4. Still failing after 3 attempts: mark the records `failed_after_retries` and fail the stage visibly. Bad output is never passed on.

Quarantine lives in S3 under `quarantine/` with an index entry in DynamoDB. Repaired outputs are kept as well as failures: both show where a prompt is weak.

## Selection history

`paper_metadata.selection` holds only the most recent selection. The full history (every episode that considered a paper, with labels and rerank results) is kept in DynamoDB (D19).

## Using these with structured outputs

The pipeline validates with `jsonschema` against these files. If a stage also uses the API's structured-output feature to constrain generation, the schema is bundled into one document (refs inlined) and checked against the supported subset of keywords; anything unsupported is still enforced by the post-generation validation. Model-generated documents never include `provenance`; code adds it.

## Versioning

`schema_version` follows semantic versioning. Breaking changes bump the major version, and stored notes are migrated or re-read, never silently reinterpreted.

## Tests

`tests/test_schemas.py` checks every schema is valid, refs resolve, the example note validates, and that the guardrail rules above reject bad documents. `examples/paper_note.example.json` is a fictional example, not a real paper.
