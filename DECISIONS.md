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

## Open

- **Q1 Runtime host:** narrowed by P2 to AWS, GCP or Azure. Choice pending; the main deciding input is which cloud has the most professional relevance for Ryan.
- **TTS provider:** provisional proposal is a pluggable TTS interface, Kokoro as default (CPU, Apache 2.0), final choice after a listening bake-off. Pending Ryan's confirmation.
- **Issue A (raised by Claude):** extend the critic to audit single-paper explainers, not only the ML synthesis. Pending.
- **Issue B (raised by Claude):** restrict synthesis to relationships among the selected papers; no field-level trend claims; "no shared theme" is a normal output. Pending.
