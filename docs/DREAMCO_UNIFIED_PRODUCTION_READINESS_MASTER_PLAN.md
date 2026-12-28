# DreamCo unified production-readiness master plan

> **ARCHITECTURE UPDATE — APR-021, 2026-12-21.** The MasterBot topology is owner-approved at 54,342,144 formula parameters. The 55 Domain Models retain a separate 45,038,208 target pending topology approval. `config/model-architecture-decision.json` remains authoritative; optimizer execution remains blocked. The legacy APR-020 topology is a test fixture only and is not a production recipe. See `docs/architecture/CANONICAL_120_MODEL_FLEET_FAMILY_ARCHITECTURES.md`.


**Status:** Coordinated implementation plan; not a production certification  
**Plan date:** 2026-12-07  
**Primary source of truth:** `DreamCo-Technologies/Dreamcobots`  
**Change control:** User reviews and merges every PR. No direct writes to `main`.

## 1. Purpose and delivery rule

This plan consolidates the approved DreamCo direction into one dependency-ordered program. It is intended to prevent duplicate implementations, contradictory model contracts, unverified integrations, and PRs that cannot be merged or safely released.

A requirement is complete only when it has:
1. an explicit approval/source reference and a named canonical owner;
2. an implementation linked to its contract and dependent repositories;
3. automated tests appropriate to the risk, including negative/fail-closed tests;
4. exact-head CI evidence and review resolution;
5. repository, sandbox, integration, and live verification where applicable;
6. rollback/recovery instructions and an evidence record.

A plan, registry row, successful workflow name, mock, generated checkpoint, or checksum alone is not proof of a live capability or training. The lifecycle is **Catalogued → Designed → Implemented → Repository-tested → Sandbox-tested → Integration-tested → Live-verified → Production-ready**. Status may not skip stages.

## 2. Scope and repository boundaries

The current authenticated organization inventory contains 19 repositories. The full path inventory in this PR covers 2,149 Markdown/MDX/text paths across those default branches; it is a path-level baseline, not a semantic review of every source file, workflow, branch, conversation, or inaccessible resource.

| Repository | Program responsibility / planned role |
|---|---|
| `Dreamcobots` | Canonical Buddy OS, Dream Brain, registries, Bootcamp, model-foundry, media contracts, policy, orchestration and CI control plane |
| `DreamCo-Command-Center` | Customer/operator Command Center, Studio UI, authenticated API, durable operational data and evidence views |
| `Ai-bots` | Existing bot catalogue/legacy integrations; inventory and migrate only where evidence supports it |
| `Dreamco` | Existing product/company surface; reconcile ownership with Dreamcobots and Command Center |
| `dreamco-rust-runtime` | Runtime job lifecycle, leases, envelopes, bounded execution and recovery |
| `dreamco-cpp-inference` | Native inference and model-manifest verification |
| `dreamco-c-embedded` | Embedded/edge safety contracts and runtime preflight |
| `dreamco-swift-platform` | Apple-platform runtime, device preflight and parity tests |
| `dreamco-kotlin-android` | Android client/runtime and signed task intake |
| `dreamco-go-cloud` | Cloud gateway and authenticated task intake |
| `dreamco-data-science` | Data profiling, schemas, evaluation and reproducibility |
| `dreamco-robotics` | Robotics planning, physical safety and hardware interlocks |
| `dreamco-gpu-compute` | Compute detection, scheduling, budget and signed-run preflight |
| `dreamco-devops-infrastructure` | Infrastructure manifests, deployment policy, observability and recovery |
| `dreamco-security-engineering` | Threat models, secrets, supply chain, privacy and security controls |
| `dreamco-industrial-automation` | Industrial process simulation and safety interlocks |
| `dreamco-language-labs` | Language/toolchain routing and execution evidence |
| `dreamco-game-simulation` | Deterministic simulation, replay and scenario evaluation |
| `demo-repository` | Private/demo surface; do not treat as a production dependency without an explicit decision |

