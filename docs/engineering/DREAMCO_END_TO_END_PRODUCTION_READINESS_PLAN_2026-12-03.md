# DreamCo End-to-End Production Readiness Execution Plan

**Date:** 2026-12-03  
**Canonical source of truth:** `DreamCo-Technologies/Dreamcobots`  
**Base branch:** `main`  
**Purpose:** A dependency-ordered execution plan for reconciling existing work, repairing implementation gaps, delivering reviewable pull requests, and verifying production readiness. This plan is not evidence that any implementation or deployment is complete.

## Owner direction and boundaries

- The owner has approved continuing the DreamCo/Buddy implementation and preparing pull requests for the owner to merge.
- Do not merge PRs on the owner's behalf.
- Do not deploy to production, spend money, initiate payments/refunds, contact customers, publish external content, train on third-party material, or promote model weights without the applicable explicit approval and prerequisites.
- Preserve the canonical 65-division registry and 14-specialist-repository architecture. Do not create duplicate orchestrators, registries, curricula, or memory systems.
- Keep first-party DreamCo material proprietary. Third-party source rights are use-specific; unknown, conflicting, or restricted rights fail closed.
- A catalog, generated plan, fixture, mocked provider, offline test, or successful static scan is not proof of live connectivity, trained weights, mastery, or production readiness.
- PRs must be based on current `main`, have narrow scopes, reproducible tests, and evidence attached to the exact PR head.

## Verified repository inventory snapshot

- Canonical repository exists, is public, uses `main`, and the linked GitHub account reports admin/push permissions.
- The connected installation search returned 22 DreamCo-related repositories; the directly accessible organization listing returned 19 repositories. Reconcile this difference and verify ownership/installation scope before claiming full federation coverage.
- The existing master cleanup audit recorded 82 open PRs. The live search confirms many overlapping active PRs; complete paginated PR inventory remains a required first execution task.
- The repository already contains dependency and implementation-quality audit tools. Extend and run canonical tools rather than introducing competing scanners.
- Do not create a new PR for a feature that already has an equivalent open PR. Reconcile, rebase, repair, or close/replace only after preserving unique work.

## Current PR reconciliation facts

Comparisons below are against the live `main` ref at the time of this plan. Counts are point-in-time and must be refreshed before merge.

| PR | Scope | Current comparison / disposition |
|---|---|---|
| #19075 | Actions handbook responsive CSS | 1 ahead / 0 behind; narrow candidate. Run exact-head checks and review before recommending merge. |
| #19076 | Buddy chat runtime security blocker audit | 1 ahead / 0 behind; draft evidence/documentation PR. Keep security findings explicit. |
| #19074 | Buddy real-time chat/distributed runtime | 3 ahead / 4 behind; reconcile with #19076 and security requirements; do not merge overlapping documentation blindly. |
| #19067 | cryptography dependency floor | 18 ahead / 127 behind; stale and non-mergeable. Compare with #19072; avoid merging both. |
| #19072 | refreshed cryptography dependency floor | 12 ahead / 4 behind; preferred security successor candidate after full dependency-path audit and checks. |
| #19071 | auto-ingest workflow safety test discovery | 1 ahead / 4 behind; rebase and run exact-head tests. |
| #19070 | 65-lane benchmark policy consistency | 3 ahead / 4 behind; rebase and validate policy contract. |
| #19069 | superbot inventory prerequisite for division manifests | 46 ahead / 4 behind; inspect large generated diff and workflow ordering before retaining. |
| #19068 | native Foundry pack-token test fixture | 1 ahead / 4 behind; rebase and run focused tests. |
| #19066 | Buddy Success generated artifacts | 4 ahead / 127 behind; regenerate from current canonical source, do not merge stale generated data. |
| #19064 | 65-lane benchmark readiness gate | 29 ahead / 127 behind; reconcile with #19070 and model-foundry PRs; likely rebuild on current main. |
| #19061 | repository implementation-quality gate | 10 ahead / 127 behind; rebuild/rebase on current main and ensure scanner allowlist does not suppress real defects. |
| #19059 | native offline scratch training | 6 ahead / 127 behind; preserve unique implementation but rebuild from current main and integrate with one canonical training contract. |
| #19005 | independent 45M training enforcement | 67 ahead / 477 behind; stale; reconcile unique changes with #19059/#19003/#18994. |
| #19003 | native scratch training and holdout inference | 189 ahead / 481 behind; stale; extract unique changes, then rebuild narrowly on current main. |
| #18994 | 65 independent 45M model recipes | 58 ahead / 321 behind; stale; reconcile recipe contract and adapter-only rejection with #19059/#19070. |

