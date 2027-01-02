# DreamCo Master Consolidation — 2026-12-03

**Purpose:** consolidate the active Buddy/DreamCo instructions, decisions, repository state, unfinished work, dependencies, and acceptance gates into one durable handoff. This is a point-in-time audit, not a declaration of completion.

## Authority and operating rules

- Canonical repository: `DreamCo-Technologies/Dreamcobots`.
- Buddy OS is the orchestration and execution layer; Dream Brain is the memory/knowledge layer.
- Preserve the 65 divisions and the user's current target of 65 independently trained 54M division models. Do not silently replace this with a shared-backbone/adapter plan.
- Initial desired parallel training capacity: 20 jobs. A configured matrix is not proof that 20 real training jobs ran.
- Preserve original DreamCo Bootcamp work and the Google learning contribution track.
- The current curriculum taxonomy, lesson structure, assessments, and infrastructure must be DreamCo-owned and original. Do not make Hugging Face or freeCodeCamp categories, taxonomies, or services mandatory curriculum dependencies. External resources may only be optional, separately rights-reviewed references where permitted; they do not define DreamCo's taxonomy.
- Map O*NET occupational/job/task data into DreamCo's own taxonomy; O*NET is source data, not the taxonomy owner.
- Proprietary ownership is the default for DreamCo-authored Buddy, Bootcamp, software, model artifacts, datasets, books, and inventions. Third-party licenses and attribution obligations remain binding.
- Keep all 65 divisions, the 300-capability target from the latest discussion, and the 14 specialist repositories as distinct governed workstreams. Reuse shared infrastructure rather than duplicating orchestrators.
- The owner manually reviews and merges PRs. Do not bypass branch protections, merge gates, protected environments, or human approvals.
- No force-pushes, destructive cleanup, secret exposure, fabricated results, placeholder evidence, or unsupported claims of mastery, model training, certification, or production readiness.
- Keep GitHub Pages as the owner-facing progress surface. Pages must report evidence and blockers truthfully; a static page or generated plan is not a live runtime.
- Avoid Cloudflare as a dependency or blocker. Do not assume Cloudflare access or configuration.
- Keep offline CPU-only tests in CI where feasible. Training, external spend, production writes, model downloads, and deployment remain behind their explicit authorization and resource gates.

## Live repository snapshot

Audited 2026-12-03 at approximately 01:54 Central.

| Measure | Observed state |
|---|---|
| Main branch | `88ab803072bd0865375f233d263a12fb8c9ea46c` |
| Repository tree | 7,245 paths; recursive tree response was not truncated |
| Open pull requests | 54 |
| Open issues | 577 |
| GitHub Pages | Enabled in repository settings |
| Root `LICENSE` | Present |
| Root `NOTICE` | Present |
| Latest main commits | Include merges #19043, #19040, #19039, #19038, #19036 and other Bootcamp/quality work |
| Master status paths requested previously | `docs/MASTER_BUILD_STATUS.md` and command-center/data/master-build-status.json (planned — not in the repository yet) were not found on main at audit time |

The repository has substantial existing infrastructure: 65-division training and benchmark workflows, Bootcamp workflows, tokenizer training, model-foundry workflows, production-readiness checks, Pages generation, and a large workflow inventory. Presence of a workflow or registry does not prove its job has executed successfully.

## Material current-state findings

### Training and benchmark truth