The 14 specialist assistant roles (Buddy Core, O*NET Classifier, Curriculum Forge, FCC Delta Sync, Reverse Architect, Data Foundry, Model Foundry, Division Evaluator, Edge Runner, Repo Sentinel, CI Autofixer, PR Auditor, Sandbox Executor, Portal Gateway) are **capabilities/ownership roles**, not the same thing as the 14 language/domain repositories above. Their canonical repo placement and ownership must be resolved in the capability registry; do not create duplicate orchestrators or infer that a role is production-operational merely because a similarly named repository exists.

## 3. Canonical decisions and unresolved architecture

### Confirmed direction
- Dreamcobots is the primary source of truth; useful code in other repositories is integrated deliberately, not copied blindly.
- PR-based delivery; the user manually merges.
- Preserve historical work until classified; no destructive bulk cleanup.
- No fabricated test passes, training, provider connections, deployments, or readiness claims.
- Buddy is the user-facing planner/router; shared identity, policy, memory, task, evidence and telemetry contracts should be reused.
- Build an owned creator workflow from a natural-language brief through planning, approved assets, render, and provenance.
- Keep Cloudflare out of the critical path and do not add DigitalOcean Managed Agents as a dependency.

### Decisions that remain open
1. **Media implementation ownership:** reconcile existing planner, creator API, renderers and consent code across `media_studio/`, `buddy/media/`, `buddy/server/`, and the Command Center. Keep one canonical planner and one canonical policy/consent decision point.
2. **Production providers:** select providers only after data classification, rights, cost approval, availability, regional and fallback contracts are verified.

### Canonical model architecture — APR-020 population approved 2026-12-07; APR-021 MasterBot topology approved 2026-12-21
APR-020 established 120 independent model identities; APR-021 supersedes the former 45,038,208 MasterBot parameter target. The current family-specific contract is: 65 independent MasterBots target 54,342,144 formula parameters under APR-021; 55 independent Domain Models retain the separately registered 45,038,208 target pending separate topology approval. The shared-backbone-plus-adapters design cannot count toward either fleet. See `docs/architecture/CANONICAL_120_MODEL_FLEET_FAMILY_ARCHITECTURES.md`; preserve `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md` as historical evidence.

The 55 domain profiles are first-class training targets, not only a mapping layer. Each of the 55 domains and all 65 MasterBots—including shared-platform MasterBots 46–65—must own a separate full-weight model, tokenizer artifact, dataset lineage, training run, checkpoint, evaluation and release identity. Same-name and collaborator mappings never merge model identities. Shared training infrastructure and serving clusters are allowed; shared trainable weights are not.

The MasterBot acceptance target is exactly 54,342,144 measured trainable parameters, with independently verified 32,000/512/12/8/1,376 dimensions. The Domain Model target remains 45,038,208 with topology approval still pending. The old 384/19/8/1536/512 and 576/12/8/1394/268 recipes are historical, not approved production architectures. Neither family may train until runtime and artifact-specific prerequisites pass. This decision does not imply that any dataset is rights-cleared, any training has run, weights exist, compute is approved, or any model is production-ready.

## 4. Dependency-ordered workstreams

### WS-0 — Program inventory, approvals and traceability
**Owner:** Dreamcobots. **Current anchor:** PR #19185.

- Keep one canonical approval register and one Markdown-to-code traceability inventory; do not create parallel audits.
- Reconcile accessible prior conversations and repository decisions, attaching exact source references. Mark gaps as unknown; do not claim transcript-level completeness.
- Extend each requirement record with approval state, source, owner repository, canonical file/contract, dependent PRs, tests, evidence, risk, rollback and lifecycle stage.
- Reconcile existing PRs by exact head/base SHA, changed paths, overlap, review threads, required checks, dependencies and supersession. Close only proven duplicates; preserve history.
- Regenerate the existing Markdown gap audit from source rather than hand-editing generated output.