Known earlier audit failures to retest (not assume still current): adapter-only model contracts not rejected; generated-artifact drift; Fleet runtime truth; missing Dream3D fixture/data; stale run-prospectus artifacts; stale Learning OS graph outputs; dependency-contract test errors on stale branches; shared-controls DOM assumptions; repository static-site size budget. Preserve failing assertions and repair implementations/fixtures, never weaken tests just to pass.

## Execution sequence and pull-request plan

### Phase 0 — Establish the canonical work inventory (no feature implementation until complete)
1. Fetch all pages of open PRs in the canonical repository; capture PR number, title, head/base SHA, behind/ahead counts, draft state, changed paths, checks, reviews, conflicts, and merge dependencies.
2. Inventory closed-unmerged PRs and linked issues separately; retain unique work and identify superseded work.
3. Inventory all accessible and installed DreamCo repositories. Map each canonical specialist repository ID to its actual repository URL, owner, default branch, and capability manifest. Flag missing/uninstalled repositories; do not invent mappings.
4. Reconcile the 65 division IDs, shared platform MasterBots, bot IDs, capability manifests, and generated registries against one canonical source.
5. Build a requirement traceability ledger linking user-approved requirements to source conversations, repo/path, PR/issue, tests, evidence, owner, and state. Unknown source references remain explicitly unresolved.
6. Publish the PR dependency graph and merge order before opening duplicate implementation PRs.

**Exit:** complete paginated inventory, deduplicated work map, repository mapping, dependency graph, and explicit blockers.

### Phase 1 — Repository foundations and release safety
**PR set 1A: dependency/security convergence**
- Reconcile #19067/#19072 and all cryptography declarations, Python requirements manifests, npm package/lock consistency, transitive dependency advisories, and install paths.
- Verify optional dependencies, system binaries, Python import roots, Node scripts, lockfile integrity, and reproducible clean installs.
- Add/update dependency audit CI and Dependabot coverage without silently skipping required ecosystems.

**PR set 1B: CI/CD reliability**
- Fix workflow syntax, action pinning, permissions, branch/ref assumptions, caching, test discovery, artifact retention, concurrency, and required-check behavior.
- Remove inappropriate `continue-on-error`, shell fallbacks, and `|| true` when they hide required failures. Retain fallbacks only when both paths have explicit status/evidence and failure semantics.
- Ensure PR workflows test the exact PR head and do not require privileged secrets for untrusted fork code.
- Separate read-only verification from approved write/deployment workflows.

**PR set 1C: repository quality and provenance gates**
- Reconcile #19061 on current main; improve placeholder detection across supported languages, empty/pass-only production functions, unresolved imports, stale generated files, and test omissions.
- Require reviewed, narrowly scoped exceptions with expiry/owner and evidence; do not blanket-allowlist generated or test paths to hide defects.
- Enforce source-rights, attribution, consent, secret scanning, and provenance policies in ingestion, packaging, and release paths.

**Exit:** clean dependency install, typecheck/build, required CI checks, security audit, and quality-gate tests pass on exact PR heads.

### Phase 2 — Runtime, security, and execution core
**PR set 2A: governed Buddy runtime**
- Complete identity-aware routing, capability authorization, approvals, idempotency, timeouts, retries, cancellation, audit trails, recovery, and observable error states.
- Validate every advertised tool/action against a real adapter. Unconnected integrations remain clearly unavailable.
- Ensure external writes, publishing, outreach, payments, refunds, and account changes are approval-gated.

