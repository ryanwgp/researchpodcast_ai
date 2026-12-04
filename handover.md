# Research Podcast AI: Handover

Handover from a design conversation with Claude (claude.ai) to Claude Code, to continue functional design and build.

**Owner:** Ryan Burke
**Status:** Concept and high-level architecture agreed. No code yet.
**Design whiteboard:** https://claude.ai/artifact/Pb1kxZ1V2sdDSvVZ33p5Js (pipeline, tranche table, overreach checks)

---

## 1. What this is

A personal tool that pulls new research from arXiv (plus bioRxiv and medRxiv for biology), reads and assesses it with a set of LLM stages, and produces a podcast-style audio episode Ryan can listen to while walking or gaming.

It is **not** a text-to-speech reader for papers. Papers read aloud are poor audio (equations, figure references, related-work sections). The value is in curation, plain-language explanation, honest assessment of evidence, and synthesis across papers.

### Goals

1. Weekly episodes, roughly 20 to 30 minutes, covering a small number of papers in ranked interest areas.
2. Honest framing: every episode separates what papers claim from what their evidence supports.
3. Guardrails against two specific failure modes:
   - **Overreach:** a paper (or the summary of it) claiming more than the evidence supports.
   - **False trends:** the synthesis inventing a coherent narrative across papers that don't actually share one.
4. Keep token cost low by caching the expensive per-paper reading and only paying for synthesis on demand.
5. A real hands-on project for learning multi-agent patterns, used where agency actually adds value.

### Explicit non-goals (for now)

- **No "implications" layer.** We deliberately dropped speculation about what research means for industry or for Ryan's work. It is where LLMs are most confident and least grounded. Revisit later, if at all.
- No verification of technical correctness (proofs, derivations). The pipeline assesses argument quality and evidence, not truth. "Can't assess" is a legitimate output.
- No public distribution. The feed is private.

---

## 2. Decisions made so far

| Decision | Choice | Why |
|---|---|---|
| Cadence | Weekly roundup, plus optional one-off deep dives | One day rarely has enough papers to show a real pattern |
| Trigger model | Hybrid: cheap stages scheduled and cached, expensive stages on demand | On-demand alone would take 10 to 20 minutes per run; scheduled alone wastes tokens |
| Architecture | Orchestrated pipeline first, then make two stages agentic | Most stages are fixed input to fixed output; full multi-agent everywhere adds cost and debugging pain with no quality gain |
| Agentic stages | Paper reader and critic | These benefit from tool use: checking code repos, reading appendices, re-checking source text |
| Critic placement | After synthesis, separate from the synthesizer | Bias enters when papers are combined; a model reviewing its own output is lenient |
| Synthesis vs script | Separate stages | Keeps analysis auditable; stops editorializing creeping back in during the "write for the ear" pass |
| Strength scoring | Categories, not numbers | 1 to 10 scores invite false precision |
| Rubric structure | Common core (overreach) + field module selected by category | Strength of evidence means different things in physics, ML, and biology |
| Peer review | Bonus signal checked in code, never judged by the LLM | Most arXiv papers are unreviewed preprints by design |
| MVP scope | 3 tranches with a 3-2-1 paper split | Each tranche needs a rubric that must be built and calibrated |
| Delivery | MP3 into a private podcast RSS feed | Gives offline playback, speed control and resume for free in any podcast app |

---

## 3. Pipeline

```
SCHEDULED AND CACHED (runs on a light schedule)

  [1] Fetch ──> [2] Relevance filter ──> [3] Paper reader ──> [4] Notes store
     (code)        (small model,            (mid model,            (JSON per
                    abstracts)               full text,             paper)
                                             agentic)
                                               ^
                                               │
                                        [3a] Code signals
                                            (code: venue, DOI,
                                             code repo, citations)

ON DEMAND (when an episode is requested)

  [5] Synthesizer ──> [6] Critic ──> [7] Script writer ──> [8] Audio and feed
     (strong model,      (strong model,    (mid model,          (code: TTS,
      notes only)         agentic)          approved claims      RSS)
          ^                  │              only)
          └── one revision ──┘
              (max 1 to 2 loops)
```