**Exit:** every in-scope requirement has a traceable owner and disposition; duplicate PRs are identified; unresolved approvals are visible.

### WS-1 — CI, repository health and change-control foundation
**Owners:** Dreamcobots and each affected repository.

- Establish a common PR contract: formatting/lint, type/build, unit/integration/security/dependency checks, artifact retention, exact-head status and actionable failure logs.
- Repair current mainline failures before stacking feature PRs; consolidate overlapping CI repairs rather than merging stale variants.
- Ensure workflow permissions are least-privilege, secrets are never printed, concurrency does not cancel unrelated required checks, and scheduled jobs cannot bypass approval gates.
- Add a repository matrix that reports per-repo status without converting unavailable checks into passes.
- Reconcile branch protection/rulesets, required status checks and release permissions; report actual GitHub configuration rather than assuming it.
- Pin/review actions and dependencies; remediate vulnerabilities with compatibility tests and lockfile updates.

**Exit:** clean baseline on current main, required checks are stable, and every open PR is tested against the current base.

### WS-2 — Identity, tenant isolation, Buddy conversations and task runtime
**Owners:** Dreamcobots; Rust runtime; Go gateway; Command Center.

- One authenticated principal/tenant identity contract across API, UI, background workers and provider adapters.
- PostgreSQL row-level isolation for conversations, messages, files, jobs and evidence; non-bypass runtime roles; migrations and rollback.
- Durable conversation turns, idempotent retries, replay protection, bounded retention, explicit failure/cancel states and audit events.
- Signed BuddyEnvelope/HMAC validation, capability scopes, expiry, nonce/replay controls, lease ownership, cancellation and recovery.
- Use one task/event schema and one source of truth for job status; UI must not infer success from queued or stale data.

**Exit:** cross-tenant negative tests pass against real PostgreSQL; restart/replay/concurrency tests pass; authenticated user identity is preserved end-to-end.

### WS-3 — Command Center and durable operational data
**Owner:** DreamCo-Command-Center, with Dreamcobots API contracts.

- Connect the actual Studio UI and operational pages to authenticated APIs and tenant-scoped durable storage.
- Build truthful dashboards for repositories, PRs, workflows, tasks, 65 lanes, media jobs, evidence and incidents; display last-updated/source/staleness and unavailable states.
- Define schema migrations, indexes, retention, encryption, access audit, backup schedule, point-in-time recovery and restore drills.
- Add export/import and recovery paths with integrity checks; avoid presenting seeded/demo fixtures as live production data.
- Validate cross-service identity mapping before exposing protected actions or customer media assets.
- Keep GitHub Pages/static views secondary and read-only unless explicitly authorized; they are not the operational database.

**Exit:** authenticated tenant isolation, durable write/read, backup restore proof, auditability, stale-data behavior and UI/API contract tests pass.

### WS-4 — Bootcamp, source rights and 65-lane learning
**Owner:** Dreamcobots; Data Science; GPU Compute; Model Foundry; Division Evaluator.

- Reconcile the 65 canonical lane IDs against the actual registry, source material, lesson catalog, evaluator and model recipes.
- Maintain a clean-room source manifest with provenance, license/terms, commercial-use decision, attribution, transformations, content hash, retrieval date and reviewer.
- Enforce the policy classes PUBLIC_DOMAIN, PERMISSIVE_COMMERCIAL, FACT_EXTRACTION_ONLY and BLOCKED. Unknown or conflicting rights block training.
- Keep train/validation/holdout disjoint by source/group; holdout is never used for training, tokenizer fitting, tuning or checkpoint selection.
- Freeze the model topology only after controlled comparisons on shared datasets, hardware and evaluation tasks.
- Each lane requires an independently identifiable run, approved dataset manifest, signed run ticket, reproducible config/seed, runtime tensor-count evidence, tokenizer/weights, checkpoint hashes, logs, resource/cost receipt, holdout results, safety regressions and release attestation.
- Keep training schedules (including the requested frequent rotation) as scheduling intent only; jobs must pause when data rights, signed compute authorization, budget, quota or runner capacity is missing.
- Do not count catalogues, lesson ingestion, checkpoint JSON, generated recipes or passing workflow contracts as learned weights.

