# Prompts

Prompts for every model stage. The reader and critic were drafted first because they decide whether the guardrails work (handover section 10, step 3).

**Status:** draft v0.1.0, 2026-12-04. Not yet run against any paper. Calibration (handover section 7) will change these.

| File | Stage | Model (D8) | Output contract |
|---|---|---|---|
| `relevance/coarse.md` | [2a] Coarse relevance filter, batched abstracts | Haiku 5.5 | `relevance_coarse.schema.json` |
| `relevance/rerank.md` | [2b] Rerank and slot selection, per tranche | Sonnet 5.5 | `rerank.schema.json` |
| `reader/core.md` | [3] Paper reader: system prompt, core overreach rubric | Sonnet 5.5 | `paper_note.schema.json` |
| `reader/modules/ml.md` | Field module, ML tranche | | check IDs `ml.*` |
| `reader/modules/physics_theory.md` | Field module, theoretical physics | | check IDs `theory.*` |
| `reader/modules/physics_experiment.md` | Field module, experimental physics | | check IDs `experiment.*` |
| `reader/modules/brain.md` | Field module, brain and consciousness, incl. physics of the brain (D20) | | check IDs `brain.*` |
| `synthesizer/synthesizer.md` | [5] Synthesizer, ML weekly and topic deep dives | Opus 5.5 | `synthesis.schema.json` |
| `critic/brief.md` | [6] Critic: adversarial brief, synthesis and explainer modes | Fable 5.2 | `critic_findings.schema.json` |
| `script/writer.md` | [7] Script writer, incl. rating-to-speech vocabulary | Sonnet 5.5 | `script.schema.json` |
| `jobs/profile_proposal.md` | Monthly profile change proposal (D15) | Sonnet 5.5 | Pull request text and YAML diff |

Profile-driven prompts (`relevance/*`) end with a `## Profile` heading; code appends the tranche YAML and active watched topics there.

**Physics papers** get both physics modules appended; each tells the reader to apply it only if the paper is mainly theoretical or mainly experimental, and the reader records which in `field_module`. Cheaper than a separate classification call, and the reader is better placed to judge after reading the paper.

**Possible schema change:** the brain module asks the reader to record the paper kind (empirical, computational, physics-based theory, measurement method) in `reader_uncertainties`. If calibration shows it is useful, promote it to its own field.

## How a prompt is assembled at run time

Reader:
1. System prompt: `reader/core.md`, then the field module chosen in code from the paper's category (`reader/modules/<module>.md`).
2. User message: the paper's metadata (title, authors, categories, code signals), the full text (arXiv HTML converted to text, or the PDF as a document), and, for a deep dive, the listener's focus question.
3. Tools: `read_section` (at most 3 per paper, D28), `check_code_repository`, `fetch_cited_baseline` (D7).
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
- Field-module check IDs must match the schema pattern `<prefix>.<snake_case>` (prefixes `ml`, `theory`, `experiment`, `brain`; the pattern allows no underscore in the prefix), and must not be renamed once used, since stored notes refer to them.