### Stage details

**[1] Fetch** (code, no LLM)
- arXiv API by category (see section 4). bioRxiv and medRxiv have their own free APIs.
- Respect source rate limits (arXiv asks clients to space requests out; check current terms before building).
- Store raw metadata: id, title, abstract, authors, categories, dates, `journal_ref`, `doi`, links.

**[2] Relevance filter** (small/cheap model, abstracts only)
- Rank against an interest profile per tranche. Keep the top N per tranche (MVP: see slots in section 4).
- The interest profile should include positive and negative examples (for example "not benchmark-chasing papers"). This is the biggest quality lever at MVP volume.
- Add a feedback loop later: Ryan marks episode segments as good or bad, which updates the profile.

**[3] Paper reader** (mid model, full text, agentic)
- One pass over the full text produces one structured note. Summary and evidence assessment happen together so each paper is only read once.
- Use arXiv HTML versions where available; fall back to PDF extraction.
- Agentic behaviour: check whether a linked code repo exists, read the appendix when the main text is vague, optionally fetch a cited baseline.
- Applies the core overreach rubric plus the field module for the paper's tranche (section 5).

**[3a] Code signals** (code, no LLM)
- Anything checkable in code is computed in code: published venue (`journal_ref`, `doi`), code link present, citation count via OpenAlex or Semantic Scholar, author affiliations.
- For week-old papers citations are near zero; don't lean on them.

**[4] Notes store**
- One JSON note per paper, schema-validated. Reusable across episodes and queryable later ("what have I heard about tool-use evals?").

**[5] Synthesizer** (strong model, reads notes only, never full text)
- Produces a plain analytic document: themes, agreements, conflicts, outliers.
- Every claim must cite paper IDs. Papers that fit no theme must be listed as outliers.
- Cross-paper synthesis only makes sense in tranches with several papers. In the MVP that is ML only (see section 6).

**[6] Critic** (strong model, agentic, adversarial brief)
- Audits the synthesis against the notes and, when needed, the source text.
- Checks: does each theme's cited evidence actually support it; which papers contradict or don't fit; where does wording overstate the evidence.
- Returns findings to the synthesizer for one revision. Hard cap of 1 to 2 loops.
- A tidy three-theme narrative every single week is itself a warning sign.

**[7] Script writer** (mid model)
- Converts only critic-approved claims into spoken form. Instructed not to add claims, adjectives of significance, or speculation.
- Uses spoken framing that matches the evidence ("the evidence presented supports this well", not "this result is solid").
- Ends each episode with a short "what to remember" list (3 bullets per segment) that can also go into a written digest.

**[8] Audio and feed** (code)
- TTS options to evaluate: commercial (ElevenLabs: best quality, highest cost), cloud (OpenAI or Google TTS: cheaper), local (Kokoro, Piper: free, less natural). TTS may cost more than the LLM stages for long episodes.
- Host MP3 + RSS on S3, Cloudflare R2, or GitHub Pages. Private feed URL.
- Each episode's show notes include arXiv links for every paper discussed.

---

## 4. Interest tranches

Ranked by Ryan. Only the first three are in MVP scope.

