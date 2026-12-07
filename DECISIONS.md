# Decisions

Running log of design decisions for Research Podcast AI. Decisions in `handover.md` section 2 are treated as settled unless revisited here. Each entry records the choice, the reasoning, and what was traded away.

Status values: **Decided**, **Provisional** (direction set, final choice pending evidence), **Open**.

---

## P1. No dependency on local runtime environments (design principle)

**Status:** Decided (2026-12-04)

**Principle:** Every stage of the pipeline, scheduled and on demand, runs in a hosted, containerized environment. Nothing in the production path may depend on Ryan's own machines (no local cron, no local GPU, no locally stored notes or audio, no locally held credentials).

**Reasoning:**
- Episodes must be producible and triggerable while Ryan is away from his desk (walking, gaming), so the runtime cannot rely on a machine being on.
- A single container image is reproducible: the same build runs in CI, in the cloud host, and for debugging, which removes "works on my machine" drift between calibration runs and production runs.
- Keeps the host swappable: if the pipeline is packaged as a container, moving between hosts (for example GitHub Actions and Google Cloud Run Jobs) is a deployment change, not a code change.

**Implications:**
- All state (paper notes, episode artefacts, feed) lives in hosted storage, not on local disk.
- Secrets live in the host's secret manager.
- Any model component the pipeline runs itself (for example open-source TTS) must run inside the container on the host's CPU or GPU.
- Local execution is allowed only as a developer convenience (running the same container image), never as a required part of producing an episode.

**Trade-off accepted:** slightly more setup up front (container build, hosted storage, secrets) in exchange for independence from any personal hardware.

**Amendment (2026-12-06, Ryan):** for the MVP, P1 is the target design rather than a hard constraint. The MVP is an experiment: it may explore other hosting and storage options, including Ryan's desktop, and the choices are reassessed against P1 before the product is scaled or matured. AWS stays in the design, because learning AWS is a project goal (P2). The guardrails that keep the way back to P1 open:
- The pipeline runs as the same container image wherever it runs.
- Storage sits behind interfaces (`PoolStore`, the quarantine sink), so a store can be swapped without rewriting stages.
- Secrets come from the environment or a local `.env` that is never committed; in AWS they come from the secret manager.
- Every MVP choice that departs from P1 is recorded as a decision, with its exit path.

---

## P2. Runtime doubles as a reusable personal cloud platform and a learning vehicle (design principle)

**Status:** Decided (2026-12-04)

**Principle:** The hosted environment chosen for this project should also serve as the base for Ryan's other personal projects, and should be one of the mainstream clouds (AWS, GCP or Azure) so the skills transfer to professional settings.

**Reasoning:**
- AWS, GCP and Azure are the environments used across business sizes and industries; hands-on experience with one of them has value beyond this project. Learning is an explicit project goal (handover section 1, goal 5).
- A shared platform (one billing account, budgets, container registry, secrets, infrastructure-as-code, CI/CD) lets later projects start from a working foundation instead of repeating setup.

**Implications:**
- Each project is its own container image and its own job or service, isolated per project (GCP project, AWS account or Azure resource group), on shared foundations. It is a shared platform, not a shared container.
- Infrastructure is defined as code from the start so it is repeatable and reviewable.
- Spending guardrails are part of the platform, not an afterthought: budget alerts at minimum, and avoidance of always-on billed components (managed NAT gateways, load balancers, idle GPU instances), which are the usual cost trap for personal cloud accounts.
- Build only the foundations this project needs now; let the platform grow with the second project rather than designing for hypothetical ones.

**Trade-off accepted:** more account administration (IAM, quotas, no default hard spending cap) than developer-focused platforms such as Modal or Fly.io, in exchange for transferable skills and reuse.

---

## P3. Self-contained: one application for everything the listener sees (design principle)

**Status:** Decided (2026-12-05). Stated by Ryan; first applied in D16.

Everything the listener reads, requests, rates or is told about comes through the product itself: the podcast feed and the companion app. No Notion, no email digest, no separate notification channel. Until the app exists, the feed carries what the app will later carry. AWS account-level alerts (budgets, platform alarms) are administration of the cloud account, not part of the product, and are exempt.

---

## P4. MVP first, improve through use (development principle)

**Status:** Decided (2026-12-06). Stated by Ryan.

