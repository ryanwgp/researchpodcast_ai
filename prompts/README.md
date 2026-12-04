# Prompts

Prompts for the two agentic stages, drafted first because they decide whether the guardrails work (handover section 10, step 3).

**Status:** draft v0.1.0, 2026-12-04. Not yet run against any paper. Calibration (handover section 7) will change these.

| File | Stage | Model (D8) | Output contract |
|---|---|---|---|
| `reader/core.md` | [3] Paper reader: system prompt, core overreach rubric | Sonnet 5.5 | `paper_note.schema.json` |
| `reader/modules/ml.md` | Field module appended for ML-tranche papers | | `field_checks[].check_id` values `ml.*` |
| `critic/brief.md` | [6] Critic: adversarial brief, synthesis and explainer modes | Fable 5.2 | `critic_findings.schema.json` |

Still to draft: field modules for physics (theory, experiment) and brain, the relevance filter and rerank prompts, synthesizer, script writer, and the profile-proposal job.

## How a prompt is assembled at run time

Reader:
1. System prompt: `reader/core.md`, then the field module chosen in code from the paper's category (`reader/modules/<module>.md`).
2. User message: the paper's metadata (title, authors, categories, code signals), the full text (arXiv HTML converted to text, or the PDF as a document), and, for a deep dive, the listener's focus question.
3. Tools: `read_section`, `read_appendix`, `check_code_repository`, `fetch_cited_baseline` (D7).
4. Output: structured output constrained to `paper_note.schema.json` with `provenance` removed (code adds it, rule V8), then schema validation and rules V1, V11, V12. Failures are quarantined and sent back with the errors (up to 3 attempts, D18).

Critic:
1. System prompt: `critic/brief.md`.
2. User message: the mode, the target document (synthesis or paper note), all paper notes involved, and on loop 2 the previous findings plus the synthesizer's `revision_responses`.
3. Tools: `read_source_section`, `search_source_text`, `check_code_repository`.
4. Output: structured output constrained to `critic_findings.schema.json`, then rules V2, V5, V10.

The stable parts (system prompt, field module, tool definitions) come first so they can be prompt-cached; the paper comes last.

## Conventions

- Each file starts with its `prompt_version`, recorded in every output's provenance. Change the version on any edit, so calibration results can be tied to prompt versions.
- Prompts explain why a rule exists, not just the rule. Current models follow reasons better than capitalised commands.
- Field-module check IDs must match the pattern `<module>.<snake_case>` in the schema, and must not be renamed once used, since stored notes refer to them.