1. `.github/workflows/buddy-65-masterbot-training.yml` validates the 65-division registry and generates plan-only lane artifacts. Its own assertions explicitly require `PLAN_ONLY_NOT_EXECUTED`, `NOT_CERTIFIED`, no training data, no weight updates, no holdout evaluation, and no mastery certificate. This is planning evidence, not 65 trained models.
2. `.github/workflows/benchmark-65-orchestrator.yml` currently writes per-division records with status `scheduled` and evidence `not-yet-measured`. This is a queue placeholder, not a benchmark execution or mastery result.
3. `.github/workflows/dreamco-division-training-execution.yml` is a manually dispatched, ticketed workflow targeting a protected self-hosted GPU runner and the `dreamco-training` environment. The existence of this workflow does not prove that a runner, approval, ticket, or successful training run is available.
4. `.github/workflows/foundry-ticketed-weight-training.yml` requires a protected `foundry-training-approval` environment, pinned preparation artifacts, signed provenance, and a GPU worker. Verify environment reviewers, secrets, runner health, and successful evidence before execution.
5. `.github/workflows/buddy-authorized-tokenizer-training.yml` distinguishes tokenizer training from model-weight training. Tokenizer evidence must never be reported as model-weight training.
6. Training acceptance for each of the 65 independent 54M models requires: approved DreamCo-owned or commercially authorized data; immutable train/validation/holdout split; exact model recipe and parameter-count measurement; real compute/run ID; tokenizer and checkpoint hashes; resumable state; optimizer/step/loss records; independent held-out evaluation; regression/safety evaluation; model card and lineage; rollback; and promotion approval.
7. The 20-job parallel target must be enforced as a bounded concurrency limit after capacity and cost checks. Do not create 65 simultaneous heavyweight jobs.

### Pages and deployment isolation

- `.github/workflows/deploy-buddy-pages.yml` has push triggers for `main` and two explicitly named branches; arbitrary review branches do not match those push filters. `.github/workflows/pages.yml` is manual-dispatch only and calls the deployment workflow.
- This makes the consolidation branch below outside the listed automatic Pages push triggers. Still inspect workflow changes and production environments before any future branch or workflow edits.
- Pages is enabled, but current deployment freshness, live URL content, generated-data accuracy, and all interactive routes were not certified by this audit.
- The existing Actions monitor PR #19031 is open and mergeable according to the GitHub PR API. It is not yet part of main.
- The requested master status JSON and Markdown were absent on main. Reuse the existing canonical generators and readiness data rather than inventing a second source of truth.

### Open PR reconciliation priorities

The repository currently has 54 open PRs. The following are high-priority cross-workstream items observed at audit time:

| PR | Scope | Observed state |
|---|---|---|
| #19031 | Live Actions run/job monitor on Pages | Open; API reported mergeable |
| #19005 | Full-weight 54M training for 65 divisions | Open; API reported not mergeable |
| #19003 | Native scratch training and holdout inference | Open; API reported not mergeable |
| #18997 | Isolated network-disabled capability execution | Open; API reported mergeable |
| #18996 | Repository implementation quality gate | Open; API reported mergeable |
| #18995 | 65-lane benchmark evidence integration | Open; API reported mergeable |
| #18994 | 65 independent offline 54M model recipes | Open; API reported not mergeable |
| #18951 | Shared runtime and non-overwriting 65-division bootstrapper | Open; API reported not mergeable |
| #18948 | Golden Division Blueprint audit gate | Open; API reported not mergeable |
| #18943 | PR Sentinel and controlled branch healer | Open; API reported not mergeable |
| #18938 | Fail-closed universal model-family router | Open; API reported not mergeable |
| #18937 | Frontier v2 curriculum contracts and specialist registry | Open; API reported not mergeable |
| #18917 | Global programming-language Bootcamp | Open; API reported not mergeable |
| #18887 | GPU scheduling, QLoRA and distillation control plane | Open; API reported not mergeable |
| #19044 | Async chatbot runtime engineering handbook | Open; API reported mergeable |

“Not mergeable” is the GitHub API snapshot and must be followed by inspection of mergeability details, branch divergence, required checks, and review state; do not infer the cause from this field alone. Do not merge any PR solely because it appears in this list.

### Recent merge reconciliation

Recent main commits include #19043 (model-foundry Pages tracking), #19040 and #19038 (freeCodeCamp-related ingestion/curriculum work), #19039 (Google GCAP learning track), and #19036 (sensory/animal-language planning). Because the owner's latest taxonomy instruction excludes Hugging Face/freeCodeCamp categories and mandatory dependencies, review the merged freeCodeCamp changes and isolate optional reference/provenance ingestion from the canonical DreamCo taxonomy and curriculum. Preserve the original Bootcamp and Google work; do not discard them. Reconcile any conflict with the latest owner direction through a tested PR, not an unreviewed destructive edit.

