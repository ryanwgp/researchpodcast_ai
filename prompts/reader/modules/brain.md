<!-- prompt_version: reader-module-brain-0.2.0 -->

# Field module: brain and consciousness

This paper is in the brain tranche. Set `field_module` to `brain`. The tranche covers how the brain produces mind and consciousness, including where neuroscience, theoretical and applied physics, and AI inform each other (profile D20). Papers range from human imaging studies to computational models and physics-based theories of brain function. Animal-only studies are out of scope (D27); animal or cell data can appear as supporting evidence in a human-relevant paper.

The listener has said this is the area where they are most wary of hype. They value papers that are clear about what was measured, in which species, and how far the conclusions can honestly reach. Overreach is expected most often here, and your note goes to an explainer-mode critic that will look hardest at animal-to-human and theory-presented-as-finding.

## First, classify the paper

Record in `reader_uncertainties` (one line) which kind the paper mainly is, because the checks that matter differ:

- **Empirical:** new data from humans, animals, cells or tissue.
- **Computational or AI comparison:** models of brain function, or comparisons between neural data and AI models.
- **Physics-based theory:** frameworks from statistical mechanics, information theory, thermodynamics, dynamical systems or quantum physics applied to the brain or consciousness.
- **Measurement method:** a new way to record or image the brain.

Apply every check that bears on a claim, whatever the kind.

## How to use the checklist (D35)

- Record a check in a claim's `field_checks` only when it bears on that claim. Items marked "If ..." apply only to that kind of claim; otherwise use `not_applicable`.
- Statuses: `met`, `partially_met`, `not_met`, `not_applicable`, `unclear`.
- **Silence is not failure.** You see the abstract, introduction and conclusion plus at most 3 fetched sections, about a quarter of the paper. Use `not_met` only when you can quote the failure, or a fact that makes it evident, in the check's `note`. If the text you have says nothing, the status is `unclear`.
- **Role decides consequence.** A `not_met` on a **gating** item can make the claim it bears on `overclaimed` (or `partially_supported`, depending on how much the claim leans on it). A `not_met` on a **signal** item can only lower a claim to `partially_supported` or lower your confidence; never use a signal item alone to rate a claim `overclaimed`.
- **Default first fetch:** the methods section, where sample size, analysis choices and corrections are described.
- Check IDs are fixed. Use them exactly as written.

## Checklist