**Exit:** all 65 registry entries have validated ownership and reproducible per-lane evidence; only lanes with real completed training and independent evaluation may be marked trained/verified.

### WS-5 — Media Studio and creator pipeline
**Owners:** Dreamcobots media services and DreamCo-Command-Center Studio.

- Extend the existing StoryboardPlanner; do not add a second planner.
- Connect the authenticated natural-language planning endpoint to the Buddy API host and Command Center Studio.
- Classify briefs before provider routing; default to private/restricted when classification is absent or uncertain. External providers cannot receive confidential/restricted content without an explicit policy allowance.
- Verify spend approvals against a canonical ledger (caller, tenant, provider, model, amount/budget, expiry and revocation); non-empty IDs are not approvals.
- Bind voice/avatar/face/character assets only from trusted server-side tenant context and CAP-11 grants bound to the exact asset hash, person, purpose, scope, commercial rights, expiry and revocation. Prompt text or a generic checkbox is never consent.
- Add original music/lyrics, voice generation, speech, sound design, scene generation, editing, captions, thumbnails and creator export through provider-neutral adapters with local/offline fallback where feasible.
- Produce MP4 only after the actual render completes and passes media validation. Provide a ZIP provenance package with output hashes, source/asset/model licenses, consent receipts, provider/model/version, prompt/transform lineage, attribution and generation timestamps.
- Describe certificates as provenance and rights evidence; never guarantee legal title or transfer of ownership.
- Test cancellation, retry, partial render, corrupt media, unsafe content, revoked consent, provider outage, rate limits and cost ceilings.

**Exit:** end-to-end customer flow produces a validated MP4 and verifiable provenance bundle using authenticated identity and rights-cleared assets; provider use and costs are evidenced.

### WS-6 — Specialist and cross-platform repositories
**Owners:** the 14 language/domain repositories plus the 14 specialist capability owners.

- Standardize manifests, BuddyEnvelope, HMAC, permissions, capability contracts, health lifecycle, telemetry and evidence schema.
- Each repo must implement its own domain capability and tests; shared boilerplate alone is not a functioning specialist.
- Add consumer/producer contract tests and integration fixtures against the canonical Buddy gateway.
- Swift/C/C++/Rust/Go/Kotlin implementations must declare parity level against the Python reference, supported targets, toolchain, model format and known gaps.
- Verify local compute/device detection and safe routing before any training/inference claim.
- Robotics and industrial/embedded operations require simulation, safety interlocks and explicit physical-action approval; no hardware writes in CI.
- Game simulation must provide deterministic replay and benchmark evidence, not only a demo.

**Exit:** every claimed capability is repository-tested and sandbox-tested; cross-repo integration and platform parity are evidenced; unimplemented roles remain accurately labelled.

### WS-7 — Business, marketplace and payments
**Owners:** Dreamcobots and Command Center; relevant finance/payment provider only after connection.

- Model customers, plans, subscriptions, entitlements, quotes, invoices, payment links, sales, refunds and audit events with tenant isolation.
- Separate product entitlements from provider credentials and model access.
- Payment/refund/contact/publishing actions require scoped approvals and idempotency; no stored raw card data.
- Marketplace listings must show actual capability stage, supported integrations, data rights, usage limits, pricing and evidence.
- Keep free/pro/enterprise/elite pricing as proposed until cost and margin analysis validates it.

**Exit:** sandbox payment lifecycle, reconciliation, refund authorization, billing webhooks, idempotency and security tests pass before live payment activation.

