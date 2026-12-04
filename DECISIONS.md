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

## Open

- **Q1 Runtime host:** open. P1 requires a hosted container; the specific host is not chosen. Candidates discussed: GitHub Actions running the image, Google Cloud Run Jobs, AWS Fargate, a small VPS. GCP was used only as a worked cost example, not as a requirement.
- **TTS provider:** provisional proposal is a pluggable TTS interface, Kokoro as default (CPU, Apache 2.0), final choice after a listening bake-off. Pending Ryan's confirmation.
- **Issue A (raised by Claude):** extend the critic to audit single-paper explainers, not only the ML synthesis. Pending.
- **Issue B (raised by Claude):** restrict synthesis to relationships among the selected papers; no field-level trend claims; "no shared theme" is a normal output. Pending.
