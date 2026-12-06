# AWS Personal Platform: Handover

Handover from the Research Podcast AI design session to a new Claude Code session that will build Ryan's personal AWS foundation in its own repository.

**Owner:** Ryan Burke
**Source repo:** `ryanwgp/researchpodcast_ai` (see `DECISIONS.md`, entries P1, P2, D1, D2)
**Platform repo:** `ryanwgp/awsmain` (private; copy of this brief lives there as `HANDOVER.md`)
**Status:** Scope and principles agreed. Nothing built yet. No AWS account structure exists yet unless Ryan says otherwise.

---

## 0. How to work with Ryan (read this first)

Ryan wants to **learn AWS through this build**, not just end up with working infrastructure. His work involves deploying into client cloud environments, so understanding the "why" matters as much as the result. He is familiar with small-scale GCP environments from work; use GCP analogies where they help, and point out where AWS differs.

Working rules for this session:

1. **Explain before doing.** Before each step, say what it is, why it exists, what the AWS concept is (account, OU, SCP, permission set, role, trust policy, etc.), and what would go wrong without it. Keep explanations short and concrete; skip generic cloud basics.
2. **Ryan does the manual parts himself, even where Claude Code could do them.** Mark each step as one of:
   - **[Ryan, console]**: Ryan clicks through the AWS console. Claude gives the steps and explains what each screen is doing.
   - **[Ryan, CLI]**: Ryan runs commands (in AWS CloudShell, see section 4). Claude gives the commands and explains each flag.
   - **[Claude drafts, Ryan reviews]**: Claude writes Terraform or policy, then walks Ryan through it line by line before anything is applied.
   - **[CI]**: applied by the pipeline after Ryan approves a plan.
   Default to giving Ryan the hands-on version for anything he is likely to meet at a client (IAM, SCPs, trust policies, Terraform plans). Automate the repetitive parts.
3. **Checkpoints.** At the end of each phase, ask Ryan two or three short questions to check understanding (for example "why does the deploy role trust GitHub's OIDC provider instead of using an access key?"). If an answer is off, explain again; don't move on silently.
4. **Show the real thing.** After a change, show Ryan where to see it in the console and what it looks like (Organizations tree, IAM role trust policy, Budgets page, CloudTrail event).
5. **Keep a learning log.** Maintain `docs/LEARNING.md` in the repo: one short entry per concept learned, in Ryan's terms, with a link to the relevant AWS docs page. Also keep `DECISIONS.md` in this repo with the same format as the podcast repo (choice, reasoning, trade-off).
6. **Push back.** If Ryan proposes something that is costly, insecure or over-built, say so directly and explain why. Do not add enterprise components he does not need yet.

### Safety rules for the agent

- Never ask for, hold or use **root user credentials**. Root is used only by Ryan, in the console, for the few bootstrap steps that require it.
- **No long-lived IAM access keys** anywhere. Humans use IAM Identity Center; CI uses GitHub OIDC with short-lived role credentials.
- Claude does **not** run `terraform apply` against Ryan's accounts. Changes go: Claude drafts, Ryan reviews, `plan` in a pull request, apply via CI after Ryan approves (or by Ryan himself during bootstrap).
- Anything that creates an always-on billed resource needs Ryan's explicit OK, with the monthly cost stated.
- Never put secrets in the repo, commit messages, or Terraform state outputs that are printed.

---

## 1. Purpose

A small, reusable AWS foundation for Ryan's personal projects. First consumer: the Research Podcast AI pipeline (weekly paper-to-podcast pipeline running as containerized jobs). Later projects should be able to get a new workload account and deploy into it by reusing the same modules.

It is a **shared platform, not a shared container**: every project has its own container images, jobs and workload account. Projects share the foundation underneath.

## 2. Principles inherited from the podcast repo

- **P1, no local runtime dependency:** the production path never depends on Ryan's own machines. Bootstrap steps can run in AWS CloudShell (browser-based, no local install), which keeps even the one-off work off his laptop.
- **P2, reusable platform and learning vehicle:** mainstream cloud for transferable skills; infrastructure as code from the start; spending guardrails built in.
- **D1, AWS:** Organizations with a management account plus workload accounts; Fargate (CPU) for workloads; no NAT gateways or other always-on networking; Budgets from day one; GPU deferred.
- **D2, separate repo:** this repo owns the foundation. Project repos consume a small set of outputs.
- **Build only what the first project needs.** Extract more shared pieces when a second project actually arrives.