### WS-8 — Security, privacy, resilience and release operations
**Owners:** Security Engineering, DevOps Infrastructure and Dreamcobots.

- Threat model, data classification, secrets management, encryption in transit/at rest, tenant authorization, audit trails and privacy retention.
- SAST, dependency review, secret scanning, SBOM/provenance, signed artifacts and vulnerability remediation.
- Backups, restore drills, disaster recovery, incident response, monitoring, SLOs, alert routing and operational runbooks.
- Deployment is environment-gated with immutable artifacts, approvals, rollback and post-deploy smoke checks.
- External writes, public publishing, contacting people, physical actuation, paid provider usage and production deployment remain behind the relevant explicit approval and credentials.

**Exit:** security sign-off, recovery evidence, production observability and tested rollback exist for each deployed service.

## 5. Existing PR reconciliation and proposed delivery batches

This is the initial PR map from the current open-PR snapshot. It is not a merge recommendation; every entry must be rechecked against exact current head/base commits, review threads and required checks before handoff.

| PR | Current subject | Planned disposition |
|---|---|---|
| #19185 | Approval register and cross-repo Markdown inventory | Canonical planning/traceability PR; add this master plan and reconcile source references |
| #19186 | Buddy natural-language media planner | Retain as planner slice; fix untrusted-input regex, prompt classification, spend approval verification, host mounting and CAP-11 bridge before promotion |
| #19184 | Media API test dependencies | Reconcile with mainline CI repair; do not merge duplicate dependency changes |
| #19183 | Command Center data explorer and recovery | Retain as Command Center foundation; close fleet audit failure and verify real backup/restore plus Command Center repo integration |
| #19178 | Native offline Foundry workflow for 65 recipes | Candidate training-runtime PR; reconcile with #19181 and canonical model topology |
| #19181 | Exact independent 45M native recipes | Do not treat as approved topology; resolve model-topology conflict and repair native contract/CPU preflight failures |
| #19179 / #19097 | Durable Buddy conversation turns | Reconcile overlapping branches; retain one canonical implementation and repair RLS/CI failures |
| #19167 / #19162 | Media/CI repair | Rebase or rebuild against current main and combine only non-overlapping fixes after exact diff review |
| #19100 | Separate holdout enforcement | Preserve as a rights/evaluation prerequisite; verify its current base and integration with the Foundry runner |
| #19099 | 20 platform profiles and robotics curriculum gates | Keep platform profiles distinct from domain divisions; confirm registry ownership and curriculum evidence |
| #18995 | 65-lane benchmark readiness | Keep as benchmark contract only until actual model weights and independent scores exist |
| #18997 | Network-disabled capability executor | Retain only after sandbox isolation, filesystem/network limits, resource bounds and audit evidence pass |
| #18996 | Repository implementation quality gate | Consolidate into one quality gate; ensure findings are actionable and not a duplicate audit |
| #19098 | Conversation RLS/security | Reconcile with durable conversation PR and real PostgreSQL integration |
| #18975 / #18978 | Voice Studio Phase 2 / consent API | Reconcile into one CAP-11 source of truth; do not accept UI-only consent |
| #18887 | GPU scheduling, QLoRA and distillation control plane | Keep behind model-topology, compute-budget and data-rights gates |
| #18993 | Markdown capability compiler | Reuse the existing compiler; integrate only after current-main compatibility tests |

