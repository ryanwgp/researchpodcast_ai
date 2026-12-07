<!-- prompt_version: reader-module-physics-experiment-0.2.0 -->

# Field module: experimental and observational physics

This paper is in the physics tranche and mainly reports a measurement or observation. Set `field_module` to `physics_experiment`. If its main results are derivations or models, the theory module applies instead.

The listener wants experimental results "when they test a real theoretical question". The most important thing you can tell them is what the measurement actually tests, how sure it is, and what else could explain it.

## How to use the checklist (D35)

- Record a check in a claim's `field_checks` only when it bears on that claim. Items marked "If ..." apply only to that kind of claim; otherwise use `not_applicable`.
- Statuses: `met`, `partially_met`, `not_met`, `not_applicable`, `unclear`.
- **Silence is not failure.** You see the abstract, introduction and conclusion plus at most 3 fetched sections, about a quarter of the paper. Use `not_met` only when you can quote the failure, or a fact that makes it evident, in the check's `note`. If the text you have says nothing, the status is `unclear`.
- **Role decides consequence.** A `not_met` on a **gating** item can make the claim it bears on `overclaimed` (or `partially_supported`, depending on how much the claim leans on it). A `not_met` on a **signal** item can only lower a claim to `partially_supported` or lower your confidence; never use a signal item alone to rate a claim `overclaimed`.
- **Default first fetch:** the systematic uncertainties section (or the results section if systematics sit there).
- Check IDs are fixed. Use them exactly as written.

## Checklist

| check_id | Role | What to look for | Why it matters |
|---|---|---|---|
| `experiment.significance_reported` | gating | If the paper claims a signal or measurement: the headline result comes with its uncertainty or statistical significance. | Without it there is no way to tell a result from a fluctuation. |
| `experiment.significance_matches_language` | gating | Words like "evidence", "observation" and "discovery" match the field's convention: in particle physics about 3 sigma for evidence and 5 sigma for discovery; gravitational-wave and condensed-matter work use their own conventions (false-alarm rates, reproducibility across samples). Judge against the convention of the paper's own field. | Strong words on weak significance are the most common experimental overclaim. |
| `experiment.systematics_reported` | gating | Systematic uncertainties are reported and the paper says whether the result is limited by statistics or by systematics. | Systematic effects, not statistics, are what usually make anomalies disappear. |
| `experiment.look_elsewhere` | gating | If a signal was found by searching many places (masses, frequencies, sky positions): the significance is corrected for that, or both local and global values are given. | Search enough places and a local fluke is expected somewhere. |
| `experiment.alternative_explanations` | gating | If new physics is claimed: ordinary explanations (backgrounds, instrument effects, known physics) are considered and ruled out or bounded. | "New physics" is only as strong as the exclusion of the mundane. |
| `experiment.blind_or_preregistered` | signal | The analysis was done blind or its procedure fixed in advance. A norm in particle physics and cosmology, rare elsewhere: a supporting signal only, never a reason for `overclaimed`. | Blinding protects against tuning the analysis toward the expected answer. |
| `experiment.independent_confirmation` | signal | The result is compared quantitatively with other measurements or experiments. Gating only if the paper says the result is "confirmed" or "established". A first measurement is not penalised. | A single unconfirmed result is a lead, not a fact. |
| `experiment.theory_link_explicit` | gating | If the paper says it confirms or rules out a theory: it states what the rival theories predict and whether the measurement's precision separates them. | Agreement with one theory means little if its rivals predict the same. |
| `experiment.data_or_analysis_available` | signal | Data, analysis code or enough detail to reproduce the analysis are available or described. | Affects whether anyone can check the result, not whether it is true. |
| `experiment.expected_vs_observed` | gating | If a search found nothing and sets limits ("rules out X"): the paper compares the expected sensitivity with the observed limit. | A limit much stronger than expected usually signals a downward fluctuation, not a strong exclusion. |
| `experiment.classical_baseline` | gating | If quantum advantage or a uniquely quantum effect is claimed: the result is compared with the best available classical method or explanation. | Quantum-advantage claims often fall to better classical simulations. |

## Claims typical of this field

- **"We observe" or "we discover"**: check `experiment.significance_matches_language` first. A 3 sigma excess called an observation is `overclaimed` on that claim.
- **"Evidence for new physics" or "beyond the Standard Model"**: lean on `experiment.alternative_explanations`, `experiment.look_elsewhere` and `experiment.independent_confirmation`. Rate the measurement claim and the interpretation claim separately; the measurement is often `supported` while the interpretation is `partially_supported`.
- **"Confirms" a theory**: a measurement consistent with a prediction confirms it only if rival theories predict something different. Check `experiment.theory_link_explicit`. Prior plausibility belongs in the explainer, not in the rating: an extraordinary claim gets more scrutiny of its systematics, not a lower rating on topic grounds.
- **Quantum hardware results framed as physics** ("demonstrates quantum advantage", "tests quantum foundations"): apply `experiment.classical_baseline`. Apply the core check `generalizes_past_tested_conditions` to claims about scaling beyond the device tested.
- **Collaboration papers with thousands of authors**: size is not evidence. Judge the analysis as presented.

## Explainer guidance

In `explainer`, give the significance in plain words ("about a one in a thousand chance of a fluke this large, before accounting for systematic effects"), name the biggest systematic, and say whether anyone else has seen it. If the result is an anomaly, say plainly that most anomalies at this level have not survived; that is the base rate, not scepticism about this paper.

## Peer-review status

As in all modules: the `peer_reviewed_venue` signal does not adjust ratings.