## Consolidated execution order

### Gate 0 — establish one current inventory
- Capture all 14 specialist repositories, their manifests, lifecycle states, owners, open PRs, issues, workflows, and evidence.
- Reconcile the 65-division registry against the 300-capability taxonomy and O*NET job/task catalog.
- Inventory current model/tokenizer recipes, actual checkpoints, run manifests, training authorization, runner availability, and held-out evaluations.
- Inventory Bootcamp source lessons, original DreamCo lessons, Google track, assessment rubrics, and rights/provenance.
- Inventory Pages routes, generated datasets, Actions monitors, and production deployments.
- Use live main and live GitHub state as truth; archive superseded conversation plans rather than treating them as current implementation.

### Gate 1 — taxonomy, curriculum, and rights
- Make DreamCo taxonomy canonical and independent of external category structures.
- Preserve the 65 divisions and 300 capabilities, with stable IDs, owners, prerequisites, job/task mappings, lesson mappings, and benchmark mappings.
- Keep O*NET as a source of occupational/job/task facts mapped into DreamCo-owned categories.
- Keep the Google learning contribution as a separately identified source/track; author original DreamCo explanations, labs, assessments, and materials.
- Enforce source permissions, license/terms, consent, provenance, attribution, privacy, split isolation, and withdrawal handling.
- Do not label public access as commercial training permission.

### Gate 2 — executable Bootcamp and Buddy learning
- Connect lesson, lab, assessment, scoring, remediation, spaced repetition, and certification to executable tests.
- Distinguish reading/studying, retrieval, prompt/workflow improvements, tokenizer training, adapter training, and full model-weight training.
- Record source and experiment lineage; do not train on private chats or customer data without explicit documented authorization.
- Run offline CPU tests in CI; external services and paid providers must have isolated optional integration tests.

### Gate 3 — Model Foundry and 65 independent 54M models
- Validate every model recipe against measured parameter count and architecture.
- Validate tokenizer and model data rights and immutable train/validation/holdout splits.
- Verify self-hosted compute, runner labels, environment approvals, cost budgets, checkpoint storage, resumability, and failure recovery.
- Start no more than 20 approved concurrent training jobs.
- Train, evaluate, and record each of the 65 models independently. Do not substitute a plan artifact, tokenizer artifact, synthetic CI smoke run, or one shared model for 65 independent model checkpoints.
- Require independent held-out evaluation and promotion gates before claiming capability or mastery.

### Gate 4 — shared runtime and specialist repository integration
- Preserve 14 independent specialist repositories; use shared BuddyEnvelope/HMAC/evidence contracts and a single orchestration boundary.
- Validate discovered → configured → connected → authorized → healthy → sandbox-verified → production-verified lifecycle transitions.
- Test each real integration with explicit permissions, health checks, timeout/retry behavior, tenant isolation, audit evidence, and rollback.
- Do not mark integrations healthy because a manifest exists.

### Gate 5 — CI, Actions, and Pages
- Inspect failing Actions run/job logs and artifacts before patching.
- Repair root causes; add regression tests; do not weaken gates or suppress errors.
- Consolidate duplicate scheduled workflows only after equivalent coverage is demonstrated.
- Integrate one authoritative machine-readable progress ledger with the existing Pages generators and live Actions monitor.
- Validate links, routes, buttons, data freshness, deployment provenance, and live output.
- Separate plan, implemented, tested, sandbox-verified, integration-verified, live-verified, and production-ready states.

### Gate 6 — production certification
- Run focused tests, then subsystem suites, then the broad repository verification documented in `AGENTS.md`.
- Require CI on the exact PR head, security/dependency checks, evidence artifacts, independent review, protected deployment, and post-deploy smoke tests.
- A PR being open, mergeable, or green on selected checks is not equivalent to production readiness.
- Keep residual blockers and user-required actions visible.

