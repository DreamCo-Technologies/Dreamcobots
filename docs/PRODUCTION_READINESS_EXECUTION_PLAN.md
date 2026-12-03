# DreamCo / Buddy Production Readiness Execution Plan

**Status:** governed execution plan; not a production certification  
**Canonical repository:** `DreamCo-Technologies/Dreamcobots`  
**Last inventory:** 2026-12-03  
**Merge policy:** owner merges all pull requests; no direct writes to `main`

## Purpose

This plan turns the open DreamCo/Buddy work queue into a dependency-aware delivery program. It prevents duplicate implementations, stale-branch merges, false readiness claims, and work being marked complete merely because a design or mock test exists.

The objective is a fully implemented, testable, operable product with evidence for each capability. "Production ready" is a gate, not a label assigned because a PR was created.

## Non-negotiable delivery rules

1. Preserve the canonical registries, existing runtimes, schemas, and policy gates. Extend the existing system; do not create parallel orchestrators or duplicate registries.
2. Every change lands through a reviewable PR. No direct main-branch writes and no automatic merges.
3. Each PR must identify its exact base SHA, dependencies, changed paths, test commands, expected evidence, rollback plan, and known limitations.
4. Reconcile or rebase stale branches before review. A GitHub mergeable flag alone does not prove that the branch is current or that its tests cover the current base.
5. No fake passing tests, fixtures presented as production artifacts, invented training, guessed source rights, unverified integrations, or fabricated signatures.
6. SHA-256 is an integrity digest, not a digital signature. HMAC or asymmetric signatures require a protected key and independently verified receipt.
7. Generated or model-produced code is untrusted. A Python isolated-mode flag is not a security sandbox. Execution requires a pinned, preloaded, network-disabled isolation boundary and explicit approval.
8. Training requires rights-cleared datasets, immutable dataset manifests, disjoint train/validation/holdout splits, explicit compute authorization, reproducible run receipts, and real optimizer/checkpoint evidence.
9. Tests prove only the behavior they actually exercise. Mocked executor tests are not real sandbox runs; recipe tests are not training; benchmark plans are not benchmark results.
10. External writes, publishing, spending, contacting people, production deployment, and resource-intensive training require the appropriate explicit action approval.

## Delivery lifecycle and exit criteria

| Stage | Exit evidence |
|---|---|
| Catalogued | Canonical owner, scope, source, dependencies, and acceptance contract are recorded |
| Designed | Interfaces, data contracts, threat model, and failure behavior are reviewed |
| Implemented | Production code is connected to the canonical runtime; no orphaned scaffold |
| Repository-tested | Focused unit, contract, regression, type/syntax, and static-security checks pass |
| Sandbox-tested | Real isolated execution passes with pinned image/runtime and captured receipt |
| Integration-tested | End-to-end workflow passes against the current base and real adapters or explicit test doubles |
| Live-verified | Authenticated external integration and health checks pass with scoped credentials and operator approval |
| Production-ready | Rollback, monitoring, security, provenance, support ownership, runbooks, and release gates are proven |

A capability may remain intentionally blocked at any stage. The status must say why and what evidence would unblock it.

## Workstream sequence

### 0. Repository inventory, branch hygiene, and baseline

- Reconcile all open PRs against current `main`; record exact base/head SHAs and ahead/behind state.
- Group overlapping PRs and select one canonical implementation for each responsibility.
- Rebase or rebuild stale PRs from current `main`; do not force-push over unknown owner work.
- Capture the baseline CI failures on current `main` separately from PR-introduced failures.
- Establish one evidence index linking every claimed capability to tests, artifacts, and owner approval.
- Keep the existing Makefile targets and workflows; do not replace broad test targets with a narrower suite.

**Exit:** a current, complete PR inventory; dependency graph; baseline CI report; duplicate/conflict decisions.

### 1. Security, provenance, and change-control foundation

- Finish the commercial-rights/provenance governance work in PR #19047 before any dependent commercial training/export path.
- Validate source provenance at item/file/revision level; retain licenses and notices; fail closed on unknown or incompatible rights.
- Harden credential scanning, caller identity, API authorization, least-privilege secrets, webhook verification, and approval records.
- Make code execution and candidate verification network-disabled by default, digest-pinned, resource-limited, and auditable.
- Ensure workflow permissions are minimal and pull-request code cannot receive write-capable secrets.
- Add dependency/security scanning and repair vulnerable dependencies through a separately reviewed lockfile/update PR.

