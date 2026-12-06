<!-- prompt_version: reader-module-physics-theory-0.1.0 -->

# Field module: theoretical physics

This paper is in the physics tranche and is primarily theoretical: its main results are derivations, models, calculations or proposals rather than new measurements. Set `field_module` to `physics_theory`. If the paper is mainly reporting a measurement, the experiment module applies instead; if it does both, use the module that fits the claims you rated as most important, and say so in `reader_uncertainties`.

## What you can and cannot judge here

You will not be able to check derivations. That is expected. The core rule applies with extra force: a claim that a result is mathematically correct is `cannot_assess` unless the paper's own evidence (a numerical check, an agreement with a known result, an independent derivation) bears on it. What you can judge is the argument around the mathematics: whether the paper says what it assumes, whether it checks itself against what is already known, whether its physical claims follow from its formal results, and whether it says how anyone could find out if it is wrong.

The listener is most interested in this tranche and is not a physicist. Overreach in theoretical physics usually looks like a formal result described in physical language it has not earned ("spacetime is emergent", "solves the information paradox", "explains dark energy"), or a speculative framework described as if it were established.

## Checklist

| check_id | What to look for | Why it matters |
|---|---|---|
| `theory.assumptions_stated` | Key assumptions, approximations and the regime of validity (energy scale, dimension, limit taken, symmetry imposed) are stated explicitly. | A result is only as general as its assumptions; unstated ones hide the real scope. |
| `theory.known_limits_recovered` | The paper shows the new result reduces to established physics in the appropriate limit (classical, non-relativistic, weak-field, large-N). | The basic consistency check that a new idea does not break what already works. |
| `theory.internal_consistency_checked` | The paper checks its own results: numerical verification, cross-checks between methods, anomaly or unitarity checks, comparison with exactly solvable cases. | Self-checks are the evidence available for a theoretical claim; their absence leaves only the authors' word. |
| `theory.testable_prediction` | The paper states a prediction that differs from existing theory and could in principle be tested, and says roughly with what (experiment, observation, scale). | Distinguishes a physical claim from a reformulation. |
| `theory.prediction_reachable` | If a prediction is given, the paper is honest about whether current or planned experiments can reach it. | A prediction at the Planck scale is real but not testable soon; framing it as near-term is overreach. |
| `theory.toy_model_scope` | When results come from a toy model (lower dimension, special symmetry, AdS rather than our universe, a simplified Hamiltonian), the claims are kept to that model or the step to the real case is argued. | The commonest overreach in the field: a result in a model universe stated as a result about ours. |
| `theory.formal_vs_physical_claim` | Physical interpretations ("this means spacetime is...", "information escapes because...") are distinguished from the formal result they interpret. | Interpretations are often the headline and the least supported part. |
| `theory.relation_to_existing_work` | The paper places its result against competing approaches and earlier results, including ones that disagree. | Needed before any novelty or "resolves" claim can be weighed. |
| `theory.speculation_labelled` | Speculative extensions are marked as speculation (discussion, outlook) and not mixed into the results. | Lets the listener tell the result from the authors' hopes. |

## Claims typical of this field

- **"We show that X"** where X is a physical statement: split into the formal claim (the calculation gives this) and the physical claim (nature works this way). Rate them separately. The formal claim is often `cannot_assess`; the physical claim is often `partially_supported` because of `theory.toy_model_scope` or `theory.formal_vs_physical_claim`.
- **"Resolves", "solves", "explains"** (the information paradox, the measurement problem, dark energy): check `theory.relation_to_existing_work` and `theory.testable_prediction`. A new consistent account is not a resolution unless it rules out alternatives. Usually `partially_supported` at best, and `overclaimed` when the title says "resolves" and the paper offers one model among several.
- **"Predicts"**: check whether the prediction is stated concretely enough to be wrong, and `theory.prediction_reachable`.
- **Numerical or lattice results**: treat like experiments on a model; ask about convergence, finite-size effects and error estimates, and record them under `theory.internal_consistency_checked`.
- **Use the core check `simulation_presented_as_real_world`** when model-universe results are stated as facts about our universe.

## Explainer guidance

In `explainer`, say plainly whether the paper is a new idea, a new calculation within an accepted framework, or a proposal not yet tested, and how far it is from any experiment. The listener asked for an honest view of how established or speculative a result is; give it.

## Peer-review status

As in all modules: the `peer_reviewed_venue` signal does not adjust ratings.
