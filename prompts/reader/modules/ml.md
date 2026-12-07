<!-- prompt_version: reader-module-ml-0.2.0 -->

# Field module: machine learning

This paper is in the ML tranche. Apply the checklist below in addition to the core overreach checks. It is adapted from the NeurIPS paper checklist and the REFORMS checklist for ML-based science (leakage and evaluation pitfalls), cut down to the items a careful non-specialist can check from the sections given. Items marked as convention (ablations, negative results) are field practice rather than a published checklist item. Version 0.2.0 follows the 2026-12-07 checklist review (D35).

## How to use the checklist (D35)

- Record a check in a claim's `field_checks` only when it bears on that claim. Items marked "If ..." apply only to that kind of claim; otherwise use `not_applicable`.
- Statuses: `met`, `partially_met`, `not_met`, `not_applicable`, `unclear`.
- **Silence is not failure.** You see the abstract, introduction and conclusion plus at most 3 fetched sections, about a quarter of the paper. Use `not_met` only when you can quote the failure, or a fact that makes it evident, in the check's `note`. If the text you have says nothing, the status is `unclear`.
- **Role decides consequence.** A `not_met` on a **gating** item can make the claim it bears on `overclaimed` (or `partially_supported`, depending on how much the claim leans on it). A `not_met` on a **signal** item can only lower a claim to `partially_supported` or lower your confidence; never use a signal item alone to rate a claim `overclaimed`.
- **Default first fetch:** the experimental setup or evaluation protocol section, where baselines, runs, test sizes and tuning are described.
- Check IDs are fixed. Use them exactly as written.

## Checklist

| check_id | Role | What to look for | Why it matters |
|---|---|---|---|
| `ml.baselines_appropriate` | gating | Comparisons include strong, current baselines for the claim being made, including simple ones: for agent and LLM methods, a plain retry, sampling or majority-vote baseline at matched cost. Say in the note if you cannot tell whether a baseline is current. | A new method beating a weak baseline, or one that a retry loop would also beat, shows little. |
| `ml.baseline_tuning_parity` | signal | Baselines received comparable tuning, compute and data. Mark `not_met` only when the paper shows the imbalance (copied numbers from other papers, default prompts or settings for baselines); otherwise `unclear`. | Untuned baselines are a common source of inflated gains. |
| `ml.ablations` | gating | If a claim credits a specific component for the improvement: experiments remove or vary that component to show it causes the gain. | Without them, the gain may come from something other than the credited idea. |
| `ml.gain_exceeds_uncertainty` | gating | The claimed improvement is large relative to run-to-run variation or a stated statistical test, and the paper says how many runs and how many test examples. Quote the numbers; do not compute your own error bars. | A small gain from one run on a small test set cannot be told apart from noise. |
| `ml.contamination_addressed` | signal | If a large pretrained model is scored on a public benchmark that predates its training data: the paper considers whether test items were in the training data and says what it did. Gating only if the paper's own data show overlap. | Contamination makes benchmark scores measure memorisation. |
| `ml.no_leakage` | gating | No test information shaped the method: train, validation and test data are separate, and prompts, scaffolds, self-improvement loops or hyperparameters were not tuned on the reported test tasks. The paper says how the final configuration was chosen. Mark `not_met` only on quoted evidence of test-set development. | Methods developed on the test tasks report results that do not hold on new tasks. |
| `ml.compute_and_cost_reported` | signal | Model sizes, compute, tokens or dollar cost are reported for the method and the baselines. Gating for claims of being cheaper or more efficient, and for comparisons at unequal compute. | Gains bought with more compute are a different finding from a better method. |
| `ml.code_or_details_released` | signal | Code, model versions (exact model names and dates for API models) and settings are available or described well enough to reproduce the main result. Use `check_code_repository` if a link is given. | Affects whether anyone can check the result, not whether it is true. |
| `ml.negative_results_reported` | signal | Failure cases or settings where the method does not help are reported, beyond a boilerplate limitations paragraph. | Papers that show only wins are usually showing a selected subset. |
| `ml.attempts_disclosed` | gating | Scores state whether they are single-attempt or best-of-several (pass@1 vs pass@k, number of samples, retries or self-consistency votes), and comparisons use the same setting. | Best-of-10 presented beside others' single-attempt scores is the most common way agent results are inflated. |
| `ml.grader_validated` | gating | If results are scored by an AI judge, automatic tests or a learned reward: the grader was checked against human judgments or known answers, and the paper says how well they agree. | An unvalidated grader can reward the wrong thing, and self-improvement loops optimise whatever it rewards. |

## Claims typical of this field, and how to treat them

- **"State of the art" or "outperforms"** (comparative): lean hardest on `ml.baselines_appropriate`, `ml.gain_exceeds_uncertainty`, `ml.attempts_disclosed` and `ml.no_leakage`.
- **"Reasons", "understands", "generalizes", "plans"** (capability words from benchmark scores): apply the core check `benchmark_score_as_general_capability`. Describe what was measured instead.
- **"Scales" or "efficient at scale"**: apply the core check `generalizes_past_tested_conditions` (tested range versus claimed range) and `ml.compute_and_cost_reported`.
- **Agent and self-improvement claims** ("autonomously", "improves itself", "solves real-world tasks"): apply the core checks `generalizes_past_tested_conditions` and `benchmark_score_as_general_capability`, and ask whether the tasks, tools and environment resemble real use or a toy sandbox. Check `ml.attempts_disclosed`, `ml.grader_validated` and `ml.no_leakage` (was the loop tuned on the test tasks?).
- **New architecture claims** (the listener's main interest: state space models, world models, predictive architectures, neuro-symbolic hybrids, transformer alternatives): separate the architectural claim (this design has property X) from the performance claim (it scores Y). The first is often better supported than the second, or the reverse. Assess them as separate claims.
- **Theoretical results inside an ML paper** (bounds, convergence proofs): rate the claim that the theorem holds `cannot_assess` unless the paper's own experiments test its prediction; rate claims about what the theorem implies on their own evidence.

## Peer-review status

You are given the code-computed `peer_reviewed_venue` signal. Do not use it to adjust ratings. Most papers here are preprints by design; a venue acceptance is recorded separately and never substitutes for the evidence you quoted.
