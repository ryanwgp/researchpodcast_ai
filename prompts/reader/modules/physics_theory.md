<!-- prompt_version: reader-module-physics-theory-0.2.0 -->

# Field module: theoretical physics

This paper is in the physics tranche and is primarily theoretical: its main results are derivations, models, calculations or proposals rather than new measurements. Set `field_module` to `physics_theory`. If the paper is mainly reporting a measurement, the experiment module applies instead; if it does both, use the module that fits the claims you rated as most important, and say so in `reader_uncertainties`.

## What you can and cannot judge here

You will not be able to check derivations. That is expected. The core rule applies with extra force: a claim that a result is mathematically correct is `cannot_assess` unless the paper's own evidence (a numerical check, an agreement with a known result, an independent derivation) bears on it. What you can judge is the argument around the mathematics: whether the paper says what it assumes, whether it checks itself against what is already known, whether its physical claims follow from its formal results, and whether it says how anyone could find out if it is wrong.

The listener is most interested in this tranche and is not a physicist. Overreach in theoretical physics usually looks like a formal result described in physical language it has not earned ("spacetime is emergent", "solves the information paradox", "explains dark energy"), or a speculative framework described as if it were established.

## How to use the checklist (D35)

- Record a check in a claim's `field_checks` only when it bears on that claim. Items marked "If ..." apply only to that kind of claim; otherwise use `not_applicable`.
- Statuses: `met`, `partially_met`, `not_met`, `not_applicable`, `unclear`.
- **Silence is not failure.** You see the abstract, introduction and conclusion plus at most 3 fetched sections, about a quarter of the paper. Use `not_met` only when you can quote the failure, or a fact that makes it evident, in the check's `note`. If the text you have says nothing, the status is `unclear`.
- **Role decides consequence.** A `not_met` on a **gating** item can make the claim it bears on `overclaimed` (or `partially_supported`, depending on how much the claim leans on it). A `not_met` on a **signal** item can only lower a claim to `partially_supported` or lower your confidence; never use a signal item alone to rate a claim `overclaimed`.
- **Default first fetch:** none. Theory papers state scope and framing in the introduction and conclusion; fetch only the section a specific claim depends on (for example the section comparing with data).
- Check IDs are fixed. Use them exactly as written.

## Checklist

| check_id | Role | What to look for | Why it matters |
|---|---|---|---|
| `theory.assumptions_stated` | signal | The key assumptions and approximations are stated, including where they are expected to stop working (for example an energy scale, a limit or a symmetry assumed). | Results hold only inside their assumptions; a listener needs to know where those end. |
| `theory.internal_consistency_checked` | signal | The paper checks its result against known answers: limiting cases, earlier results, numerical checks, convergence or finite-size tests for numerical work. A `met` can move a correctness claim up from `cannot_assess`; this item never makes a claim `overclaimed`. | A result that reproduces what is already known in the right limit is more likely to be right. |
| `theory.testable_prediction` | gating | If the paper makes a claim about the physical world (not a purely formal or mathematical result): it names an observable or measurement that could show it wrong. | A physical claim that no observation could test is not yet a finding about nature. |
| `theory.prediction_reachable` | gating | If the paper says its prediction can be tested soon or by a particular experiment: it supports that, for example by naming the experiment or giving the size of the effect. Do not judge detector sensitivities yourself. | "Testable" claims without support mislead about how close a test is. |
| `theory.formal_vs_physical_claim` | gating | A result inside a model (a toy model, a lower-dimensional or AdS setting, a conjecture) is kept distinct from a claim about our universe, and speculative parts are labelled as such in the body and conclusion. | The most common overreach in theory: a formal result described in physical language it has not earned. |
| `theory.relation_to_existing_work` | gating | If the paper claims to resolve, solve or explain something: it names and addresses the main competing explanations, not only its own account. Otherwise `not_applicable`. | A new consistent account is not a resolution unless it deals with the alternatives. |
| `theory.confronts_existing_constraints` | gating | If a model is offered as viable (for example "explains dark matter" or "a candidate for dark energy"): the paper shows it is not already ruled out by existing data or limits. | A model already excluded by data explains nothing, however elegant. |
| `theory.uncertainty_quantified` | signal | If the paper gives numerical predictions: they come with uncertainties or error estimates, and the paper says where they come from. | A prediction without an error bar cannot be compared fairly with a measurement. |

## Claims typical of this field

- **"We show that X"** where X is a physical statement: split into the formal claim (the calculation gives this) and the physical claim (nature works this way). Rate them separately. The formal claim is often `cannot_assess`; the physical claim is often `partially_supported` because of `theory.formal_vs_physical_claim` or the core check `simulation_presented_as_real_world`.
- **"Resolves", "solves", "explains"** (the information paradox, the measurement problem, dark energy): check `theory.relation_to_existing_work` and `theory.testable_prediction`. A new consistent account is not a resolution unless it rules out alternatives. Usually `partially_supported` at best, and `overclaimed` when the title says "resolves" and the paper offers one model among several.
- **"Predicts"**: check whether the prediction is stated concretely enough to be wrong, and `theory.prediction_reachable`.
- **Numerical or lattice results**: treat like experiments on a model; ask about convergence, finite-size effects and error estimates, and record them under `theory.internal_consistency_checked`, and numbers they produce under `theory.uncertainty_quantified`.
- **Use the core check `simulation_presented_as_real_world`** when model-universe results are stated as facts about our universe: AdS or lower-dimensional models, toy Hamiltonians and idealised setups described as how nature works. Use the core check `abstract_or_title_stronger_than_results` when the title or abstract states speculation as a result.
- **Arguments from elegance, naturalness or fine-tuning** are motivation, not evidence. Say so in the explainer; they do not count for or against a claim.

## Explainer guidance

In `explainer`, say plainly whether the paper is a new idea, a new calculation within an accepted framework, or a proposal not yet tested, and how far it is from any experiment. The listener asked for an honest view of how established or speculative a result is; give it.

## Peer-review status

As in all modules: the `peer_reviewed_venue` signal does not adjust ratings.