## Required status vocabulary

Use only evidence-backed states:
- `DISCOVERED`
- `SPECIFIED`
- `IMPLEMENTED`
- `UNIT_TESTED`
- `REPOSITORY_TESTED`
- `SANDBOX_VERIFIED`
- `INTEGRATION_VERIFIED`
- `LIVE_VERIFIED`
- `PRODUCTION_VERIFIED`
- `BLOCKED`

A workflow plan, catalog entry, mock, or placeholder artifact cannot advance a capability to an execution or production state.

## Audit limitations

- This is a point-in-time repository and conversation consolidation, not proof that every historical chat transcript or every external project folder has been fully ingested.
- The current GitHub tree and PR list were inspected; this document does not claim all 54 open PRs, 577 issues, all 14 specialist repositories, all model runs, or all Pages routes have been individually reviewed and repaired.
- No model training, model-weight update, external paid compute, production deployment, or protected-environment action was executed as part of this audit.
- No mastery, frontier-level performance, AGI, or production certification is claimed.

## Immediate next actions

1. Reconcile PRs #19005, #19003, #18994, #18995, #18996, #18997, #19031, and the merged #19038/#19040/#19039 changes against the latest taxonomy and training requirements.
2. Inspect actual workflow failures and protected environment/runner availability before scheduling real model training.
3. Build the canonical machine-readable 65-division / 300-capability / O*NET mapping from existing source registries and connect it to Pages.
4. Make Bootcamp lesson and assessment execution evidence visible in the same ledger.
5. Repair the 65-lane benchmark workflow so it executes real benchmark tasks or reports explicitly that no runner/evidence is available.
6. Run the repository's canonical verification commands and publish exact pass/fail results before presenting any change as ready.

## Organization repository inventory

The connected GitHub organization listing returned 19 repositories at audit time:

- `DreamCo-Technologies/Dreamcobots` (canonical)
- `DreamCo-Technologies/Ai-bots`
- `DreamCo-Technologies/Dreamco`
- `DreamCo-Technologies/demo-repository`
- `DreamCo-Technologies/DreamCo-Command-Center`
- `DreamCo-Technologies/dreamco-game-simulation`
- `DreamCo-Technologies/dreamco-rust-runtime`
- `DreamCo-Technologies/dreamco-cpp-inference`
- `DreamCo-Technologies/dreamco-c-embedded`
- `DreamCo-Technologies/dreamco-swift-platform`
- `DreamCo-Technologies/dreamco-kotlin-android`
- `DreamCo-Technologies/dreamco-go-cloud`
- `DreamCo-Technologies/dreamco-data-science`
- `DreamCo-Technologies/dreamco-robotics`
- `DreamCo-Technologies/dreamco-gpu-compute`
- `DreamCo-Technologies/dreamco-devops-infrastructure`
- `DreamCo-Technologies/dreamco-security-engineering`
- `DreamCo-Technologies/dreamco-industrial-automation`
- `DreamCo-Technologies/dreamco-language-labs`

The 14 previously named assistant-specialist repositories (`dreamco-buddy-core`, `dreamco-onet-classifier`, `dreamco-curriculum-forge`, `dreamco-fcc-delta-sync`, `dreamco-reverse-architect`, `dreamco-data-foundry`, `dreamco-model-foundry`, `dreamco-division-evaluator`, `dreamco-edge-runner`, `dreamco-repo-sentinel`, `dreamco-ci-autofixer`, `dreamco-pr-auditor`, `dreamco-sandbox-executor`, and `dreamco-portal-gateway`) were not found under those exact names in the organization repository listing or exact-name repository searches at audit time. Do not claim these 14 repositories are deployed or operational. Determine whether their responsibilities should be implemented within the actual repositories above, or whether separate repositories need to be created through an explicitly reviewed organization plan.

The organization listing confirms 19 repositories are visible to the connected GitHub account; it does not establish that every repo has been deeply audited, is active, or is production-ready.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_dreamco_repository_master_map.py](tools/generate_dreamco_repository_master_map.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