**Exit:** current-base security suites pass; no high-severity untriaged finding; auth boundaries tested; provenance receipts independently verifiable; rollback documented.

### 2. Canonical division runtime and capability contracts

- Complete the Golden Division Blueprint audit contract (PR #18948) before applying the shared runtime/bootstrapper (PR #18951).
- Preserve the 65 canonical identities and the existing specialist-repository boundaries.
- Implement only the shared runtime once; division-specific behavior must be explicit and remain `NOT_IMPLEMENTED` until implemented and tested.
- Make provisioning idempotent and non-overwriting; require signed/verified receipts for lifecycle promotion.
- Reconcile the Frontier v2 registry/curriculum proposal (PR #18937) with the existing 65-lane registry instead of creating a second source of truth.

**Exit:** exactly one canonical registry/runtime; all 65 entries validated; no false healthy/production state; real per-division tests and receipts before promotion.

### 3. Model Foundry and training pipeline

- Reconcile 45M recipe contracts (PR #18994), full-weight job enforcement (PR #19005), and native scratch training/holdout inference (PR #19003) as a single staged implementation chain.
- Preserve the distinction between 65 independent full-weight models and the separate research-only shared-backbone/adapter approach.
- Require parameter-count measurement, all-parameter trainability checks, immutable dataset and split hashes, run tickets, resumable checkpoints, optimizer state, and lineage receipts.
- Keep CPU/MPS/CUDA capability detection honest; do not schedule work on hardware that cannot support it.
- Keep self-play outputs quarantined and TRAIN-only until independently graded and approved.
- Integrate GPU/QLoRA/distillation scheduling (PR #18887) only after training job contracts and compute authorization are stable.
- Add independent benchmark readiness (PR #18995) only after real checkpoint and holdout evidence exists.
- Do not start 65 concurrent training jobs, download weights, or consume paid compute without explicit resource approval.

**Exit:** reproducible real training on an authorized lane; valid checkpoint load/inference; independent holdout evaluation; provenance and license audit; measured resource use; rollback and retention policy.

### 4. Learning and Bootcamp

- Complete Google/freeCodeCamp runtime integration (PR #19048) while keeping Google material discovery-only and freeCodeCamp content sourced from approved Git revisions or item-level permissions.
- Maintain the distinction between DreamCo-authored GCAP drafts, official Google credentials, public metadata, transcripts, and rights-cleared original lessons.
- Complete the pinned GitHub curriculum ingestion and rights approval workflow; no live website scraping.
- Generate detailed study guides only from approved inputs; keep unauthorized video records metadata-only and training-ineligible.
- Connect O*NET subject/task identifiers without copying raw protected text into committed curriculum artifacts.
- Build assessment rubrics, independent holdout sets, reviewer workflow, mastery evidence, and learner-facing progression only after content review.
- Keep every unreviewed lesson hidden from learners and ineligible for model training.

**Exit:** source-complete inventory; reviewed rights and notices; canonical division crosswalk; approved lesson packages; actual assessment and holdout evidence; accessible learner experience.

### 5. Capability compiler, sandbox, and PR automation

- Integrate the Markdown capability compiler (PR #18993) with the existing builder and gap audit.
- Choose one canonical candidate executor: compare PR #18992 with PR #18997; do not merge overlapping executors as competing implementations.
- Require explicit human approval, immutable candidate identity, path/symlink checks, digest-pinned local image, network isolation, strict resource limits, and signed or explicitly unsigned receipts.
- Validate that the executor actually runs the generated test format; never report a pass if no tests were discovered.
- Integrate PR Sentinel/controlled branch healer (PR #18943) only after its permissions, branch protections, and approval boundaries are verified.
- Ensure automated repair proposes PRs and never bypasses review or pushes directly to protected branches.

**Exit:** real isolated run with captured receipt; adversarial path/network tests; least-privilege CI; branch repair limited to authorized PR branches.

### 6. Buddy routing, API, media, and user experience

- Reconcile universal model routing (PR #18938) with caller identity/model access controls (PR #13176) and API authentication (PR #13195).
- Ensure provider/model selection is allowlisted, caller-scoped, budgeted, observable, and fails closed.
- Complete the secure Media Studio API/CAP-11 gate (PR #18978) before Voice Studio Phase 2 (PR #18975).
- Keep consent, local processing, retention, deletion, and third-party transfer boundaries explicit for voice, image, and media features.
- Reconcile world-knowledge/research/avatar/speech work (PR #18981) with existing permissions, memory, and source provenance.
- Complete human-reviewed capability evaluation and approval (PR #13901) before any capability can graduate beyond sandbox status.
- UI and Pages work is a presentation layer, not proof of live backend integrations. Prioritize core runtime, security, and evidence before cosmetic Pages work.

**Exit:** end-to-end user journeys work with real authorized adapters; auth/consent and failure states tested; operational monitoring and rollback available.

### 7. Operations, reliability, and release

- Establish health/readiness/liveness checks that distinguish configured, connected, authorized, healthy, sandbox-verified, and production-verified.
- Add structured logs, correlation IDs, safe redaction, metrics, alert thresholds, incident runbooks, backups, restore tests, and migration rollback.
- Validate CI on the final merged commit, not only on a stale PR head.
- Perform integration and smoke tests against the exact production candidate with production credentials scoped to minimum permissions.
- Publish release notes and artifact checksums/signatures only after evidence is complete.
- Keep deployment gated by the owner; no production rollout is implied by this planning PR.

**Exit:** operational acceptance checklist complete; release candidate reproducible; smoke tests and rollback verified; owner approves deployment.

## Existing open PR inventory (35 records at 2026-12-03)

These are existing proposals to reconcile, not an instruction to merge them all. Their current branch freshness, checks, conflicts, overlapping ownership, and dependencies must be rechecked before merge.

| PR | Existing title | Initial workstream |
|---:|---|---|
| #19048 | Integrate Google and freeCodeCamp Bootcamp readiness | Learning / Bootcamp |
| #18994 | Define 65 independent offline 45M division model recipes | Model Foundry |
| #19005 | Enforce full-weight 45M training jobs for all 65 divisions | Model Foundry |
| #19003 | Run scratch training and holdout inference natively without Hugging Face | Model Foundry |
| #18992 | Add hardened offline executor for generated capability candidates | Sandbox / capability execution; compare with #18997 |
| #18996 | Add repository-wide implementation quality gate on current main | CI / quality |
| #18995 | Connect 65-lane benchmark readiness to mastery orchestrator on current main | Model evaluation |
| #18997 | Add isolated network-disabled capability execution on current main | Sandbox / capability execution; compare with #18992 |
| #18975 | Build consent-gated local Voice Studio Phase 2 | Media; depends on secure consent/API foundation |
| #18951 | Add shared runtime and non-overwriting 65-division bootstrapper | Division runtime; follows blueprint gate |
| #18981 | Expand Buddy world knowledge, permissioned research, named avatars and speech | Buddy experience / research |
| #18978 | Secure Media Studio consent API, browser console and CAP-11 gate | Media security foundation |
| #18887 | Add GPU scheduling, QLoRA and distillation control plane | Model Foundry scheduling |
| #18993 | Integrate Markdown capability compiler with current builder and audit | Capability compiler |
| #18917 | Add Buddy global programming language and execution intelligence bootcamp | Learning / programming |
| #18943 | Add PR Sentinel and controlled branch healer | CI / PR automation |
| #18938 | Add fail-closed universal model family router | Model routing |
| #18948 | Establish Golden Division Blueprint audit gate | Division contracts |
| #18937 | DreamCo Frontier v2 curriculum contracts and specialist registry | Division/model curriculum; reconcile with canonical registry |
| #18908 | Keep proposed curriculum files out of Buddy resource inventory | Inventory / curriculum hygiene |
| #18916 | Register the separate C competition repository | Repository governance |
| #18211 | Record 2026-11-24 DreamCo reconciliation | Audit documentation |
| #12082 | Add personal Buddy setup and learning evidence; fix full-fleet certification | Buddy learning / evidence |
| #13901 | Add human-reviewed capability evaluation and approval console | Capability governance |
| #14397 | Link orphaned product pages in navigation and sitemap | Presentation / Pages |
| #8847 | Build DreamCo inventions hub, specialist intakes and live Actions | Presentation / product UX |
| #13176 | Gate model routes on caller identity and make model selection allowlist-only | Security / model routing |
| #13195 | Require authentication on /api with small public allowlist | API security |
| #13889 | Connect existing bots to proposal registry and add bounded fleet verification | Fleet registry |
| #17173 | Add independent DreamCo conversation checklists and master registry | Program governance |
| #14668 | Fix Evidence gate to run the existing Buddy OS unittest | CI repair |
| #14849 | Regenerate Pages feature audit for 223 pages | CI / Pages audit |
| #16913 | Add five-minute read-only repository health audit | Operations / observability |
| #13278 | Bundle safe unmerged work: bot slugs, control plane, F0, dependencies | Legacy bundle; split/reconcile before merge |
| #14603 | SST-2 Day-1 dual-run evidence (claimable false) | Benchmark evidence |

## Known dependency and overlap decisions

- #18948 is the contract/audit prerequisite for #18951's shared runtime and bootstrapper.
- #18994, #19005, and #19003 must be reviewed as a staged model-training chain. Do not start expensive training until all source, compute, and runtime gates pass.
- #18995 is a benchmark-readiness planner, not evidence of trained model quality.
- #18992 and #18997 overlap in candidate execution. Select one canonical executor after comparing the test discovery behavior, sandbox controls, receipts, and builder integration.
- #18978 is the secure media/CAP-11 foundation for #18975.
- #18938, #13176, and #13195 must be reconciled into one caller-identity and model/API access policy.
- #18937 must not introduce a competing registry beside the canonical 65-division registry.
- The 45M/model PRs have concrete shared-file collisions: #18994 and #19005 both change `buddy/datasets/training_jobs.py`, `buddy/datasets/transformers_runner.py`, `buddy/models/division_model_registry.py`, `config/division-model-training-policy.json`, and `config/generated/division-model-manifest.json`. #18994 and #19003 both change `config/division-model-45m-offline-policy.json`, `docs/65_INDEPENDENT_45M_OFFLINE_TRAINING.md`, `tools/generate_65_division_recipes.py`, and recipe/generated-program tests. These branches must be merged/rebuilt as one coordinated series, not independently stacked without conflict review.
- #19005 and #18887 both change `stages/05_model_foundry/train_weights.py` and `stages/05_model_foundry/benchmark_runner.py`; #19003 and #18887 both change the Foundry ticketed training workflow. Resolve the native-training versus Transformers/QLoRA executor boundary before integrating the scheduler.
- #18992 and #18997 overlap in the workflow, executor, docs, tests, and CLI files. #18992's stated pytest-based test discovery addresses a known gap in the earlier unittest-only executor; prefer that behavior if it survives current-base security review. Split any still-needed Pages audit changes out of #18997 rather than merging a second executor.
- #18948 and #18951 share the Golden Division foundation by design; verify the runtime PR is rebased on the merged contract PR before merging it.
- #18978 and #18975 have an explicit security-before-Voice-Studio dependency; do not merge the UI/Phase 2 layer before consent API and CAP-11 gates are current and passing.
- #18996 is a quality gate; it cannot replace unit, integration, sandbox, security, or live verification.
- PR #19048 remains separate from PR #19047 commercial-rights governance until its exact dependency is resolved; no commercial release claim is allowed while rights are pending.
- The legacy broad bundle #13278 must be decomposed if it overlaps newer, focused implementations.

## PR readiness checklist

Before a PR is marked ready for owner review:

- [ ] Current base SHA recorded and branch reconciled with current `main`.
- [ ] PR scope is non-duplicative and dependencies are listed.
- [ ] All changed production paths are implemented, not merely planned.
- [ ] Focused tests and relevant repository regression suites pass.
- [ ] CI failures are classified as baseline, introduced, or infrastructure-only.
- [ ] Security and dependency checks are reviewed.
- [ ] Rights, privacy, and source provenance are documented.
- [ ] No credentials, private data, or unsafe generated artifacts are committed.
- [ ] Failure behavior, observability, and rollback are documented.
- [ ] Actual test artifacts/receipts are attached or linked.
- [ ] Remaining blockers are explicit; no misleading readiness claim.
- [ ] User retains final merge and deployment approval.

## Execution tracking

This document is the canonical roadmap. Each workstream should be delivered through one or more focused PRs. Update this roadmap when PRs are merged, superseded, split, or blocked. A PR being listed here does not mean it is approved, mergeable, tested, or production-ready.