**PR set 2B: safe capability executor**
- Consolidate #18992/#18997 into one hardened offline executor; remove duplicate implementations.
- Default to no network; enforce sandbox isolation, resource/time limits, pinned dependencies, artifact hashes, test-discovery verification, and output provenance.
- Prove that generated tests execute in the pinned environment and fail closed on missing test execution or escaped permissions.

**PR set 2C: chat, memory, and Dream Brain**
- Reconcile #19074/#19076; resolve release blockers before enabling production claims.
- Complete durable memory storage, user controls, hybrid retrieval, citations/provenance, retention, access boundaries, deletion semantics, and observability.
- Verify Postgres FTS/vector/BM25 integration and recovery; no in-memory-only fallback may be represented as durable memory.

**Exit:** authenticated sandbox integrations, security tests, negative authorization tests, persistence/recovery tests, and end-to-end runtime traces pass.

### Phase 3 — Bootcamp, data, and model production
**PR set 3A: rights-cleared learning content**
- Complete executable curriculum, original lessons, exercises, assessment rubrics, progress tracking, O*NET mapping, freeCodeCamp metadata/sync, and Hugging Face source review.
- Enforce use-specific rights (study/read, quote/reference, adaptation, redistribution, commercial use, model training) and attribution.
- Verify that every lesson contains usable DreamCo-authored instruction, not only outbound links or placeholders.

**PR set 3B: data foundry**
- Complete source registry, dataset manifests, provenance, deduplication, PII/privacy checks, quality scoring, versioned splits, hashes, retention, and license gates.
- Require data lineage and holdout isolation before model training or commercial packaging.

**PR set 3C: canonical 65-division Model Foundry**
- Consolidate #18994/#19003/#19005/#19059/#19064/#19070 into one coherent architecture and PR dependency chain.
- Define one shared base/model recipe policy and the user's chosen independent full-weight 45M division model requirement without confusing LoRA/adapters with full-weight training.
- Complete tokenizer, deterministic model initialization, native scratch training, optimizer/scheduler, checkpoint integrity, resume, resource budgets, CPU/GPU detection, holdout inference, evaluation, and signed run evidence.
- Do not claim training completion until real checkpoints/weights, exact parameter counts, trainable scope, dataset lineage, hardware/runtime, loss curves, holdout results, and reproducible logs exist.
- Keep 65 divisions' model artifacts independent and auditable; no synthetic pass records.

**Exit:** rights-cleared datasets, reproducible real training run(s), verified checkpoint/weight integrity, independent holdout results, and evidence for each division claimed complete.

### Phase 4 — Division fleet and repository federation
**PR set 4A: canonical division manifests**
- Reconcile #19069 and current registry generators; correct workflow dependency ordering.
- Verify all 65 divisions against the canonical IDs and required fields; eliminate missing, duplicate, or misassigned bots.
- Generate catalogs deterministically and verify no stale artifacts.

**PR set 4B: specialist repository federation**
- Map and verify the 14 specialist repository architecture against accessible repositories; each repo must have a capability manifest, versioned BuddyEnvelope, HMAC/evidence contract, authorization policy, health check, sandbox test, and production verification state.
- Keep discovered/configured/connected/authorized/healthy/sandbox-verified/production-verified as distinct lifecycle states.
- No catalog entry may imply an actual connection or healthy runtime without live evidence.

**Exit:** all registered entities resolve to one owner/repo/capability source, with independent contract and integration tests.

### Phase 5 — User-facing product surfaces and operations
**PR set 5A: Command Center, Actions, dashboards, search**
- Complete actual UI actions, accessible states, API bindings, responsive layouts, data freshness, and truthful empty/error/loading states.
- Repair stale Command Center data, prospectus shards, indexes, sitemap/navigation, and generated artifacts.
- Static pages must not claim server-backed capabilities without an authenticated backend.

**PR set 5B: multimodal and device workflows**
- Verify image/video/audio/speech/3D providers, local media, consent, rights, safety, and actual artifact creation.
- Device and laptop integrations must have permission checks, platform-specific builds, and safe no-op behavior when hardware/provider support is absent.

**Exit:** browser/device end-to-end tests, accessibility checks, API contract tests, and provider sandbox evidence.

