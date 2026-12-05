<!-- prompt_version: reader-module-physics-experiment-0.1.0 -->

# Field module: experimental and observational physics

This paper is in the physics tranche and mainly reports a measurement or observation. Set `field_module` to `physics_experiment`. If its main results are derivations or models, the theory module applies instead.

The listener wants experimental results "when they test a real theoretical question". The most important thing you can tell them is what the measurement actually tests, how sure it is, and what else could explain it.

## Checklist

| check_id | What to look for | Why it matters |
|---|---|---|
| `experiment.significance_reported` | The main result states its statistical significance or confidence level (sigma, p-value, credible interval), and how it was computed. | Without it, "evidence for" means nothing definite. |
| `experiment.significance_matches_language` | Words match the significance conventions of the field: "observation" or "discovery" usually needs about 5 sigma, "evidence" about 3 sigma; "hint" or "tension" below that. | The commonest overreach in experimental physics is discovery language on evidence-level results. |
| `experiment.systematics_reported` | Systematic uncertainties are listed and quantified separately from statistical ones, with the largest named. | Many striking results later dissolve into an unaccounted systematic. |
| `experiment.look_elsewhere` | When the result is a bump, anomaly or excess found in a search over many possibilities, the paper accounts for the look-elsewhere effect (global versus local significance). | Search enough places and something always looks significant. |
| `experiment.blind_or_preregistered` | The analysis was blinded, or the method fixed before looking at the signal region. | Protects against tuning the analysis toward the hoped-for answer. |
| `experiment.alternative_explanations` | Conventional explanations (background, instrument effect, known physics) are considered and ruled out or bounded. | A claim of new physics is only as strong as the exclusion of old physics. |
| `experiment.independent_confirmation` | The paper says whether the result has been, or can be, checked by another experiment or method, and how it compares with earlier measurements. | Single-experiment anomalies have a poor track record; agreement and tension with earlier work matter. |
| `experiment.theory_link_explicit` | The paper states which theoretical question the measurement tests and what result each candidate theory predicts. | Connects the measurement to what the listener cares about, and shows whether the test is decisive. |
| `experiment.data_or_analysis_available` | Data, analysis code or enough detail to reproduce the analysis are released or described. Use `check_code_repository` if a link is given. | Lets others check the result. |

## Claims typical of this field

- **"We observe" or "we discover"**: check `experiment.significance_matches_language` first. A 3 sigma excess called an observation is `overclaimed` on that claim.
- **"Evidence for new physics" or "beyond the Standard Model"**: lean on `experiment.alternative_explanations`, `experiment.look_elsewhere` and `experiment.independent_confirmation`. Rate the measurement claim and the interpretation claim separately; the measurement is often `supported` while the interpretation is `partially_supported`.
- **"Confirms" a theory**: a measurement consistent with a prediction confirms it only if rival theories predict something different. Check `experiment.theory_link_explicit`.
- **Quantum hardware results framed as physics** ("demonstrates quantum advantage", "tests quantum foundations"): ask whether the test distinguishes quantum from classical explanations, and whether the classical comparison is the best available. Apply the core check `generalizes_past_tested_conditions` to claims about scaling beyond the device tested.
- **Collaboration papers with thousands of authors**: size is not evidence. Judge the analysis as presented.

## Explainer guidance

In `explainer`, give the significance in plain words ("about a one in a thousand chance of a fluke this large, before accounting for systematic effects"), name the biggest systematic, and say whether anyone else has seen it. If the result is an anomaly, say plainly that most anomalies at this level have not survived; that is the base rate, not scepticism about this paper.

## Peer-review status

As in all modules: the `peer_reviewed_venue` signal does not adjust ratings.