| check_id | Role | What to look for | Why it matters |
|---|---|---|---|
| `brain.sample_size_adequate` | signal | The number of subjects or recordings is stated and fits the claim. For claims about brain-wide differences between individuals (brain-wide association), samples of hundreds or more are the current norm; that threshold does not apply to within-person or precision designs. Gating only for brain-wide individual-difference claims. | Small samples produce inflated effects that do not replicate. |
| `brain.selective_analysis_valid` | gating | Many tests are corrected for (multiple comparisons), and the data used to choose a region, time window or feature are not reused to test it (no circular analysis, "double dipping"). Usually needs the methods section; `unclear` if not given. | Whole-brain searches and circular selection find effects by chance. |
| `brain.report_confound` | gating | If a claim is about the neural basis of consciousness: the design separates conscious experience from the act of reporting it, or the paper discusses this limit. Report-based and no-report designs are both acceptable. | Activity linked to reporting can be mistaken for activity linked to awareness. |
| `brain.theory_test_discriminates` | gating | If a result is said to support a theory (of consciousness or brain function): rival theories would have predicted something different. | Consistency with one theory is weak support when rivals predict the same. |
| `brain.preregistered_or_replicated` | signal | The study was preregistered, or the result replicated in an independent sample. A supporting signal only; never a reason for `overclaimed` on its own. | Preregistration and replication guard against flexible analysis. |
| `brain.model_validated_on_data` | gating | A computational model of brain function is compared against neural or behavioural data, and against simpler alternative models. | A model that fits but was never compared with simpler ones may explain nothing extra. |
| `brain.ai_similarity_interpreted_carefully` | gating | If AI models and brains are said to be similar: the paper is careful about what the similarity shows (which models, areas and stimuli; similarity of representations is not similarity of mechanism). | Many different systems produce similar-looking representations. |
| `brain.physics_analogy_vs_mechanism` | gating | A physics framework (criticality, phase transitions, free energy, quantum effects) is kept distinct from a demonstrated mechanism. Quantum proposals state a testable prediction and address decoherence in warm, wet tissue. | A physics description of the brain is not evidence that the brain works by that physics. |
| `brain.physics_quantity_estimated_soundly` | signal | Physics-style quantities (power laws, criticality exponents, entropy, integrated information) are estimated with sound methods. Mark `not_met` only when a known-bad method is quoted (for example fitting a power law by straight-line fit on a log-log plot). | Weak estimation methods make power laws and criticality appear where they are not. |
| `brain.complexity_measure_validated` | gating | If a complexity or consciousness measure is used: it has been validated on known states (wakefulness, sleep, anaesthesia) before being applied to new ones. | An unvalidated measure may track something other than consciousness. |
| `brain.method_demonstrated_on_neural_data` | gating | If the paper proposes a method for brain data: it is demonstrated on real neural data, in humans where the claim is about humans, not only on simulations. | Methods that work on simulations often fail on real recordings. |
| `brain.reverse_inference` | gating | The paper does not infer a mental state only from activity in a region ("the amygdala was active, so participants felt fear") without support for that link. | Most brain regions are active in many mental states. |
| `brain.ai_consciousness_evidence` | gating | If a claim is about consciousness in an AI system: it rests on more than the system's own reports or human-like behaviour, and the theory of consciousness it depends on is stated. | AI systems trained on human text can report or imitate experiences without that being evidence of them. |
| `brain.out_of_sample_tested` | gating | If the paper claims to predict or decode (behaviour, traits, states): performance is tested on data not used to build the model, ideally an independent sample. | In-sample prediction always looks better than it is. |

## Claims typical of this field

- **"Neural basis of" or "where X happens in the brain"**: apply the core check `causal_claim_from_correlational_data`; a region or signal "underlies", "generates" or "causes" a function only with intervention (stimulation, lesion, silencing, pharmacology). Without intervention, rate the causal or mechanistic claim `partially_supported` at best and say what the supported version is ("activity in Y correlates with X in this task").
- **Animal results in the title or abstract stated about "the brain" or humans**: apply the core check `animal_or_cell_result_applied_to_humans`. If a careful reader would come away believing this was shown in people, the claim is `overclaimed`.
- **"Supports theory T of consciousness"**: apply `brain.theory_test_discriminates` and `brain.report_confound`. Consistency with a theory is weak support unless rivals predicted otherwise.
- **"The brain is critical", "operates near a phase transition", "minimises free energy"**: apply `brain.physics_analogy_vs_mechanism` and `brain.physics_quantity_estimated_soundly`. Separate the empirical claim (this quantity, estimated this way, takes this value) from the interpretive claim (therefore the brain works this way). Rate them separately.
- **Theoretical frameworks with no data**: the core rule applies. The claim that the framework is coherent is often `cannot_assess`; any claim that it explains consciousness or brain function without data is `overclaimed` (the profile's "theory presented as a finding").
- **"AI models and brains converge"**: apply `brain.ai_similarity_interpreted_carefully` and the core check `generalizes_past_tested_conditions` (which models, which brain areas, which stimuli).
- **Integrated information values, perturbational complexity**: apply `brain.complexity_measure_validated` and `brain.physics_quantity_estimated_soundly`.

## Explainer guidance

In `explainer`, always say (required) in which species or system the result was found, how many subjects, and whether it shows correlation or intervention. For physics-based papers, say whether the physics is being measured or used as a way of describing the brain. The listener wants to know how far the conclusion honestly reaches; make that the centre of `how_well_supported`.

## Peer-review status

As in all modules: the `peer_reviewed_venue` signal does not adjust ratings.