## 3. Scope

### In scope (shared foundation)

| Area | What | Notes |
|---|---|---|
| Organization | AWS Organizations, management account, OU structure (suggest `Workloads` and `Sandbox`, nothing more yet) | Management account holds no workloads |
| Root protection | MFA on root of every account; root not used day to day | Ryan does this himself |
| Identity | IAM Identity Center: Ryan's user, MFA, permission sets (`AdministratorAccess`, `ReadOnlyAccess`, maybe `Billing`) assigned per account | Replaces IAM users entirely |
| Guardrails (SCPs) | Region allowlist; deny leaving the organization; deny root actions in member accounts; deny creating NAT gateways; deny GPU and very large instance types (lift deliberately if TTS needs GPU) | Explain each SCP before applying; test one deliberately to show a denial |
| Cost controls | Organization-wide budget with email alerts (for example at 50%, 80%, 100% of a monthly limit Ryan picks); Cost Anomaly Detection; cost allocation tags activated | Consider a budget action that applies a deny policy at 100% as a hard stop |
| Audit | One organization CloudTrail trail to an S3 bucket | First management-events trail is free; S3 storage is cents |
| Terraform state | S3 bucket with versioning, encryption and S3-native state locking | Decide which account holds it (open question 1) |
| Account creation | A repeatable way (Terraform) to create a new workload account under `Workloads` with Ryan's access assigned | First use: `podcast` workload account |
| CI access | Pattern for GitHub Actions to deploy into a workload account: GitHub OIDC identity provider plus a deploy role scoped to one repo and branch/environment | Module, instantiated per workload account |
| Reusable modules | `vpc-public-no-nat`, `scheduled-fargate-job`, `on-demand-trigger` (shape decided in the podcast repo), `project-budget`, `github-oidc-deploy-role` | Only build a module when the podcast repo needs it |
| Conventions | Naming, tagging (`project`, `env`, `owner`, `managed-by`), region choice | Tags drive per-project cost reporting |

### Out of scope (for now)

- Control Tower, AWS Config, Security Hub, GuardDuty org-wide (paid; can be a later learning exercise). Mention what they do and when a client would use them.
- Transit gateways, shared VPCs, VPC endpoints, NAT gateways, load balancers.
- Anything specific to the podcast pipeline beyond its workload account and the modules it consumes (ECS cluster, task definitions, S3 buckets for audio and notes, secrets, the trigger endpoint): those live in the podcast repo.
- GPU infrastructure. Revisit only if the podcast TTS bake-off shows a GPU model is needed.

## 4. Suggested build sequence

Each phase ends with a learning checkpoint and an update to `docs/LEARNING.md` and `DECISIONS.md`.

**Phase 0: Repo and tooling decisions [Claude drafts, Ryan decides]**
- Terraform vs OpenTofu (recommendation: either; Terraform is more common in client environments, OpenTofu is the open-source fork. Explain the difference and let Ryan pick).
- Home region and allowed regions.
- Where the state bucket lives (open question 1).
- Repo layout, for example:
  ```
  bootstrap/        one-off: state bucket, org, Identity Center wiring
  org/              OUs, SCPs, org trail, org budgets
  accounts/         workload account definitions (one file per account)
  modules/          reusable modules consumed by project repos
  docs/LEARNING.md
  DECISIONS.md
  CLAUDE.md
  ```

**Phase 1: Bootstrap [mostly Ryan, console and CloudShell]**
1. [Ryan, console] Secure the root user of the (new or existing) management account: MFA, strong password, alternate contacts, confirm billing email. Explain why root is special and why it should then sit unused.
2. [Ryan, console] Create the organization. Enable IAM Identity Center. Create Ryan's Identity Center user with MFA. Sign in through the access portal from now on.
3. [Ryan, console] Enable billing access for IAM/Identity Center, set a first simple budget alert by hand (so there is a safety net before any Terraform exists).
4. [Ryan, CLI in CloudShell] Create the Terraform state bucket with a small bootstrap Terraform config (local state for this one step, then migrated into the bucket). Explain the chicken-and-egg problem this solves.