The 14 domain/language repositories currently have foundation PRs (#1), capability-manifest PRs (#2) and domain implementation PRs (#4) in the active PR inventory. The inspected #4 heads were mergeable; their CI runs passed in 13 repositories and were cancelled in `dreamco-swift-platform`. This is scaffold/domain-core evidence only, not proof of full specialist production capability. Audit #1/#2/#4 for overlap, branch ancestry, actual domain implementation and integration tests; rerun the cancelled Swift CI. Do not create a second set of equivalent PRs. The Command Center currently has no open PR in the inspected search result, so cross-service integration may need its own PR after the repo is audited.

### Planned sequence
1. **Batch A — Plan and traceability:** finish #19185; publish the canonical dependency/PR matrix and approval ledger.
2. **Batch B — Mainline health:** repair current-main CI, dependency, test-matrix and security failures; reconcile #19162/#19167 and stale branches.
3. **Batch C — Identity and persistence:** converge RLS/auth, durable conversations, task contracts and Command Center storage.
4. **Batch D — Media vertical:** safe planner, CAP-11 consent bridge, Command Center integration, real render/export and provenance ZIP.
5. **Batch E — Learning and model-foundry:** taxonomy, data-rights manifests, model topology benchmark, native runtime, per-lane run tickets, training receipts and evaluator.
6. **Batch F — Specialist fleet:** reconcile and complete the 14 domain repos and map the 14 specialist roles without duplicate orchestrators.
7. **Batch G — Business and product:** Bootcamp delivery, marketplace, subscriptions, payments and commercial operations.
8. **Batch H — Production hardening:** security, resilience, observability, backup/restore, deployment gates and live verification.

Each batch may be split into repository-specific PRs where GitHub boundaries require it. A batch is not ready for merge until all dependent PRs have compatible contracts and the exact-head checks pass.

## 6. Current verified blockers from the latest inspected Actions snapshot

- PR #19185 and #19184 repository test matrix fail because `tests/conversation-owner-rls.integration.test.mjs` imports `/server/storage`, which does not exist at that path. This is a shared baseline issue; fix the canonical storage module/import contract once, then rerun the real PostgreSQL RLS isolation test rather than weakening or skipping it.
- PR #19185 Code Trust Gate reports a Buddy public-site preflight failure; the exact preflight finding must be read from its artifact/log and resolved rather than waived.
- PR #19185 daily capability audit reports `pytest_contract_suite` failed (exit code 2) while the AST placeholder scan passed across 25 files. The failing command targets `media_studio/tests`; retrieve the pytest artifact/traceback, fix the import/collection or test failure, and rerun the exact-head audit.
- PR #19183 Fleet runtime truth reports one failing test in a 624-test run (621 pass, 2 skipped): `tests/buddy-model-auth-notice.test.mjs` rejects `website/buddy-command-center.js` as an additional caller of gated model routes. Decide whether to route these calls through the approved gated client or update the contract only if the additional caller is genuinely authorized; then add the corresponding auth notice and regression tests.
- PR #19178 repository test matrix repeats the missing `server/storage` RLS import failure; its generated-output workflow also fails because expected generated outputs are not committed to the reviewed branch; Fleet runtime truth reports a failed full-audit dependency contract.
- PR #19181 native Foundry CPU preflight and native contract checks fail; the exact recipe validation and tokenizer/training/packing/holdout test output must be corrected on the exact head.
- PR #19179 has multiple failures including core health, test matrix, quality gate, Code Trust and full-system certification, plus a non-mergeable branch; it must be reconciled with #19097 rather than independently promoted.
- PR #19186 has a CodeQL polynomial-regex finding in duration parsing (unbounded/overlapping whitespace matching on user input), in addition to the previously recorded prompt-classification, spend-approval, API-host mounting and CAP-11 integration blockers. Replace the regex with a bounded linear parser and add long-whitespace adversarial tests. Its media workflow checks were still queued/in progress at the inspected snapshot.
- #19162 and #19167 had successful listed checks at their inspected heads but were reported non-mergeable; branch ancestry and current-main compatibility still need repair.
- PR status and workflow results are time-sensitive. Re-fetch them before each PR handoff; queued, pending, cancelled or skipped checks are not passes.

## 7. Release gates and evidence package

Every service/repo release candidate must provide:
- source commit and base commit, changed-file inventory and dependency graph;
- test matrix with exact command, environment, pass/fail/skip counts and logs;
- security/dependency scan results and resolved findings;
- API/schema compatibility and migration/rollback notes;
- sandbox/integration receipts and explicit live-verification evidence where claimed;
- resource/cost receipt for training or paid provider work;
- rights/consent records for every source, model, voice, face, likeness or third-party asset;
- backup/restore or replay evidence for durable state;
- signed release attestation binding artifact hashes to the tested commit.

A release candidate may be marked production-ready only when every required gate is green on the exact release commit and the deployment has been live-verified. If an external credential, account, data license, budget, hardware device or user approval is missing, the affected feature remains blocked with a precise reason; it is not simulated as complete.

## 8. User merge and post-merge operating loop

1. Present PRs in dependency order with exact evidence and any remaining external prerequisites.
2. User merges the approved PRs.
3. Re-fetch main, merged commit, workflow runs and changed files.
4. Run downstream contract and integration checks against the merged SHA.
5. Open focused follow-up PRs for regressions, conflicts or newly exposed failures.
6. Update the traceability ledger and readiness lifecycle only after evidence is attached.
7. Repeat until all scoped capabilities meet their release gates.

**Non-goals:** direct main-branch writes, automatic merge, bypassing required checks, fabricating training, making Cloudflare or DigitalOcean a dependency, treating static Pages as the operational database, or asserting that all historical conversations have been exhaustively reviewed.

## 9. Documentation and curriculum readiness contract (Grok clarification, 2026-12-07)

The following is the minimum **documentation-and-curriculum readiness milestone** for the HQ/Buddy learning foundation. It is a scoped milestone, not a waiver of the runtime, security, deployment, data-rights, or model-evidence gates above.

- **HQ UI:** document its intended user journeys, capabilities, data sources, unavailable states and operational boundaries; implement the agreed UI scope and validate it in CI with the applicable build, type, lint, accessibility and UI/API contract checks. Documentation or a green static check alone does not prove live backend operation.
- **65 divisions:** use the canonical registry as the authority; provide a Markdown goals-and-courses document for each of the 65 approved division/lane records. Reconcile the repository's existing 55-domain-division versus 65-MasterBot-lane distinction before changing IDs or labels. Never silently rename, duplicate, omit or fabricate registry entries to force a count.
- **Four bots per division:** each canonical division must map to exactly four owned bot records for this milestone (260 division-to-bot assignments total), and every bot must have its own Markdown goals-and-courses definition. Shared bots may be referenced by multiple divisions only when the canonical ownership/crosswalk explicitly allows it; do not create duplicate bot identities to satisfy arithmetic.
- **One G0–G6 ladder:** normalize the goals already present in existing Markdown into one progression: **G0 Orientation & prerequisites**, **G1 Foundations**, **G2 Guided practice**, **G3 Independent execution**, **G4 Integrated projects**, **G5 Specialization & optimization**, **G6 Mastery, teach-back & independent assessment**. Preserve source goals and map them to a canonical level; do not discard domain-specific outcomes or claim a learner/model passed without assessment evidence.
- **CI acceptance:** automatically validate HQ documentation/UI checks; canonical division coverage; four bot mappings per division; required goals/course Markdown for every division and bot; valid G0–G6 labels; no orphan/duplicate IDs; and source-to-generated consistency. Missing or ambiguous registry ownership is a blocking finding, not a fabricated pass.
- **Truth boundary:** this milestone does **not** claim real training datasets, trained model weights, completed continuous training runs, model mastery, live service integrations, or deployment. Those remain separate evidence-gated workstreams. Dataset, tokenizer, checkpoint, weight and training-run claims require the actual artifacts, hashes, run logs, exact commit, rights review and independent evaluation defined in WS-4.

The detailed contributor-facing contract is `docs/PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md`. All coding assistants and human contributors must follow it together with the repository-root `AGENTS.md` and `CONTRIBUTING.md`.