| Rank | Tranche | Sources and categories | Strength checks (field module) | MVP slots |
|---|---|---|---|---|
| 1 | ML and new architectures | cs.LG, cs.AI, stat.ML, cs.CL, cs.NE, plus keywords | Baselines, ablations, multiple seeds, eval size and contamination, code released | **3** |
| 2 | Physics, theory first | quant-ph, nucl-th, hep-th, gr-qc, cond-mat | Theory: internal consistency, recovers known limits, testable predictions. Experiment: significance (3σ evidence, 5σ discovery), systematic uncertainties, independent confirmation | **2** |
| 3 | Brain and consciousness | q-bio.NC, bioRxiv neuroscience | Human vs model organism, sample size, theory vs measurement | **1** |
| 4 | Compute and robotics engineering | cs.AR, cs.ET, cs.RO, physics.app-ph | Fabricated and measured vs simulated, test conditions, sim-to-real gap, benchmark comparability | Later |
| 5 | Core computer science | cs.GT, cs.DS, cs.DB, cs.DC, cs.IT, cs.MA | Proof completeness, complexity claims, realistic workloads | Later |
| 6 | Biology and health (disease, longevity) | q-bio, bioRxiv, medRxiv | Cell, animal or human evidence level; EQUATOR guidelines (CONSORT, STROBE, PRISMA) | Later |
| 7 | Economics | econ.TH, econ.EM, econ.GN (q-fin optional) | Identification strategy, robustness checks, data quality | Later |

Notes on the categories:
- **ML keywords:** Ryan wants post-transformer and alternative architectures, not just transformers: world models, state space models, predictive architectures, neuro-symbolic approaches. Encode these as explicit keywords in the ML interest profile.
- **cs.CL and cs.CV** were added by Claude, not requested. Confirm with Ryan whether to keep them; they are very high volume.
- **cs.ET** (emerging tech) sits in engineering because it is mostly new hardware (neuromorphic, photonic, quantum devices).
- **cs.NE** (neural and evolutionary computing) sits in ML.
- arXiv alone is thin for biology and medicine; bioRxiv and medRxiv are required for tranches 3 and 6.

### Slot allocation, not pure relevance ranking

Volume is very uneven (cs.LG and cond-mat post far more than econ.TH). If the filter ranks everything together, ML and cond-mat crowd out everything else. Instead each tranche gets a fixed number of slots per episode. Lower-ranked tranches only earn a slot when a paper clears a quality bar, so a slow week produces no filler.

---

## 5. Assessment rubric

### Core rubric: overreach (every paper, every field)

The paper reader extracts the 3 to 5 main claims, quotes the evidence offered for each, and only then rates each claim. Never a single one-shot "how strong is this paper" score.

Overreach checks:
- Generalizes past the tested conditions
- Causal claims from correlational data
- Animal or cell results applied to humans
- Simulation presented as real-world
- Benchmark score treated as general capability
- Unsupported "first" or "novel" claims
- Abstract or title stronger than the results

Per-claim rating: `supported` | `partially_supported` | `overclaimed` | `cannot_assess`

Also capture: limitations the authors state, and obvious limitations they skip.

**Why this core:** LLMs are reasonably good at spotting claims that reach past their evidence. They are weak at deep technical verification (proof errors, subtle statistics) and are biased toward polished writing and toward rating everything "moderately strong". Decomposing claims first and allowing `cannot_assess` counters both.

### Field modules

Selected by the paper's arXiv category (available in metadata, so code chooses the module). Each module is a checklist adapted from established field standards:

- **ML:** NeurIPS paper checklist, REFORMS checklist (ML-based science, leakage and evaluation pitfalls)
- **Physics (experimental):** significance conventions, systematic uncertainty treatment, independent confirmation
- **Physics (theoretical) and math:** internal consistency, known limits recovered, testable predictions. Expect frequent `cannot_assess` and treat that as correct behaviour.
- **Health, bio, human subjects:** EQUATOR Network guidelines (CONSORT, STROBE, PRISMA); ASA statement on p-values as a general anchor
- **Engineering:** measured vs simulated, test conditions, comparability