### Phase 6 — Commercial workflows
**PR set 6A: marketplace, accounts, subscriptions**
- Complete product catalog, entitlement checks, customer/account data boundaries, plan limits, metering, and billing adapter contracts.

**PR set 6B: DreamPayments and revenue operations**
- Complete quote, invoice, payment link, payment status, refund request, and sales record workflows with authentication, idempotency, audit logs, reconciliation, and explicit approval for money movement.
- Never store payment secrets or card data in repository artifacts.

**Exit:** provider sandbox tests, idempotency/replay tests, authorization and audit tests, and owner-approved production prerequisites. No real payment without explicit action approval.

### Phase 7 — Release engineering and production certification
**PR set 7A: deployment and operations**
- Document and test supported deployment targets, environment validation, secrets injection, database migration/rollback, health/readiness probes, logs/metrics/traces, backups, capacity, cost limits, and incident response.
- Keep production deployment as a separate owner-approved action.

**PR set 7B: full-system certification**
- Build a dependency-aware test matrix covering unit, typecheck, lint, integration, end-to-end, security, accessibility, data/rights, model evidence, and cross-repository contracts.
- Record exact commit SHA, workflow run IDs, test outputs, artifact hashes, and remaining blockers.
- Certify each subsystem separately; never use one green aggregate to conceal skipped or untested components.

**Exit:** exact-main release candidate passes all required checks; production operations, rollback, observability, security, cost, and owner release approvals are evidenced.

## PR construction and merge policy

- Prefer one reviewable PR per independently testable change, generally under 1,500 changed lines and 5 MiB where practical.
- Use explicit dependencies in PR descriptions; avoid branches based on another unmerged feature unless the dependency is intentional and clearly stated.
- Rebase/rebuild stale PRs from current `main`; do not merge branches hundreds of commits behind.
- Do not combine generated artifacts with unrelated implementation if a smaller source-first PR is possible.
- Every PR must state: problem, scope, non-goals, changed paths, dependency PRs, tests run, exact-head CI links, security/rights impact, rollback, and known limitations.
- A PR is ready for owner merge only when current-base comparison is clean, mergeable, reviews are resolved, and all required checks pass. Mergeable at GitHub level does not mean merge-ready.
- After the owner merges a PR, re-read current main, run impacted downstream checks, repair regressions in follow-up PRs, and repeat until the acceptance criteria pass.
- Do not automatically merge PRs or deploy.

## Required final status vocabulary

Use only evidence-backed states:
- **Planned:** scoped, not implemented.
- **Implemented:** code exists; behavior not yet fully verified.
- **Repository-tested:** named tests pass on exact commit.
- **Sandbox-verified:** integration passes in isolated provider/runtime environment.
- **Live-verified:** authorized real service/device integration has been exercised.
- **Blocked:** missing approval, credentials, rights, hardware, provider, or dependency.
- **Production-ready:** all applicable functional, security, operational, rollback, monitoring, cost, and owner-approval gates are evidenced.

## First execution batch

1. Complete the full PR/repository/issue inventory and dependency graph.
2. Rebase and test narrow current-main PRs (#19075, #19071, #19068, #19070, #19072) after checking their exact-head workflow runs.
3. Reconcile the overlapping and stale security/quality/model-foundry PR families (#19067/#19072, #19061, #19064/#19070, #19059/#19005/#19003/#18994).
4. Fix the known CI and generated-artifact failures without weakening assertions.
5. Deliver foundation PRs first; then proceed through runtime, Bootcamp/data/models, divisions/federation, product surfaces, commercial workflows, and certification.

**This plan is a work contract and sequencing map, not a completion claim. Every implementation status must be updated with verifiable evidence.**

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/dreamco_production_readiness.py](tools/dreamco_production_readiness.py)
- [tools/build_dreamco_institute_resource_plan.py](tools/build_dreamco_institute_resource_plan.py)
- [tools/dreamco_investigation_plan.py](tools/dreamco_investigation_plan.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/dreamco-investigation-planner.test.mjs](tests/dreamco-investigation-planner.test.mjs)
- [tests/test_dreamco_production_readiness.py](tests/test_dreamco_production_readiness.py)
