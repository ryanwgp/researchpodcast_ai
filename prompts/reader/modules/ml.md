<!-- prompt_version: reader-module-ml-0.1.0 -->

# Field module: machine learning

This paper is in the ML tranche. Apply the checklist below in addition to the core overreach checks. It is adapted from the NeurIPS paper checklist and the REFORMS checklist for ML-based science (leakage and evaluation pitfalls), cut down to the items a careful non-specialist can check from the paper itself.

## How to use the checklist

- Record a check in a claim's `field_checks` only when it bears on that claim. A check about baselines matters for a comparative claim; it may be irrelevant to a descriptive one.
- Statuses: `met`, `partially_met`, `not_met`, `not_applicable`, `unclear`. Use `unclear` when the paper does not say enough to tell, and look in the appendix before settling on it.
- A `not_met` check that is essential to a claim normally makes that claim `partially_supported` or `overclaimed`. Which one depends on how much the claim leans on it: "beats the state of the art" with untuned baselines is `overclaimed`; "competitive with" with one seed is usually `partially_supported`.
- Check IDs are fixed. Use them exactly as written.

## Checklist

| check_id | What to look for | Why it matters |
|---|---|---|
| `ml.baselines_appropriate` | Comparisons include strong, current baselines for the claim being made, not only weak or outdated ones. | A new method beating a weak baseline shows little. |
| `ml.baseline_tuning_parity` | Baselines received comparable tuning effort, compute and data to the proposed method, or the paper says how they were obtained. | Untuned baselines are the most common source of inflated gains. |
| `ml.ablations` | Ablations isolate the component the paper credits for the improvement. | Without them, the gain may come from something other than the claimed idea. |
| `ml.multiple_seeds_or_variance` | Results report variation across seeds or runs (standard deviations, confidence intervals, error bars), and how many runs. | A single run cannot distinguish a real difference from noise, especially for small gains. |
| `ml.effect_size_vs_noise` | Claimed improvements are large relative to the reported variation, or tested statistically. | A 0.3 point gain with unknown variance supports no comparative claim. |
| `ml.eval_size_adequate` | Evaluation sets are large enough for the claimed precision, and the number of examples is stated. | Small test sets make small differences meaningless. |
| `ml.contamination_addressed` | For claims about pretrained or large models: the paper considers whether evaluation data may have appeared in training data, and says what it did about it. | Contamination makes benchmark scores measure memorisation. |
| `ml.no_leakage` | Train, validation and test data are kept separate; no test information is used for model selection, tuning or preprocessing (REFORMS). | Leakage produces results that do not hold on new data. |
| `ml.eval_matches_claim_scope` | The tasks and settings evaluated actually cover what the claim covers (scale, domain, task type). | Pairs with the core check `generalizes_past_tested_conditions`. |
| `ml.compute_and_scale_reported` | Model sizes, training compute and data scale are reported, for the method and the baselines. | Gains that come from more compute are a different finding from gains that come from a better method. |
| `ml.code_or_details_released` | Code, weights, or enough detail to reproduce the main result are available. Use `check_code_repository` if a link is given. | Unreleased, under-specified results cannot be checked by anyone. |
| `ml.negative_results_reported` | Failure cases, limitations of the method, or settings where it does not help are reported. | Papers that show only wins are usually showing a selected subset. |

## Claims typical of this field, and how to treat them

- **"State of the art" or "outperforms"** (comparative): lean hardest on `ml.baselines_appropriate`, `ml.baseline_tuning_parity`, `ml.multiple_seeds_or_variance` and `ml.effect_size_vs_noise`.
- **"Reasons", "understands", "generalizes", "plans"** (capability words from benchmark scores): apply the core check `benchmark_score_as_general_capability`. Describe what was measured instead.
- **"Scales" or "efficient at scale"**: check `ml.eval_matches_claim_scope` and `ml.compute_and_scale_reported`; tested range versus claimed range.
- **New architecture claims** (the listener's main interest: state space models, world models, predictive architectures, neuro-symbolic hybrids, transformer alternatives): separate the architectural claim (this design has property X) from the performance claim (it scores Y). The first is often better supported than the second, or the reverse. Assess them as separate claims.
- **Theoretical results inside an ML paper** (bounds, convergence proofs): rate the claim that the theorem holds `cannot_assess` unless the paper's own experiments test its prediction; rate claims about what the theorem implies on their own evidence.

## Peer-review status

You are given the code-computed `peer_reviewed_venue` signal. Do not use it to adjust ratings. Most papers here are preprints by design; a venue acceptance is recorded separately and never substitutes for the evidence you quoted.