**Phase 2: Organization guardrails [Claude drafts, Ryan reviews and applies]**
- OUs, SCPs, org CloudTrail trail, organization budget and anomaly detection, cost allocation tags.
- Deliberately trigger one SCP denial (for example try to create a NAT gateway in a sandbox account) so Ryan sees what a guardrail looks like from the inside. This is very common in client environments.

**Phase 3: First workload account [Claude drafts, Ryan reviews and applies]**
- Create the `podcast` account under `Workloads` via Terraform. Assign Ryan's permission sets.
- Explain cross-account access: how Identity Center, the `OrganizationAccountAccessRole`, and assumed roles relate.

**Phase 4: CI deploy path [Claude drafts, Ryan reviews; then CI]**
- GitHub OIDC provider and a deploy role in the `podcast` account, trusted only for `ryanwgp/researchpodcast_ai` on protected branches/environments.
- GitHub Actions workflow in this repo: `plan` on pull request, `apply` on merge with a required manual approval (GitHub environment protection).
- From here on, all platform changes go through pull requests.

**Phase 5: Modules for the podcast repo [Claude drafts, Ryan reviews]**
- `vpc-public-no-nat`, `scheduled-fargate-job`, `project-budget` first. `on-demand-trigger` once the podcast repo has settled the trigger design.
- Versioned via git tags; the podcast repo pins a version.

## 5. Interface to project repos

The platform publishes, and project repos consume, only:

- Workload account ID
- Deploy role ARN for GitHub OIDC
- State backend details (bucket, key prefix per project)
- Module sources and versions
- Home region, required tags

Publish these as Terraform outputs (and optionally SSM parameters in the workload account). Project repos must not reach into platform internals.

## 6. Cost expectations

Target: **near $0 per month** for the foundation itself. Organizations, Identity Center, SCPs, IAM, the first CloudTrail management trail, and the first two AWS Budgets are free. S3 for state and the trail costs cents.

Known traps to avoid (call these out to Ryan when relevant, since they also matter in client work):
- NAT gateway: roughly $30+/month each, always on.
- Load balancers: roughly $16+/month each, always on.
- VPC interface endpoints: billed per hour per AZ.
- Public IPv4 addresses: billed per hour; fine for short-lived tasks, not for idle resources.
- Forgotten GPU or large instances.
- AWS Config / Security Hub / GuardDuty enabled org-wide.

Verify current prices before stating them; these figures are rough.

## 7. Open questions for this session

1. **State bucket location:** management account (simplest; small deviation from "management account holds nothing") vs a dedicated `shared-services` account (cleaner, one more account). Explain the trade-off; Ryan decides.
2. **Terraform or OpenTofu.**
3. **Home region** and allowed-region list.
4. **Monthly budget limit** and whether to use a hard-stop budget action.
5. **Existing AWS account?** If Ryan already has a personal AWS account with resources, decide whether it becomes the management account (only if it is clean) or a member account.
6. **Sandbox account** for experiments now, or later.

## 8. Definition of done (first milestone)

- Organization with management account and `podcast` workload account; root secured on both.
- Ryan signs in only through Identity Center with MFA.
- SCPs active, one denial demonstrated.
- Budgets and anomaly detection alerting to Ryan's email.
- Terraform state in S3 with locking; all foundation resources in code.
- GitHub Actions can plan and apply to the `podcast` account via OIDC, with manual approval.
- `vpc-public-no-nat`, `scheduled-fargate-job` and `project-budget` modules available at a tagged version.
- `docs/LEARNING.md` has an entry for each concept covered; `DECISIONS.md` records each choice.

---

## Starter prompt for the new session

Paste this as the first message in a Claude Code session on the new `aws-platform` repo, after copying this file into the repo as `HANDOVER.md`:

> Read HANDOVER.md first. It is the handover for building my personal AWS foundation, which will host my Research Podcast AI pipeline and later personal projects.
>
> I want to learn AWS through this build, so follow section 0 strictly: explain each concept before acting, give me the hands-on console and CLI steps for anything I'd meet in client environments even if you could do it yourself, check my understanding at the end of each phase, and keep docs/LEARNING.md and DECISIONS.md up to date.
>
> Start by summarizing back the scope and first milestone in a few bullets so I can correct anything. Then take the open questions in section 7 one at a time, with your recommendation and the trade-off for each, and let me decide. Don't create or change anything in AWS until we've agreed Phase 0. Push back on my ideas when they're weak.