Get a working end-to-end MVP running and improve it from real use, instead of refining each stage deeply up front. Prompts, checklists and thresholds start simple and are tuned by evidence from runs, calibration and listening. Improvement is both manual (Ryan) and automated (agents, D29). Limits: the D25 automated gate still has to pass before the first episode, and the D26 rule still holds (a checklist's parameters change only by versioned pull request).

---

## P5. Spend within the plan's credits; pace work rather than overspend (cost principle)

**Status:** Decided (2026-12-07). Stated by Ryan; he may revise it.

Claude API work is funded first by the Claude Max plan's $100 monthly API credits. Development may run past the credits, but out-of-pocket overage across all of development is capped at **$200** (D30). If spend gets tight, the design is finalised first, and build and test runs move to scheduled intervals so their cost spreads across monthly credits instead of adding overage. Speed of calibration is traded for spend, not the other way round.

---

## D1. Runtime: AWS

**Status:** Decided (2026-12-04)

**Choice:** AWS. Scheduled and on-demand pipeline runs as ECS tasks on Fargate (CPU only). AWS Organizations with a management account (billing and governance only) and one workload account for this project. No NAT gateway or other always-on billed networking; tasks run in public subnets with outbound-only access. AWS Budgets from day one. GPU deferred until the TTS listening bake-off shows it is needed.

**Reasoning:**
- P2 narrowed the choice to AWS, GCP or Azure. Azure is out.
- Ryan already gets GCP experience through work. AWS fills the gap, and client environments he deploys into are frequently AWS.
- AWS complexity (multi-account, IAM, networking) is the learning value here, since it mirrors client landing zones.
- Compute cost for this workload is near zero on any of the three, so cost did not decide it.

**Trade-offs accepted:**
- Most admin effort of the three, and no default hard spending cap; mitigated by budgets, guardrail policies and avoiding always-on resources.
- Hardest GPU path (Fargate has no GPU). If GPU TTS is needed, options are AWS Batch on EC2 GPU instances or an external GPU inference service for the TTS stage only.
- Control Tower deliberately not used at the start: it enables paid services (Config, extra CloudTrail) that are overkill at personal scale. Can be added later as a learning exercise.

---

## D2. AWS foundation lives in a separate platform repo and session

**Status:** Decided (2026-12-04)

**Choice:** The shared AWS foundation (organization, identity, guardrails, budgets, Terraform state, reusable modules, account creation) is built in its own repository with its own Claude Code sessions. This repo contains only the podcast pipeline and its per-project infrastructure, and consumes a small set of outputs from the platform (account ID, deploy role ARN, state backend, module versions). Platform repo: `ryanwgp/awsmain`. Handover brief: `handoffs/aws-platform-handover.md` (copied to that repo as `HANDOVER.md`).

**Reasoning:**
- Different lifecycles: the foundation changes rarely and carefully, the pipeline weekly.
- Different blast radius and permissions: organization-level changes need admin rights the pipeline must never hold. This mirrors the platform-team / application-team split in client environments.
- Better LLM practice: focused context per repo (own CLAUDE.md), and organization-level credentials kept out of the pipeline session.
- Reuse: later personal projects consume the platform instead of copying it.

**Trade-off accepted:** a cross-repo interface to maintain, and two sessions to coordinate. Kept small by limiting the platform's published outputs.

**Sequencing:** pipeline functional design (this repo) does not depend on AWS existing and continues in parallel. The two meet at build step 4 (first deploy of fetch, filter and reader).

---

## D3. Weekly episode is scheduled for Sunday; on-demand is for deep dives only

**Status:** Decided (2026-12-04). Timing and failure handling refined by D23 (ready by Monday 08:00 Eastern).

**Choice:** The weekly episode is produced automatically every Sunday and is in the feed for listening during the following week. Fetch, filter and reader stages run on a light schedule through the week so notes are cached before Sunday. On-demand runs exist only for deep dives (and reruns). Exact Sunday run time and timezone: to be set at build time.

**Reasoning:**
- The handover made the expensive stages on-demand to save tokens, but synthesis, critic and script cost roughly $1 per episode, so token savings no longer justify on-demand for the weekly episode.
- On-demand weekly episodes would mean a 10 to 20 minute wait before listening. A scheduled episode is ready when Ryan is.
- The handover's hybrid model still holds: cheap stages cached through the week, expensive stages run once per episode.

**Trade-off accepted:** an episode is generated every Sunday even in a week Ryan doesn't listen (about $1 plus TTS). Slot rules already prevent filler in slow weeks.

---

## D4. On-demand deep dives via Lambda function URL; capture UX is an open feature

**Status:** Decided for MVP (2026-12-04); capture UX open for refinement

**Choice:**
- MVP trigger: an iOS Shortcut (including from the share sheet, so an arXiv page or link can be shared straight into it) sends a POST to a Lambda function URL, which starts an ECS task for the deep dive.
- Protections: secret token, one run at a time, weekly cap on on-demand runs, duplicate requests rejected.
- Request inputs (initial): `type` (`deep_dive` | `rerun`), `arxiv_id` or URL, optional free-text focus ("what I want to understand").
- The request API is designed so a future lightweight app can use the same contract.

**Reasoning:** Lambda function URL is cheap, simple and good AWS practice. The iOS share sheet gives a natural capture point with no app to build. Ryan uses an iPhone.

**Open feature: deep-dive capture and lightweight app.** Ryan wants to consider a lightweight app. To be refined:
- What the user captures (paper, focus question, priority, "add to next weekly" vs "make now").
- Delivery format of a deep dive (separate feed item, length, same explainer structure).
- App form. Claude's recommendation: a web app installed to the iPhone home screen (PWA) on S3 + CloudFront with Cognito sign-in, calling an API Gateway HTTP API with a JWT authorizer. Estimated cost near $0 per month. A native iOS app needs the $99/year Apple Developer Program for persistent installs and a Mac with Xcode, so it is not recommended.
- The app is most valuable as the feedback surface (rating segments, open question 9) and digest viewer, not only as a trigger.
- Sequencing: after the pipeline and rubric are validated (handover build steps 4 and 5), not before.

**Trade-off accepted:** a public endpoint protected by a token in the MVP. When the app arrives, move to API Gateway with proper user authentication.

---

## D5. Critic audits every segment, not only the ML synthesis

**Status:** Decided (2026-12-04), Ryan deferred to Claude's recommendation

**Choice:** The critic runs in two modes. Synthesis mode audits the ML synthesis (theme support, contradictions, false trends, overstated wording). Explainer mode audits each single-paper explainer's input (physics and brain segments): does each claim rating match the quoted evidence, are overreach patterns missed, is the wording stronger than the rating. The script writer only receives critic-approved content for every segment.

**Reasoning:** As originally drawn, the critic sat after the synthesizer only, and only ML is synthesized. The brain/consciousness segment, where the handover expects overreach most often, would have had no adversarial check.

**Cost:** roughly $0.10 to $0.30 per explainer paper, about $0.50 to $1 per week. Within constraints.

**Trade-off accepted:** small extra cost and a second critic prompt to calibrate.

---

## D6. Synthesis claims are scoped to the selected papers; no field-trend claims in MVP

**Status:** Decided (2026-12-04), Ryan deferred to Claude's recommendation

**Choice:** The synthesizer may describe relationships among the selected papers only: shared themes, agreements, conflicts, outliers. It may not make field-level trend claims ("the field is moving toward...") in the MVP. "No shared theme" is a normal, expected output. This is enforced in the synthesis schema and checked by the critic.

**Reasoning:** The relevance filter selects papers matching Ryan's interest profile, so they resemble each other by construction. Apparent themes across three filter-picked papers reflect the profile more than the field. The critic cannot catch this by checking evidence, because the shared evidence is real.

**Trade-off accepted:** episodes may sound less sweeping. That is the intended behaviour under the honest-framing goal.

---

## D7. Language and stack

**Status:** Decided (2026-12-04)

| Area | Choice |
|---|---|
| Language | Python 3.12+, `uv` for dependencies |
| Stage contracts | JSON Schema files in `/schemas` are the source of truth; validated in code at every stage boundary; Pydantic models for in-code use |
| Paper text | arXiv HTML first; if no HTML version, send the PDF directly to Claude (native PDF input) rather than building an extraction pipeline |
| Orchestration | One Python CLI running the stages in sequence inside one Fargate task; every stage output persisted so a failed run resumes from the last completed stage |
| Agentic stages | Anthropic SDK tool loop in our own container, with a small fixed tool set (fetch appendix, check code repo, re-read a section) |
| Pipeline IaC | Terraform, consuming modules from `ryanwgp/awsmain` |
| Container | Docker on a slim Python base; TTS model baked into the image |
| Testing | pytest; fixture papers from the hand test set; schema validation of every stage output |
| Frameworks | No LangChain/LangGraph or similar agent frameworks |

**Reasoning:** Python is first-class for the arXiv, Anthropic and TTS libraries. Schema files keep the handoffs explicit and readable by prompts, code and a future app; the handover notes that most multi-agent failures are handoff failures. Native PDF input avoids an extraction pipeline at a token cost only for papers without HTML. A single CLI is the least infrastructure that works. Running the agent loop ourselves keeps everything on AWS and teaches more than a hosted agent service.

**Trade-offs accepted:**
- PDF fallback costs roughly 2 to 3 times the tokens of HTML for those papers.
- Anthropic Managed Agents (hosted agent loop and sandbox) not used: we own the loop code in exchange for control, learning and no extra runtime billing.
- Step Functions deferred (see below).

**Later:** AWS Step Functions to orchestrate stages as separate tasks, once the pipeline works. Ryan wants this as AWS learning.

---

## D8. Model per stage

**Status:** Decided (2026-12-04)

| Stage | Model | Notes |
|---|---|---|
| Relevance filter | Claude Haiku 5.5 | Via the Message Batches API (50% price) since nothing waits on it |
| Paper reader | Claude Sonnet 5.5 | Highest-impact lever if quality falls short: Opus 5.5 adds about $2/week |
| Synthesizer | Claude Opus 5.5 | Notes-only input, hardest reasoning |
| Critic | Claude Fable 5.2 | Deliberately a different and stronger model than the synthesizer |
| Script writer | Claude Sonnet 5.5 | Strictly constrained rewrite for the ear |

**Requirement (AI model design):** the critic must run on a different, stronger model than the synthesizer. A model reviewing output from its own family tends to share its blind spots; a separate call with an adversarial brief helps, a different stronger model helps more. Extra cost about $0.60/week over an Opus critic.

**Requirement:** model IDs live in configuration, never in code, so any stage can be switched after calibration.

**Estimated LLM cost:** roughly $4 to 5 per week (prices as published at time of decision; verify before build).

**Trade-off accepted:** slightly higher critic cost for independence of review. Reader stays on Sonnet until calibration shows whether Opus is worth it.

---

## D9. Future companion app: React Native with Expo

**Status:** Decided (2026-12-04); build timing per D4 (after pipeline and rubric are validated)

**Choice:** The lightweight companion app (deep-dive capture, segment feedback, digest) is built with React Native and Expo (TypeScript), using Expo's cloud builds for iOS. Distribution to Ryan's own iPhone (development builds or TestFlight under the $99/year Apple Developer Program). App Store release is not a goal.

**Reasoning:**
- Ryan's goal is to learn mobile app design and build hands-on; he has worked on mobile apps only briefly, as a product owner.
- No Mac required: development runs live on the iPhone, builds run on Expo's cloud Macs. Consistent with P1.
- A native app can register a share-sheet extension, so capture from Safari or the arXiv site works without the Shortcut.
- macOS virtual machines on non-Apple hardware breach Apple's licence, so emulators are ruled out.

**Trade-offs accepted:** learning React Native and TypeScript rather than SwiftUI and Xcode. If Swift becomes a goal later, a Mac is needed. The home-screen web app (PWA) was the cheaper alternative but offers a thinner design and build experience and cannot appear in the share sheet.

---

## D10. Notes store: S3 for notes, DynamoDB as index; vector search deferred

**Status:** Decided (2026-12-04)

**Choice:**
- Paper notes are schema-validated JSON files in S3 (one per paper and version), the system of record.
- DynamoDB holds the index and state: paper status, tranche, week, episode membership, deep-dive requests, watched topics, and later segment feedback. It also serves the companion app.
- Questions like "what have I heard about X?" are answered with a DynamoDB metadata/keyword filter followed by one Claude call over the matching notes.
- Vector search is not a requirement. Ryan is interested in it as a learning topic; if added later, S3 Vectors is the low-cost route. Avoid OpenSearch Serverless (high minimum monthly cost).

**Reasoning:** Notes stay human-readable and versioned; DynamoDB gives proper querying and a clean backend for the app at near-zero cost, and is a common pattern in client AWS environments. At roughly 600 notes per year (about 400k tokens), a filtered set of notes fits comfortably in one Claude request, so embeddings add infrastructure without need.

**Trade-off accepted:** two stores to keep consistent (write the S3 note first, then the index entry; the index can be rebuilt from S3).

**Note:** the in-app deep-dive input requirement (D11) adds entities to DynamoDB: requests and watched topics. Table design follows from D11.

---

## D11. Deep-dive and topic input

**Status:** Decided (2026-12-04)

**Requirement:** Ryan requests deep dives through an input interface (in the companion app, and in the MVP via the iOS Shortcut's text input), by entering a specific study, a keyword or a topic. The share-sheet extension is demoted to a possible later enhancement, considered only if this requirement fails feasibility or acceptance.

**Supersedes:** the share-sheet capture idea in D4 and D9.

**Details decided (2026-12-04):** all three intents are in scope.

| Intent | Input | Pipeline | Est. cost |
|---|---|---|---|
| 1. Specific study | arXiv ID, link, DOI or title | Resolve paper, reader, critic (explainer mode), script, own feed item | ~$0.50 to 1 |
| 2. Topic deep dive | Free-text topic or keyword | Search (arXiv API; OpenAlex or Semantic Scholar for bioRxiv/medRxiv and cross-source), return ~10 candidates, **Ryan picks 3 to 5**, reader on each, synthesis, critic, script, own feed item | ~$2 to 4 |
| 3. Watch a topic | Keyword or phrase | No episode. Adds a weighted entry to the weekly relevance filter's interest profile | ~$0 |

- **User picks candidates** for topic deep dives. The system never auto-selects. Reason: auto-selection picks papers that match the phrasing, so they agree by construction (the D6 false-trend risk, amplified).
- Candidate lists include papers that appear to disagree or take a different approach, shown as such, so outliers are offered rather than filtered out.
- D6 scoping and the critic's false-trend check apply to topic deep dives.
- **Search window: last 12 months.** Older work makes "how well supported is this now" harder to judge because later work may supersede it.
- MVP front end: iOS Shortcut (text input; pick-list from candidates). Later: companion app as a two-step search-then-select flow.

**DynamoDB entities added:** request (type, input, status: submitted, searching, awaiting_selection, running, done, failed; linked papers and episode), candidate set (expires automatically via TTL after a few days), watched topic (phrase, weight, added date, active). Deep-dive paper notes share the notes store with weekly ones, marked by source. Single-table design to follow.

---

## D12. Text-to-speech

**Status:** Decided (2026-12-04)

**Choice:**
- TTS is a pluggable interface; provider is a config setting.
- Default to start: Kokoro (open-source, Apache 2.0), running on CPU inside the Fargate task.
- Final provider chosen after a listening bake-off on one real 25-minute script: Kokoro, one low-cost cloud voice (OpenAI or Google), and one GPU open-source model.
- The script writer outputs speech-ready text (no symbols or maths notation, acronyms handled, numbers written as spoken, IDs and links moved to show notes), backed by a small pronunciation lexicon.

**Reasoning:** Cost is near zero with Kokoro; listening is the only real test of 25-minute fatigue. Technical-text normalisation affects quality more than the choice of voice.

**Trade-off accepted:** Kokoro is less expressive than premium voices. If a GPU model wins the bake-off, it needs AWS Batch on EC2 GPU instances or an external GPU service (Fargate has no GPU), decided at that point.

---

## D13. Feed hosting and privacy

**Status:** Decided (2026-12-04)

**Choice:** Private S3 bucket behind CloudFront (origin access control, bucket not publicly readable). Privacy by unguessable URL: feed and audio under a long random path prefix, stored as a secret and rotatable by redeploying. Hygiene: `<itunes:block>Yes</itunes:block>` so directories don't list it, `X-Robots-Tag: noindex`, no bucket listing. Main listening app: Apple Podcasts, added by URL.

**Reasoning:** Works in every podcast app and keeps the offline download, speed control and resume that motivated RSS delivery. Content is commentary on public papers, so leak impact is low.

**Trade-off accepted:** anyone with the URL can listen. HTTP basic auth via a CloudFront Function can be added later if wanted.

**Episode features (to emit as standard so any podcast app benefits):** chapters per segment (ML, physics, brain, what to remember), a transcript generated from the script, show notes with links to every paper discussed.

---

## D14. Interest profiles and paper selection

**Status:** Decided (2026-12-04)

**ML selection mode C:** each week, prefer "anchor plus context" (the most relevant paper, plus one that supports or extends it and one that competes with or challenges it, all genuinely addressing the same problem). If no strong connected set exists, fall back to pure relevance and let synthesis report honestly, often "no shared theme". The episode states on air which mode was used and why the papers were chosen. Synthesis compares; it does not find trends (D6).

**Profile format:** one version-controlled YAML file per tranche in `/profiles` (description in Ryan's words, weighted keywords as labels, negative signals, 3 to 5 wanted and not-wanted example papers, quality bar (renamed significance bar in D26), selection rules), merged at run time with watched topics from DynamoDB (D11).

**Two-stage selection:**
1. Haiku 5.5 coarse pass over every abstract (batched): `strong` / `possible` / `no` with a one-line reason.
2. Sonnet 5.5 rerank of the shortlist (~20 per tranche) against the full profile: fills slots, applies mode C for ML, writes a selection rationale that goes into the show notes. Est. extra cost $0.10 to 0.20/week.

**Reasoning:** Comparison across deliberately related papers is honest and useful; implied trends are not. Example papers anchor taste better than descriptions. A rerank on a short list gives better slot decisions than a single cheap pass.

**Trade-offs accepted:** less breadth in anchor-plus-context weeks; more complex selection logic; Ryan must supply example papers before calibration.

**Status of profiles:** drafts written by Claude from the handover (2026-12-04). Ryan to edit descriptions and keywords and add real example papers. Example IDs must never be invented.

---

## D15. Feedback loop

**Status:** Decided (2026-12-04)

**Two signals, never mixed:**
- **Interest** (was this paper worth my time) feeds the relevance filter via profiles.
- **Trust** (did the assessment seem right) feeds reader and critic calibration only, via a calibration log reviewed with the test set (handover section 7). Never changes profiles.

**Rating scheme, per segment:** thumbs up / thumbs down plus optional reason tags. Interest tags: great pick, not my interest, too technical, too basic. Trust tags: felt overhyped, felt too harsh, explanation unclear. "More like this" turns a paper into a watched topic or a `wanted` example.

**Capture before the app:** rating links in each segment's show notes, pointing at the same Lambda used for deep dives, with a per-episode token. Tapping one in Apple Podcasts opens a browser tab and records the rating. The companion app (D9) later becomes the main feedback surface.

**Applying feedback:** never automatic. Monthly (or every N ratings), Sonnet drafts a profile change proposal with its evidence and opens it as a pull request against `/profiles`. Ryan merges, edits or closes it.

**Exploration slot:** about one week in four, one ML pick comes from `possible` rather than `strong`, labelled on air as an off-profile pick, to counter narrowing.

**Reasoning:** Automatic weight updates narrow the filter toward the familiar (a filter bubble), at odds with wanting new architectures, and make filter behaviour opaque. Separating interest from trust stops "that seemed oversold" being learned as "not interested".

**Trade-offs accepted:** browser-tab ratings are clunky until the app exists; profile improvements are slower because a human approves them.

---

## D16. Written digest lives in the companion app; one application for everything

**Status:** Decided (2026-12-04)

**Choice:** No Notion or email digest. The companion app (D9) is the single application for the digest, deep-dive requests, watched topics and feedback. Each episode's digest (what-to-remember bullets, per-claim ratings, paper links, selection rationale) is stored as JSON in S3 next to the notes, indexed in DynamoDB, and served to the app through the same API.

**Storage:** DynamoDB, consistent with D10. MongoDB was considered: Atlas has a free tier but adds a second vendor outside AWS; Amazon DocumentDB (MongoDB-compatible) has a high minimum monthly cost. Neither offers anything this workload needs that DynamoDB plus S3 does not, at near-zero cost.

**Long-form content:** DynamoDB items are capped at 400 KB, so long-form content (paper notes, digests, scripts, transcripts, audio) is never stored in DynamoDB. It lives in S3 as JSON, text or MP3; DynamoDB holds only small index records with S3 keys, status and query fields. The API reads the index, then fetches the S3 object. No additional backend is needed. If full-text or semantic search over long-form content becomes a requirement, options in order of cost: Claude over DynamoDB-filtered notes (current plan), S3 Vectors, then a small Postgres on RDS (roughly $12 to 15/month). OpenSearch is avoided because of its minimum cost.

**Interim until the app exists:** the digest content is also rendered into the episode's show notes and transcript (D13), so nothing is lost during the pipeline-first phase.

**Implication for sequencing:** because the app is now the only place to read digests and give rich feedback, the first app release should be small and early once the pipeline produces stable output: digest viewer plus ratings first, deep-dive requests next.

**Trade-off accepted:** no digest archive outside Ryan's own app; reading the digest depends on the app and its API being up.

---

## D17. Keep cs.CL and cs.CV in the ML tranche

**Status:** Decided (2026-12-04)

**Choice:** Both stay in the ML tranche. cs.CV papers pass to the LLM coarse filter only if a cheap keyword check in code matches an architecture or world-model keyword from the ML profile.

**Reasoning:** Volume costs little (Haiku coarse pass, about $0.05 to 0.10 per week extra). cs.CV carries much JEPA-style and world-model work; cs.CL carries much language-model architecture work. Dropping them would cut into Ryan's top interests. Noise is handled by the keyword guard, negative signals and the Sonnet rerank.

**Trade-off accepted:** a somewhat noisier shortlist; calibration will show whether the guards hold.

---

## D18. Quarantine, named validation rules, source adapters

**Status:** Decided (2026-12-04)

**Choice:**
- **Quarantine:** every model output that fails parsing, schema validation or a validation rule is kept (raw output plus errors) as a `quarantine_record` in S3 with a DynamoDB index entry, including outputs later repaired on retry.
- **Named validation rules:** rules JSON Schema cannot express live in one `validation/` module as named, tested functions (V1 to V12, listed in `schemas/README.md`), separate from stage code. Kept light: no rule versioning or formal audit log.
- **Source adapters:** one adapter per external source (arXiv, bioRxiv/medRxiv, OpenAlex, Semantic Scholar) maps responses into `paper_metadata`. Adding a source means adding an adapter.

**Reasoning:** borrowed from staged-integration practice Ryan knows: never lose what arrived, keep rules separate from flow, map sources into one canonical form. Quarantined outputs are the best material for improving prompts during calibration. No audit requirement applies, so the light version is enough.

**Trade-off accepted:** a little more storage and code; quarantine needs occasional clean-up.

---

## D19. Schema revisions after first review

**Status:** Decided (2026-12-04)

- Spoken text allows ordinary symbols such as %; code expands them to words before TTS (rule V9). The schema still rejects LaTeX, markup and code characters. Avoids needless retries.
- Critic coverage check (rule V10): code warns, and retries, when the critic leaves synthesis or note items neither approved nor excluded; on the final loop, unlisted items are treated as excluded.
- Selection history lives in DynamoDB only; `paper_metadata.selection` keeps the latest.
- Optional `focus_response` on paper notes and syntheses answers a deep-dive focus question, including whether the paper actually addresses it (rule V11).

---

## D20. Brain tranche widened to physics of the brain

**Status:** Decided (2026-12-04). Description changed by Ryan; criteria rewritten by Claude to follow it.

- `profiles/brain.yaml` description now includes theoretical and applied physics. Keywords, sources, negative signals and quality bar rewritten to match.
- Sources add physics.bio-ph, cond-mat.dis-nn, nlin.AO and quant-ph, behind a keyword guard (title or abstract must mention brain, neural, consciousness and similar). Same pattern as the cs.CV guard in D17.
- A paper goes to one tranche per week. Physics-category papers whose central question is the brain or consciousness go to the brain tranche; the rerank decides.
- Quality bar: theoretical and physics-based papers must connect to neural or behavioural data or make a testable prediction. Physics analogies presented as mechanisms, untestable quantum consciousness claims and complexity measures relabelled as consciousness are negative signals.
- The brain field module (reader prompt) gets physics-specific checks: analogy versus mechanism, testable predictions, validation of complexity measures.

**Reasoning:** physics-led consciousness work is where hype risk is highest, so widening the net only works if the bar rises with it. The guard keeps four broad physics categories from flooding the Haiku filter.

**Trade-off accepted:** more candidate papers for one slot; some quant-ph papers will be weighed by two tranches before assignment.

---

## D21. DynamoDB: single table, one overloaded GSI

**Status:** Decided (2026-12-06, Ryan, after a three-step review of entities, access patterns, and status and write rules), trimmed to the MVP scope set by D32: requests, episode and run status, notes index, ratings, quarantine, watched topics. The paper pool stays in SQLite. Full design: `design/dynamodb.md` 0.2.

- One table, `PK`/`SK` keys with prefixed values, one GSI (`GSI1`) for time-ordered lists (episodes, requests, ratings, notes by tranche), the weekly candidate pool, and a sparse index of open quarantine items.
- On-demand billing, TTL for rejected candidates and deep-dive candidate sets, point-in-time recovery and deletion protection on.
- Selection history is one "consideration" item per paper, episode and tranche: the weekly pool and the history are the same records.
- Status changes for requests and episodes are conditional writes, so retries and double taps cannot move a status backwards.
- The app reaches DynamoDB only through the API.

**Reasoning:** designed from 19 listed access patterns, each served by one GetItem or Query. Single-table design lets the app's episode and request screens load in one call, and it is the DynamoDB skill most worth learning for client work (P2).

**Alternative considered:** five small tables. Equally workable at this scale and easier to browse in the console; rejected mainly for learning value and the one-call screens.

**Trade-off accepted:** the table is harder to read by eye; ad-hoc analysis would need an export to S3 and Athena.

---

## D22. Remaining prompts and two new stage contracts

**Status:** Drafted (2026-12-05), not yet run. Calibration will change them.

- Prompts drafted for every model stage: coarse filter, rerank, physics theory, physics experiment and brain field modules, synthesizer, script writer (with a rating-to-speech vocabulary), monthly profile proposal.
- New schemas `relevance_coarse.schema.json` and `rerank.schema.json`, with rules V13 (one result per paper) and V14 (slot count, shortlist membership, one tranche per paper per week, empty-slot reason).
- Check ID prefixes: `ml`, `theory`, `experiment`, `brain`. The schema pattern allows no underscore before the dot, so the module names `physics_theory` and `physics_experiment` cannot be prefixes.
- Physics papers get both physics modules; the reader decides which applies after reading.
- The rerank enforces the brain-over-physics overlap rule (D20) through an `excluded` reason, `belongs_to_other_tranche`.

**Reasoning:** every stage with a model now has a written contract and prompt, so the pipeline can be built and calibrated end to end.

---

## D23. Weekly run timeline and failure handling

**Status:** Decided (2026-12-05)

**Requirement (Ryan):** the weekly episode is ready to listen to by **Monday 08:00 US Eastern**.

**Timeline (America/New_York; EventBridge Scheduler runs in that time zone, so daylight saving is handled):**

| When | What |
|---|---|
| Daily, Mon to Fri | Fetch new listings and run the coarse filter; results cached (D3) |
| Sun 06:00 | Main run: rerank, reader, synthesis, critic, script, TTS. Expected 1 to 2 hours. Starts after arXiv's last announcement of the week (Thursday 20:00) and before the next (Sunday 20:00), so the window is exactly one announcement week. |
| Sun 12:00 | Retry pass 1: resume any failed or missing stage |
| Sun 20:00 | Retry pass 2 |
| Mon 05:00 | Cut-off: publish whatever has passed |
| Mon 08:00 | Deadline, with three hours of margin |

If everything succeeds on Sunday morning the episode publishes then; the retry passes and cut-off only act on unfinished runs.

**Failure handling: publish what passed (option B), with retries before the cut-off.**
- Each segment succeeds or fails on its own after selection.
- **Transient failures** (network, API overload, arXiv or bioRxiv down, TTS crash) are retried within a stage with backoff, then by the retry passes.
- **Persistent failures** (note quarantined after 3 attempts, critic excludes all content) are not retried with the same paper. A single-paper slot (physics, brain) is refilled once from the rerank's ranked list if the next paper plausibly clears the significance bar (D26); otherwise the slot is empty. In ML, if a context paper fails the synthesis runs on the remaining papers (minimum two); if the anchor fails, selection falls back to pure relevance. Any substitution is disclosed on air.
- At the cut-off, the episode publishes with the segments that passed. The script includes one plain spoken line for each missing segment ("the brain paper didn't get through review this week"), with the reason in the show notes.
- If no content segment passed, no episode is published; the listener is told through the product (D24).
- Retry passes count toward the run's cost ceiling (D30).

**Reasoning:** Monday 08:00 leaves almost a full day of slack after a Sunday morning run, so waiting out transient outages costs nothing, while persistent failures should not hold the episode. Treating a failed segment like an empty slot reuses rules that already exist (D5, D14) and keeps the product honest about gaps.

**Trade-off accepted:** an occasional thinner episode; substitution logic in selection.

---

## D24. Notifications through the product only

**Status:** Decided (2026-12-05). Applies P3.

**Before the app exists:** the feed is the notification channel.
- A partial episode says on air what is missing, and its show notes carry a short run report (which segment, which stage, why).
- A week with no content publishes a short notice item in the feed instead of an episode: about 20 seconds of speech plus show notes explaining what failed. Apple Podcasts shows it like any new episode.
- Deep dives: a finished deep dive appears as its own feed item (D11). A failed one publishes a short notice item. Topic deep dives that need candidate selection are handled by the iOS Shortcut, which polls the request status.

**With the app:**
- An in-app inbox lists events, and the episode list shows run status (DynamoDB episode status, D21).
- Push notifications for: weekly episode published (and whether anything is missing), no episode this week, deep-dive candidates ready to pick, deep dive ready, deep dive failed.
- Push is sent through Expo's push service, which forwards to Apple's push service (APNs). Any iPhone push has to go through Apple's service; from the listener's side it is still the app. AWS-native alternative: SNS mobile push to APNs directly, more setup, more AWS learning. Default: Expo push, revisit at app build.
- Not notified: quarantine items and retries that recovered. They appear in an in-app run log, not as alerts.

**Exempt (P3):** AWS Budgets and platform alarms email the account owner. They concern the cloud account, not the product.

**Reasoning:** Ryan wants one self-contained product. The feed is already on the phone and already notifies on new items, so it covers the gap until the app exists without adding a channel.

**Trade-off accepted:** before the app, a run that fails so badly it cannot publish even a notice (for example the feed upload itself fails) is silent until Monday morning. A CloudWatch alarm on that case emails the account owner under the P3 exemption.

---

## D25. Calibration gate: automated tests first, hand test set during the first four weeks

**Status:** Decided (2026-12-06), option B.

**Gate before the first episode:** the three tests that need none of Ryan's time must pass.

| Test | Pass mark |
|---|---|
| Critic catches planted errors: 10 syntheses with one deliberate flaw each (false trend, inflated support level, hidden conflict) plus 5 clean ones | Catches at least 9 of 10 flaws and approves at least 3 of 5 clean ones |
| Known-flawed papers: about 10 retracted or PubPeer-criticised papers whose flaw shows in the paper itself | Reader flags the flaw, or downgrades the affected claim, in at least 7 of 10 |
| Stability: reader run twice on 5 papers | Same rating on at least 80% of claims |

**Measured during the first four weeks:**

| Test | Pass mark |
|---|---|
| Ryan's hand test set: papers he rates before seeing the reader's notes | Matches him or is one rating step away on at least 80% of claims, and never rates as supported a claim he rated overclaimed |
| OpenReview: about 30 ICLR papers | Reader finds at least half the evidence weaknesses the reviewers name (named weaknesses, not scores: acceptance reflects novelty as much as evidence) |

During the calibration period each episode says on air that ratings are still being calibrated.

**Hand test set size (Ryan, 2026-12-06):** 5 to 8 papers per tranche to start (ML, physics, brain), in line with P4. Weighting and selection are refined through real use and demo feedback (UAT), not by enlarging the set up front.

**Reasoning:** the automated tests protect against the worst failure, trusting unchecked ratings, without waiting on Ryan's reading time; the hand set and OpenReview still run, with the on-air caveat covering the gap.

**Trade-off accepted:** the first four episodes are heard before human agreement is measured.

---

## D26. Selection judges topic; quality is audited by fixed, versioned field checklists

**Status:** Decided (2026-12-06). Stated by Ryan.

**Requirement (Ryan):** interest profiles and the relevance stages judge topic and significance only. Quality is judged by a structured, auditable framework based on each field's established standards, so that the judgment parameters (not the individual judgments) stay fixed over time.

**Choice:**
- **Profiles:** example papers are marked on topic only. `negative_signals` hold topical and significance signals only. `quality_bar` is renamed `significance_bar` and states topical significance (scale, breadth, sign of real progress). Quality signals previously in the profiles (small samples with broad claims, animal results framed as human, physics analogy as mechanism, benchmark-only capability claims, missing code or ablations) already exist as items in the reader's field checklists and are judged only there.
- **Reader checklists are the audit framework.** Each field module (`prompts/reader/modules/`) is a fixed checklist adapted from established standards (ML: NeurIPS paper checklist and REFORMS; physics and brain: the field checks in each module). For every item that bears on a claim, the reader answers against the checklist with a quote from the paper as evidence (paper_note schema).
- **Parameters stay fixed:** checklist items, rating scale and pass marks change only by pull request that bumps the module's `prompt_version`, and a changed module must pass the D25 automated tests before it is used. Every note records the module version, so ratings can be traced to the parameters that produced them. Listener feedback never edits a checklist; trust ratings go to the calibration log (D15).
- **Slot gate moves after the reader:** the rerank no longer guesses quality from the abstract. A paper that fails the reader's checklist is treated like any persistent failure (D23): the slot is refilled once from the ranked list, or left empty.

**Implemented (2026-12-06):** rerank prompt 0.2.0 and `schemas/rerank.schema.json` use a per-paper `significance` field and the `below_significance_bar` exclusion reason.

**Reasoning:** an LLM asked "is this good?" drifts with prompt wording and model versions; a versioned checklist with quoted evidence can be audited and recalibrated. Keeping topic and quality apart mirrors D15's split between interest and trust.

**Trade-off accepted:** the reader runs on some papers that then fail the checklist, at about $0.20 each.

---

## D27. Profile scope revised from Ryan's example papers

**Status:** Decided (2026-12-06) for physics and brain, from Ryan's marks on 24 papers. **ML scope: Open, needs end-user input.** Ryan chose to start with the widened ML tranche, and to revisit it specifically from UAT and listening (alternatives kept: a separate fourth tranche for applied and agentic AI, or applied and agentic only).

- **ML** widened from architectures only to AI from architectures to agents and applied practice: recursive self-improvement (major but not the only interest), agents that adapt to changed rules, spec-driven development and correctness of AI-generated code, AI designed for real-world decisions. Architecture topics stay, mostly at medium weight. `cs.SE` added behind a keyword guard. Removed the negative signals that rejected applied work ("existing model applied unchanged", "prompting without architectural insight").
- **Physics** weighs theory and application equally (to refine in early testing) and widens to particle physics, gravitational waves, dark matter and dark energy, stellar physics and cosmology, quantum computing (housed here), and quantum effects in materials and chips. Sources add `hep-ph`, `hep-ex`, `astro-ph.CO`, `astro-ph.HE`, `astro-ph.SR`, `physics.app-ph`.
- **Brain:** animal-only studies removed from scope; AI consciousness stays in this tranche; moral or ethical reflection without new understanding is out; brain-network interaction at scale and theory of neural dynamics move up.
- **General significance signal (all tranches):** skip small-scale or narrowly targeted studies that don't indicate real progress or contribute to a breakthrough area or application, and case studies whose result is predictable.

**Trade-off accepted:** the wider physics sources raise coarse-filter volume (astro-ph and cond-mat are large); Haiku batch cost rises by cents a week, to be checked in the first runs.

---

## D28. MVP reader assesses a summary of the paper

**Status:** Decided (2026-12-06, Ryan, P4). Reader input for the MVP: **abstract, introduction and conclusion** (chosen over abstract only and over full text with a short summary note out).

- For the MVP, the reader's checklist and overreach ratings, and the validation rules that check them, run on the abstract, introduction and conclusion (roughly a quarter of the paper) instead of a deep full-text extraction. The source adapter takes these sections from arXiv's HTML version (D7). Where a paper has no HTML version, or its sections can't be identified, the whole PDF is sent to Claude as native PDF input and the reader is told to use the abstract, introduction and conclusion (Ryan, 2026-12-06; about $0.10 per paper). The note records which source was used.
- **Targeted section fetch (Ryan, 2026-12-06):** when a claim or checklist item depends on detail the three sections lack (methods, experiments, results, appendix), the reader may fetch up to 3 more sections per paper with its `read_section` tool (D7; raised from 2 on 2026-12-07 after the 8-paper probe in D35's review, where 3 of 8 papers needed 3 or more). Each field module names a default first fetch: ML the experimental setup, physics experiment the systematics, brain the methods, physics theory none. This adds about $0.03 to $0.07 per paper where used, and stays inside the D33 tool-turn cap. `text_source.tools_used` records each fetch, so the fetch rate is tracked alongside the `cannot_assess` rate.
- V1 (every quote occurs in the source) checks against whatever text the reader was given. That includes fetched sections.
- Checklist items the summary cannot answer are rated `cannot_assess`, never guessed. Their rate is tracked: a high `cannot_assess` rate in calibration is the evidence for moving to full text.
- Step 2 of the build order stays the same: reader, the 14 validation rules and quarantine, with most unit tests on the rules because they are deterministic.

**Trade-off accepted:** a thinner first assessment, especially for checks that live in methods sections (sample size, baselines, ablations).

---

## D29. Agentic improvement loop for the reader and calibration (build steps 2 and 3)

**Status:** Decided (2026-12-06). Stated by Ryan: include agentic assessment and recursion so the system improves through test iterations faster than he can by hand. Automated and manual review both run.

**Loop (runs during development, never in the weekly run):**
1. Run the reader on a set of test papers (known-flawed set, planted-error syntheses, stability pairs, and Ryan's hand set once it exists).
2. An **assessor agent**, on a different and stronger model than the reader (as for the critic, D8), scores each note against the fixed checklist and the D25 pass marks, and explains each miss with evidence.
3. An **improver agent** proposes changes to the prompt from the misses.
4. The changed prompt is re-run. It is kept only if it scores better on a **held-out** part of the test set that the improver never saw (guards against overfitting to the test papers).
5. Repeat, up to a fixed number of rounds and a fixed cost per session, or until scores stop improving.

**What the agents may and may not change (D26):**
- May change: prompt wording, instructions, worked examples, ordering, model choice per stage (via config).
- May not change: checklist items, the rating scale, D25 pass marks, the test sets or the held-out split. Those change only by a pull request Ryan reviews.
- Each loop run works on its own branch. Every accepted change is one commit that bumps the prompt's `prompt_version` and records the before and after scores in the commit message. The run ends with one pull request. Nothing is merged automatically.

**Review of every proposed change (Ryan, 2026-12-06):**
- Agent adjustments are individual commits, not one pull request each. Ryan reviews the run's single pull request before merge, with a sample of notes before and after, and merges it himself. He also spot-checks papers outside the test set.
- Before merge, a separate **audit agent** checks the pull request for unwanted adjustments, commit by commit as well as the net diff (a drift can be added in one commit and hidden by a later one). It is independent of the improver and assessor: a fresh session with no access to their reasoning, given only the diff, the fixed checklist, the D25 pass marks and the test-set definitions. It looks for:
  - drift in judgment criteria: wording that softens or hardens a checklist item, or changes what counts as supported or overclaimed, without changing the item's text
  - changes to checklist items, the rating scale, pass marks, test sets or the held-out split, which are forbidden here
  - instructions that would help the reader pass the tests without reading better, such as hints about specific test papers
  - score gains that come only from the training part of the test set
- The audit writes a pass, flag or fail report on the PR. A fail blocks the merge until Ryan decides; a flag is for Ryan to weigh. The audit agent never edits the PR.

**Applies to:** step 2 (reader plus validation rules: the assessor also reviews quarantined outputs to suggest prompt fixes) and step 3 (calibration: the loop is how prompts are tuned against the three automated tests).

**Reasoning:** Ryan's time is the bottleneck in calibration. A bounded, held-out, PR-gated loop speeds iteration without letting the system grade its own homework or move its own goalposts.

**Trade-off accepted:** extra model cost during development (to be capped by the cost ceiling, still open), and the risk that a stronger assessor shares blind spots with the reader, which Ryan's manual review covers.

---

## D30. Cost ceiling: MVP under $8 per weekly run

**Status:** Decided (2026-12-06). Ceiling stated by Ryan; enforcement details proposed by Claude.

**Requirement (Ryan):** start cheap, under $8 per weekly run and lower if possible, to find out whether the product is worth adopting. Spending scales later only with his own demand and with new features.

**Choice:**
- **Weekly run ceiling: $8**, including both retry passes (D23). Target is well below it: the D8 estimate is $4 to 5 for model calls, and Kokoro TTS (D12) adds nothing per episode.
- **When a run reaches the ceiling:** no new model calls start; the run publishes the segments that already passed, and the show notes say the cost cap was reached (D23, D24).
- **Deep dives:** $3 each, separate from the weekly run.
- **Monthly AWS budget: $60**, with an AWS Budgets email at 80% to the account owner (P3 exemption).
- **Development spend** (calibration, the D29 improvement loop) has its own caps, so tuning never draws on the weekly run's budget (Ryan, 2026-12-06): **$30 per session** (about 3 improvement rounds at roughly $10 each). The earlier $300 calibration-phase cap is replaced by the P5 rule (Ryan, 2026-12-07): **at most $200 out of pocket beyond the monthly API credits, across all development**. Estimate behind it, ±50% from list prices: 12 to 17 sessions over the first 4 to 8 weeks (reader 6 to 9, critic 2 to 3, script 1 to 2, D25 gate runs about 3), about $225 to $325 in total. Actual cost per round is measured in the first session, and the caps are revisited if the estimate is far off.
- **Funding (Ryan, 2026-12-07):** Claude API calls are paid first from the Claude Max plan's $100 monthly API credits. These cover direct Claude API use only, not Claude Code or Bedrock, and they don't roll over. One Console organization is linked to the plan in claude.ai (*Settings → Billing → API credits*), and the pipeline's API key must come from that organization. Steady-state weekly runs, deep dives and rescores (about $20 to $30 a month) fit inside the credits. The per-run, per-deep-dive and per-session caps stay as safety rails against runaway loops. Overage beyond the credits bills the card and counts against the $200 development limit. AWS costs are separate (the $60 budget).
- Every stage run records `cost_usd` (D21), so the ceiling is checked in code before each model call.

**Watch:** the wider physics sources (D27) add papers to the coarse pass. Batch pricing keeps this to cents, to be confirmed in the first runs. Model prices are re-checked before build (D8).

**Trade-off accepted:** an expensive week can lose a segment to the cap rather than overspend.

---

## D31. Three-month backlog pool, ranked by alignment × recency

**Status:** Decided (2026-12-06). Change request from Ryan; design by Claude, approved by Ryan with a recency floor of 0.75 and full competition. Alignment scoring and score-ordered shortlist land in PR 7; the harvest command and pool storage follow in a later PR.

**Requirement (Ryan):** selection is not limited to the week's new papers. A one-off harvest of the last 3 months is stored with a topical alignment value, its URL and key attributes, and is available to selection. Alignment is the main signal, and newer papers weigh more, linearly. Ryan chose a blended score over a strict order, a floor of 0.75, and a 3-month window (first proposed as 6 months; narrowed by Ryan the same day).

### 1. Harvest (one-off job, code only)

- **Source:** the arXiv API adapter from PR 6, queried one month at a time by category and submission date. One query returns at most 30,000 results, so the harvest goes month by month. Pages hold 2,000 results, one request every 3 seconds. Fallback: arXiv OAI-PMH, its bulk metadata interface, if paging proves unreliable at this volume.
- **Scope:** first versions submitted in the 3 months (91 days) before the first weekly run. One-off: the harvest is not repeated; afterwards the pool is fed only by the weekly fetch. ML tranche first (build step 1); physics and brain follow when those tranches are built.
- **Volume:** estimated 25,000 to 40,000 ML papers. This is unverified: arXiv can't be reached from the build sandbox, so the first harvest will measure it. About 20 requests, a few minutes.
- **Where it runs:** the same container image as a `backfill` command, on Fargate once AWS is ready (P1). It can't run in the cloud build sandbox, which has no route to arXiv.
- **Keyword guard:** same rule as the weekly fetch. Papers it stops are stored with alignment 0 and the guard as the reason, so the pool is complete and auditable.

### 2. Alignment value

- The coarse pass returns an **alignment band from 0 to 4** with a one-line reason, instead of a label:

| Band | Meaning |
|---|---|
| 4 | Central question is a `high` profile interest or a watched topic |
| 3 | Central question is a `medium` interest |
| 2 | A `low` interest, or a high interest addressed in passing |
| 1 | Adjacent: the profile description suggests the listener might want it |
| 0 | No real connection, or clearly a negative signal |

- Code derives the existing label from the band (3 to 4 strong, 1 to 2 possible, 0 no), so the rest of the pipeline and the schema's label field keep working.
- **Why bands, not 0 to 100:** a small model's fine-grained scores are noisy from run to run. Five defined bands stay stable and can be audited from the reasons.
- The same prompt scores both weekly and backlog papers, so their scores are comparable. Changes: `relevance_coarse.schema.json` gains a required `alignment` field (no outputs are stored yet, so no migration), and the prompt becomes `relevance-coarse-0.3.0`.
- Every score records the prompt version and the profile version. After a profile change the pool can be re-scored, for about the same cost as the first run.

### 3. Ranking: blended score

`score = alignment × recency_weight`, where `recency_weight = 1.0 − 0.25 × age_days / 91` (floor 0.75 at 3 months). The age is measured on the episode date, and papers older than 91 days leave the pool. Window and floor live in config, not code.

| Paper | Score |
|---|---|
| Alignment 4, this week | 4.0 |
| Alignment 4, 6 weeks old | 3.5 |
| Alignment 4, 3 months old | 3.0 |
| Alignment 3, this week | 3.0 |
| Alignment 3, 3 months old | 2.25 |
| Alignment 2, this week | 2.0 |

A core-interest paper stays at or above a new medium-interest paper for the whole 3 months; within the same band, newer always wins. The backlog is about 13 times larger than one week, so early episodes will lean towards older papers until the pool drains (section 4).

- **Shortlist:** the top 20 by score with alignment of at least 1. Exploration weeks keep their 5 places for possible papers (D15). This replaces the current order, which is label first and then fetch order.
- **Rerank input:** gains `alignment`, `age_days`, `score` and `source` (weekly or backlog). Sonnet still makes the final selection, and V14 still applies.
- **Slot eligibility: full competition** (Ryan, 2026-12-06). Backlog and new papers compete for every slot and role on the blended score. Each paper can be selected at most once (previously covered papers leave the pool).
- **Disclosure:** when a selected paper is from the backlog, the rationale and the on-air introduction give its submission month, so the listener knows it isn't from this week (P3, D14 disclosure). The show notes take the month from `paper_metadata`, not from the model.
- **Watch in the first episodes:** with a 3-month pool, early episodes may be mostly older papers. The score already discounts them. If listening shows too few new papers, raise the slope or cap backlog picks per episode by a versioned change.

### 4. Pool lifecycle (stops the same old papers coming back every week)

- **Selected:** leaves the pool (its paper note is kept as normal).
- **Excluded by the rerank** (negative signal, below the significance bar, duplicate, other tranche): leaves the pool.
- **Ranked but not selected:** stays. It can compete again with a decaying weight, for at most 4 shortlist appearances.
- **Past 91 days:** leaves the pool (DynamoDB TTL).
- New weekly papers join the same pool, so one ranking covers both.

### 5. Storage

- **DynamoDB, one pool item per paper and tranche:** `PK = PAPER#<id>`, `SK = POOL#<tranche>`. Attributes: title, abstract-page URL, PDF URL, primary category and categories, submitted date, version, DOI, journal ref, alignment, label, reason, prompt version, profile version, scored-at, status, shortlist appearances, TTL.
- **Query path:** a GSI with `GSI1PK = POOL#<tranche>#available` and `GSI1SK = A<alignment>#<submitted>` reads candidates with alignment of at least 1. Code computes the blended score, because the score changes every week as papers age and so can't be stored as a sort key. The DBA analogy: index on (alignment, date), and compute the score in the query layer.
- **Full metadata** (abstract and authors) stays in S3 as `paper_metadata` JSON (D10, D16). The pool holds index fields only.
- Adds one item type and one GSI to the proposed DynamoDB design (D21, still Proposed).
- **MVP:** superseded by D32 (SQLite pool file in S3). The DynamoDB layout above is the post-MVP design.

### 6. Cost

- **Harvest:** $0 (public API).
- **One-off ML scoring:** about $1 to $2 on Haiku through the Message Batches API (about $0.03 per 1,000 papers, estimate). Counted against the development cap, not the weekly run (D30).
- **Weekly:** no new model calls; weekly papers were already being scored. The rerank input grows by a few fields per paper, which is negligible.
- **Re-scoring** after a profile change: the same as the one-off scoring.

### 7. Changes to code already written

- PR 7: the coarse prompt and schema gain alignment, the shortlist orders by score, and the rerank receives alignment, age and source.
- New: a `backfill` command, pool storage behind an interface (in-memory for tests, DynamoDB later), and the pool lifecycle rules.

**Trade-offs accepted:** a one-off scoring cost and a larger candidate pool, in exchange for episodes not being limited to one week of output. Older papers compete on alignment, discounted by age, rather than being excluded.

---

## D32. MVP paper pool: one SQLite file in S3

**Status:** Decided (2026-12-06, Ryan). Revised the same day: the desktop Postgres copy was dropped ("No need at all for any local hosting").

**Choice:** the paper pool (D31) is a single SQLite file, `pool.sqlite`. SQLite is an embedded engine: the whole database (tables, indexes, data) is one file, and the query engine is a library inside the pipeline's Python code (standard library `sqlite3`). There is no database server.
- Each weekly run downloads the file from S3, runs ordinary SQL against it (insert this week's scored papers, delete rows past 91 days, select candidates), and uploads it back. S3 is where the file sits between runs. Until AWS is ready it lives on a mounted volume; only the path changes.
- The weekly run is the only writer, once a week, and takes a lock (an S3 conditional write on the upload).
- Deep dives read the same file.
- **Ad hoc analysis:** Ryan downloads a copy of the file and opens it in DBeaver or the `sqlite3` shell. Nothing runs locally and nothing flows back.

**Why:** no server to run, patch or pay for, and no dependency on any local machine (P1 holds in full). Plain SQL fits Ryan's relational background.

**Pool table:** `pool(paper_id, tranche, title, abstract, abstract_url, pdf_url, primary_category, categories, submitted, version, doi, journal_ref, alignment, label, reason, prompt_version, profile_version, scored_at, status, shortlist_appearances)`. Primary key `(paper_id, tranche)`, index `(tranche, status, alignment, submitted)`. The abstract stays in the row, which settles D31 section 5 in favour of one store.

**Expiry:** each weekly run deletes rows submitted more than 91 days before the episode date, and queries also filter by age. This replaces the DynamoDB TTL in D31 for the MVP.

**DynamoDB in the MVP (Ryan, 2026-12-06):** DynamoDB is in MVP scope and holds what more than one process writes:
- deep-dive and rerun requests (written by the request Lambda, read and updated by tasks);
- episode and run status (conditional writes, so a retry or double tap can't move a status backwards);
- the notes index from D10 (written by the weekly run and by deep dives, which can overlap). The notes themselves stay as JSON in S3.

The SQLite file holds only the paper pool, which has a single writer. Rule of thumb: one writer and analytical queries go to the SQLite file; several writers or key lookups for the app go to DynamoDB. The item layouts come from D21 (single table, one GSI), trimmed to these entities; D21's candidate-pool and consideration items are not used while the pool is in SQLite.

**When to move the pool off SQLite:** when more than one process must write it at the same time. The pool would then move into DynamoDB (D21's candidate items) or a server database such as RDS Postgres.

**Alternatives considered:** a Postgres analysis copy on Ryan's desktop in an isolated WSL2 container, synced from S3 (designed, then dropped as unnecessary); hosted free-tier Postgres such as Neon or Supabase; everything in DynamoDB per D21, rejected because ranking, age filters and ad hoc SQL are analytical queries that DynamoDB serves poorly; the notes index in the SQLite file, rejected because it has two writers.

**Trade-off accepted:** a single writer, so runs take a lock. A downloaded copy is a snapshot, as fresh as its download.
---

## D33. Guards against hung jobs and endless loops

**Status:** Decided (2026-12-06, Ryan), from a risk audit of the design.

**Already in place (kept):** model output validation retries at most 3 times, then quarantines (D18). The critic loop is capped at 2 rounds. arXiv calls retry 4 times with backoff. A batch waits at most 6 hours, then the items run one by one. Retry passes run on a fixed schedule, with a Monday 05:00 cut-off (D23). The $8 run and $3 deep-dive cost ceilings are checked before every model call (D30). The D29 improvement loop has fixed rounds and a fixed cost, and runs in development only.

**Added:**
- **Wall-clock limit per task:** ECS has no maximum runtime, so the CLI enforces one: 3 hours for the weekly run and 45 minutes for a deep dive. At the limit, the task records `failed` with the reason and exits. Completed stages stay resumable (D7).
- **Heartbeat:** a running task updates `heartbeat_at` on its episode row every 5 minutes. A heartbeat older than 15 minutes means the task is dead. Retry passes and the cut-off treat it as failed and resume from the last completed stage. A retry pass skips a run whose heartbeat is fresh, so it never overlaps a slow main run.
- **Task-stopped rule:** an EventBridge rule on ECS "task stopped" events marks the episode or request `failed` if it is still in a running state, and raises the CloudWatch alarm (D24, P3 exemption).
- **Agent tool loops:** the reader's tool loop (D7) stops after 8 tool turns, and each paper has a token cap. Hitting either means the note is quarantined, not retried in a loop.
- **HTTP timeouts:** every outbound call (arXiv, Anthropic, S3) has a request timeout, so a silent connection can't hang a stage.
- **Single writer on `pool.sqlite`:** the run takes a lock object in S3 with a lease (written only if it doesn't exist, with an expiry time). It uploads the pool only if the file is unchanged since download (ETag check), and releases the lock at the end. An expired lease can be taken over by the next run.
- **Idempotent starts:** the episode row is created only if it doesn't already exist, so a scheduler firing twice starts one run.
- **Abandoned requests:** the weekly run marks requests still in `awaiting_selection` after 7 days as `expired`, matching the candidates' TTL.

**Not adopted for the MVP:** an AWS Budgets action that stops tasks at the monthly limit. The per-run ceilings and the budget email are enough at this scale. Revisit if a run ever overspends.

**Where status is visible:** DynamoDB console item explorer (episode, `RUN#`, `QUAR#` and request items), ECS console (task state and stop reason), CloudWatch Logs and alarms, and later the app (D24).

---

## D34. Scheduled incremental rescore of the paper pool

**Status:** Decided (2026-12-06, Ryan). The interval is **open**, to be tuned during testing and UAT.

**Choice:** a scheduled job rescores only the delta: pool rows whose `profile_version` or `prompt_version` differs from the current one, or whose score is missing. Rows that are already current are not touched.
- Selection: `SELECT ... FROM pool WHERE profile_version <> :current_profile OR prompt_version <> :current_prompt OR alignment IS NULL`, the same idea as an incremental (delta) load.
- If nothing changed, it makes no model calls and costs $0. After a profile change, cost is about $1 to $2 through the Batch API, with its own $3 cap, outside the $8 weekly ceiling (D30).
- **Interval is a config setting**, `rescore.interval_days` in `config/selection.yaml`, not hard-coded. During testing it is 7, so profile and prompt changes show up in the next week's ranking. The target interval is set from testing: monthly, in the same cycle as the profile proposal (D15), is the leading candidate.
- **On demand:** the same `rescore` command can be run by hand at any time, for testing or when a change should apply sooner.
- It is a writer of `pool.sqlite`, so it takes the same lock as the weekly run (D33) and never runs at the same time.

**Rejected:** a full monthly rescore. It would cost $1 to $2 for unchanged answers, and model noise could reshuffle rankings for no reason. Automatic rescore on the next weekly run, which spends on the episode's run. Never rescoring, which leaves up to three months of mixed scores.

**Trade-off accepted:** after a profile change, ranking can use stale scores for up to one interval unless rescored by hand. Acceptable within the 91-day window.

---

## D35. Rules for applying the reader's field checklists

**Status:** Decided (2026-12-07, Ryan), from the agentic checklist review (grounding agents, independent critic, 8-paper probe; review page and reports in project files `checklist-review/`).

- **Gating vs signal:** every checklist item carries a role. A `not_met` on a **gating** item can support rating a claim `overclaimed`. A **signal** item (for example code released, blinding, preregistration, compute reported) can only lower a claim to `partially_supported` or lower confidence. A new validation rule enforces this: `overclaimed` needs a flagged overreach check or a `not_met` on a gating item.
- **Silence is not failure:** the reader sees about a quarter of a paper (D28). `not_met` requires a note quoting the failure, or a quoted fact that makes it evident, and V1 checks that quote. If the text given says nothing, the item is `unclear`. Calibration reports the `unclear` rate per item, not only the claim-level `cannot_assess` rate.
- **No double counting:** field items that repeat a core overreach check are removed, and their field-specific examples move into the guidance for that core check.
- **Paper-level fail (completes D26):** a paper "fails the checklist" when a headline claim is rated `overclaimed`. It is not a count of `not_met` items.

---

## Open

