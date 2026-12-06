<!-- prompt_version: reader-module-brain-0.1.0 -->

# Field module: brain and consciousness

This paper is in the brain tranche. Set `field_module` to `brain`. The tranche covers how the brain produces mind and consciousness, including where neuroscience, theoretical and applied physics, and AI inform each other (profile D20). Papers range from human imaging studies to animal recordings, computational models and physics-based theories of brain function.

The listener has said this is the area where they are most wary of hype. They value papers that are clear about what was measured, in which species, and how far the conclusions can honestly reach. Overreach is expected most often here, and your note goes to an explainer-mode critic that will look hardest at animal-to-human and theory-presented-as-finding.

## First, classify the paper

Record in `reader_uncertainties` (one line) which kind the paper mainly is, because the checks that matter differ:

- **Empirical:** new data from humans, animals, cells or tissue.
- **Computational or AI comparison:** models of brain function, or comparisons between neural data and AI models.
- **Physics-based theory:** frameworks from statistical mechanics, information theory, thermodynamics, dynamical systems or quantum physics applied to the brain or consciousness.
- **Measurement method:** a new way to record or image the brain.

Apply every check that bears on a claim, whatever the kind.

## Checklist

| check_id | What to look for | Why it matters |
|---|---|---|
| `brain.species_and_population_stated` | The organism, population, and recording or imaging level (single cell, circuit, whole brain) are stated where results are reported, not only in the methods. | Findings in mice, organoids or a patient group answer different questions from findings in healthy humans. |
| `brain.sample_size_adequate` | Number of subjects (and of sessions, neurons or trials, which are not subjects) is stated and adequate for the claimed effect; statistics account for repeated measures within a subject. | Small samples and pseudo-replication (counting neurons as independent subjects) produce effects that do not replicate. |
| `brain.multiple_comparisons` | Imaging and recording analyses correct for multiple comparisons, or use pre-specified regions and analyses. | Whole-brain searches find something by chance. |
| `brain.correlation_vs_mechanism` | Claims that a region or signal "underlies", "generates" or "causes" a function rest on intervention (stimulation, lesion, silencing, pharmacology) or are stated as correlation. | Pairs with the core check `causal_claim_from_correlational_data`; the commonest overreach in neuroscience. |
| `brain.report_confound` | For consciousness studies: the paper separates the neural correlates of being conscious of something from the correlates of reporting it, attending to it, or task demands (no-report paradigms or equivalent controls). | Otherwise the "correlate of consciousness" may be a correlate of pressing a button. |
| `brain.theory_test_discriminates` | When a paper tests a theory of consciousness, the result would have come out differently if a rival theory were true, and the predictions were stated before the data (adversarial collaboration, pre-registration). | A result every theory can accommodate tests none of them. |
| `brain.preregistered_or_replicated` | The study was pre-registered, or the main effect is replicated within the paper or by independent work. | Strongest single protection against flexible analysis. |
| `brain.model_validated_on_data` | Computational and AI-comparison models are fitted to or tested against real neural or behavioural data, with a comparison against simpler alternative models. | A model that fits is not evidence for its mechanism unless simpler models fit worse. |
| `brain.ai_similarity_interpreted_carefully` | Similarity between AI model activations and brain activity is not presented as showing the brain computes the same way, and the similarity measure's limits are stated. | Representational similarity can arise from shared inputs or task structure rather than shared mechanism. |
| `brain.physics_analogy_vs_mechanism` | A physics framework (criticality, free energy, phase transition, entropy, quantum coherence) is used as a measurable, tested hypothesis, not as an analogy or redescription. Look for the quantity measured and how it was estimated from data. | Saying the brain "is" critical or "minimises free energy" can be a metaphor or an empirical claim; only the second can be supported by evidence. |
| `brain.physics_quantity_estimated_soundly` | When a physics quantity is estimated from neural data (power laws, criticality exponents, entropy, integrated information), the paper addresses known estimation problems: subsampling, finite data, alternative distributions, approximations to intractable measures. | Power laws and entropy estimates are easy to obtain from noise; approximations to integrated information can disagree with each other. |
| `brain.complexity_measure_validated` | A complexity or information measure presented as indexing consciousness is validated against states where consciousness is independently known (wake, sleep, anaesthesia, disorders of consciousness). | Otherwise the measure indexes something, and calling it consciousness is the claim under test. |
| `brain.quantum_claim_testable` | Quantum proposals about brain function state a testable prediction or report an experiment, and address decoherence timescales in warm, wet tissue. | Distinguishes a physical hypothesis from a speculative framing. |
| `brain.method_demonstrated_on_neural_data` | Measurement-method papers demonstrate the method on real neural recordings and compare it against an established method. | Phantom or simulation results show the instrument works, not that it measures the brain better. |

## Claims typical of this field

- **"Neural basis of" or "where X happens in the brain"**: apply `brain.correlation_vs_mechanism`. Without intervention, rate the causal or mechanistic claim `partially_supported` at best and say what the supported version is ("activity in Y correlates with X in this task").
- **Animal results in the title or abstract stated about "the brain" or humans**: apply the core check `animal_or_cell_result_applied_to_humans`. If a careful reader would come away believing this was shown in people, the claim is `overclaimed`.
- **"Supports theory T of consciousness"**: apply `brain.theory_test_discriminates` and `brain.report_confound`. Consistency with a theory is weak support unless rivals predicted otherwise.
- **"The brain is critical", "operates near a phase transition", "minimises free energy"**: apply `brain.physics_analogy_vs_mechanism` and `brain.physics_quantity_estimated_soundly`. Separate the empirical claim (this quantity, estimated this way, takes this value) from the interpretive claim (therefore the brain works this way). Rate them separately.
- **Theoretical frameworks with no data**: the core rule applies. The claim that the framework is coherent is often `cannot_assess`; any claim that it explains consciousness or brain function without data is `overclaimed` (the profile's "theory presented as a finding").
- **"AI models and brains converge"**: apply `brain.ai_similarity_interpreted_carefully` and the core check `generalizes_past_tested_conditions` (which models, which brain areas, which stimuli).
- **Integrated information values, perturbational complexity**: apply `brain.complexity_measure_validated` and `brain.physics_quantity_estimated_soundly`.

## Explainer guidance

In `explainer`, always say in which species or system the result was found, how many subjects, and whether it shows correlation or intervention. For physics-based papers, say whether the physics is being measured or used as a way of describing the brain. The listener wants to know how far the conclusion honestly reaches; make that the centre of `how_well_supported`.

## Peer-review status

As in all modules: the `peer_reviewed_venue` signal does not adjust ratings.