Ryan is not a specialist in these fields. The modules should be compiled from published standards (a research agent can draft them for Ryan's review), then validated against external ground truth (section 7).

---

## 6. MVP episode format

Weekly, roughly 20 to 30 minutes:

1. **ML segment (3 papers):** synthesized. Themes, agreements, conflicts, outliers. Critic's false-trend check runs here.
2. **Physics segment (2 papers):** single-paper explainers, not synthesis. Two papers can't show a trend.
3. **Brain and consciousness segment (1 paper):** single-paper explainer. This is where overreach will fire most often (animal-to-human, theory framed as finding), so its rubric needs the most care.
4. **What to remember:** 3 bullets per segment.

Each explainer covers: the problem, what they did, the main result, how well the evidence supports the claims, and what is suspicious or missing.

---

## 7. Calibration and testing

The pipeline is only trustworthy if the rubrics are checked against judgments made by experts.

- **Hand test set:** 10 to 15 papers Ryan has read himself.
- **ML ground truth:** OpenReview publishes reviews and accept/reject decisions (ICLR and others). Check whether the assessor's ratings track reviewer scores.
- **Known-bad papers:** Retraction Watch database.
- **Post-publication critique:** PubPeer threads flag specific flaws in specific papers.
- **Replication failures** where replication projects exist.

If the assessor rates retracted papers as strong, or doesn't track OpenReview at all, the rubric or prompt needs work. Also test whether the critic actually catches planted overreach in a synthesis, or just approves it.

---

## 8. Cost notes

Rough orders of magnitude from the design discussion. Verify against current pricing before committing.

- One paper, full text: roughly 10k to 25k input tokens. Cached once, reused across episodes.
- Synthesis reads notes only (roughly 500 to 800 tokens each), not full papers. Feeding 15 full papers into one prompt would be 200k+ tokens and lower quality.
- Relevance filtering across many categories is the bulk of daily volume; keep it on the cheapest model.
- TTS may exceed LLM cost for long episodes with premium voices.
- If run as a scheduled task in the Claude app rather than via the API, it uses plan usage instead of per-token billing, but is bound by usage limits.

---

## 9. Open questions for functional design

1. **Runtime:** local machine, cloud function, or Claude scheduled task? Affects storage, scheduling, and on-demand trigger.
2. **On-demand trigger:** how does Ryan request an episode? CLI, phone shortcut, chat command?
3. **Language and stack:** Python is the likely default (arXiv/bioRxiv clients, PDF extraction, TTS SDKs). Confirm.
4. **Model choices per stage:** which models for filter, reader, synthesizer, critic, script writer.
5. **Notes store:** flat JSON files in the repo vs SQLite vs a vector store for later querying.
6. **TTS provider and voice:** quality vs cost trade-off; single narrator assumed (not a two-host chat format).
7. **Feed hosting:** S3, R2, or GitHub Pages; how the feed is kept private.
8. **Interest profiles:** format and initial content for the three MVP tranches, including negative examples.
9. **Feedback loop:** how Ryan rates segments and how ratings feed back into filtering.
10. **Written companion:** should the "what to remember" bullets also go to a weekly digest (Ryan uses Notion)?
11. **cs.CL / cs.CV:** keep or drop from the ML tranche.

---

## 10. Suggested next steps for Claude Code

1. Confirm the open questions above with Ryan, starting with runtime, stack, and trigger.
2. Write JSON schemas for the stage contracts first: paper metadata, paper note (including per-claim ratings), synthesis document, critic findings, script. Most multi-agent failures are handoff failures, not reasoning failures.
3. Draft the paper reader prompt with the core overreach rubric, and the critic's adversarial brief. These two decide whether the guardrails work.
4. Build fetch + relevance filter + paper reader for the ML tranche only. Run on the hand test set and on OpenReview papers before going further.
5. Add synthesizer, critic, and script writer. Listen to output with basic, cheap TTS before investing in voice quality or feed hosting.
6. Add physics and brain tranches with their field modules.
7. Then: proper TTS, private RSS feed, feedback loop, and making the reader and critic properly agentic.

Optional early sanity check: try Google NotebookLM Audio Overviews on 2 or 3 papers to test whether the listening format works before building the voice layer.
