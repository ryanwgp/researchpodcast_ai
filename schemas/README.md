# Stage contracts

JSON Schema (draft 2020-12) files are the source of truth for every handoff between stages (DECISIONS D7). Every stage output is validated against its schema before it is stored or passed on. Most multi-agent failures are handoff failures, so these contracts are where the guardrails start.

**Status:** draft v0.1.0, 2026-12-04. Not yet exercised by real model output.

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

## Guardrails encoded in the schemas

- **Claims before ratings:** a claim's quote and evidence quotes are required fields; any rating except `cannot_assess` needs at least one evidence quote; `overclaimed` must name an overreach check or a `not_met` field check.
- **Categories, never scores:** ratings, support levels, confidence and filter labels are all enums.
- **No implications layer:** the note has no field for implications; summaries are scoped to the paper.
- **Synthesis scope (D6):** themes need at least two papers and two claim refs; `no_shared_theme` forbids themes; every unfitting paper goes in `outliers`; `scope_attestation` is a fixed commitment the critic checks; selection mode and on-air disclosure are required (D14).
- **Critic (D5, D8):** must record every check it performed; cannot `approve` with blocking or major findings; cannot ask for a revision on loop 2 (cap); `approved_content` is the item-level gate for the script.
- **Script:** every content and evidence-framing block must cite approved items; evidence-framing blocks state which rating they voice; spoken text rejects LaTeX, markup and bare symbols; exactly three "what to remember" bullets per content segment.

## Cross-document rules enforced in code (not expressible in JSON Schema)

1. Every quote's text occurs in the fetched source text (normalised whitespace). Unverifiable quotes fail the note.
2. Every `claim_ref` points at an existing claim in the referenced paper note.
3. A theme's `support_level` is no stronger than its supporting claims' ratings allow (`well_supported` requires all `supported`).
4. Every paper in `synthesis.selection.papers` appears in at least one theme, comparison, agreement, conflict or `outliers`.
5. The critic's model differs from the synthesizer's model and is the configured stronger one (D8).
6. Every script `sources` pointer resolves to an `approved_content` item with status `approved` or `approved_with_wording`; `approved_with_wording` text is used verbatim or more cautiously.
7. A script block's `evidence_rating` equals the rating of the claim it cites.
8. `provenance` is filled by code, never by the model.
9. Spoken text passes a normalisation check (no unexpanded acronyms on the lexicon list, no raw arXiv IDs or URLs).

## Using these with structured outputs

The pipeline validates with `jsonschema` against these files. If a stage also uses the API's structured-output feature to constrain generation, the schema is bundled into one document (refs inlined) and checked against the supported subset of keywords; anything unsupported is still enforced by the post-generation validation. Model-generated documents never include `provenance`; code adds it.

## Versioning

`schema_version` follows semantic versioning. Breaking changes bump the major version, and stored notes are migrated or re-read, never silently reinterpreted.

## Tests

`tests/test_schemas.py` checks every schema is valid, refs resolve, the example note validates, and that the guardrail rules above reject bad documents. `examples/paper_note.example.json` is a fictional example, not a real paper.
