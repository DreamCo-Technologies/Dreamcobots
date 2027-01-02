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

- Reconcile 54M recipe contracts (PR #18994), full-weight job enforcement (PR #19005), and native scratch training/holdout inference (PR #19003) as a single staged implementation chain.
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
| #18994 | Define 65 independent offline 54M division model recipes | Model Foundry |
| #19005 | Enforce full-weight 54M training jobs for all 65 divisions | Model Foundry |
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
- The 54M/model PRs have concrete shared-file collisions: #18994 and #19005 both change `buddy/datasets/training_jobs.py`, `buddy/datasets/transformers_runner.py`, `buddy/models/division_model_registry.py`, `config/division-model-training-policy.json`, and `config/generated/division-model-manifest.json`. #18994 and #19003 both change `config/division-model-45m-offline-policy.json`, `docs/65_INDEPENDENT_45M_OFFLINE_TRAINING.md`, `tools/generate_65_division_recipes.py`, and recipe/generated-program tests. These branches must be merged/rebuilt as one coordinated series, not independently stacked without conflict review.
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


## Live merge-queue refresh — 2026-12-03

**Main SHA:** `b9578401c8181251b70653ed0c93792787c8a366`.

The merge queue was refreshed after this roadmap was first drafted. The following results supersede any earlier branch-freshness notes in the initial inventory. A branch that is ahead but behind current main is not a clean merge candidate, even when GitHub's `mergeable` metadata happens to report true.

| PR | Current comparison | Merge-queue action |
|---|---|---|
| #19003 | 189 ahead / 354 behind; 32 files | Rebuild from current main; retain native scratch trainer and holdout implementation only after code review and exact-head tests. |
| #19005 | 67 ahead / 350 behind; 32 files | Rebuild from current main; own full-weight job enforcement and registry contract. |
| #18994 | 58 ahead / 194 behind; 16 files | Rebuild from current main; own 65-recipe generation and recipe contract. |
| #18995 | 11 ahead / 194 behind; 8 files | Rebuild from current main; keep readiness-plan generation separate from executed benchmark evidence. |
| #18996 | 8 ahead / 194 behind; 5 files | Rebuild from current main; keep as independent static implementation-quality gate. |
| #18997 | 24 ahead / 194 behind; 12 files | Consolidate with #18992; do not merge two overlapping executors. |
| #18992 | PR metadata reports mergeable=false | Compare its full unique diff against #18997; select one canonical executor. |
| #19048 | 25 ahead / 1 behind; 12 files | Exact inspected head has 34 non-skipped workflows successful and one skipped; keep draft pending source-rights and inventory evidence. |
| #19049 | 4 ahead / 0 behind; one audit-ledger file | Current-main ancestry is clean; exact-head workflow/check status and documentation review still required. |
| #19050 | 2 ahead / 0 behind; one roadmap file | Current-main ancestry is clean; this PR remains the canonical execution roadmap, while #19049 remains the detailed evidence ledger. |

### Model Foundry ownership split

The overlapping model PRs must be rebuilt as a deliberate chain, with each shared file assigned to one owning PR:

1. **#18994 — recipe generator and recipes:** `tools/generate_65_division_recipes.py`, 65 generated recipe contracts, architecture and tokenizer declarations, per-lane identity, and recipe tests.
2. **#19003 — native training and holdout:** local tokenizer/trainer, train/holdout tooling, offline dependency bundle, checkpoint and evaluation utilities, plus the isolated training execution contract.
3. **#19005 — job orchestration and full-weight enforcement:** training job creation/registry, exact full-weight trainable-scope validation, run tickets, manifest/index generation, and per-division job evidence.
4. **#18995 — benchmark readiness:** benchmark plan and evidence requirements only; no fabricated scores, no mastery promotion.
5. **#18887 — optional scheduler integration:** GPU/QLoRA/distillation scheduling only after the three foundational contracts above are stable. It must not silently replace independent full-weight training with adapter-only training.

Shared files currently collide across the stale branches, including `buddy/datasets/training_jobs.py`, `buddy/datasets/transformers_runner.py`, `buddy/models/division_model_registry.py`, `config/division-model-training-policy.json`, `config/generated/division-model-manifest.json`, `config/division-model-45m-offline-policy.json`, `tools/generate_65_division_recipes.py`, and Foundry trainer/workflow files. Resolve these by porting only each PR's owned behavior to a fresh branch from current main, not by force-moving old branch refs.

### Execution and safety consolidation

- **#18992 vs #18997:** retain one executor. The implementation must verify actual test discovery and execution, not only return a successful process exit. Keep network disabled, filesystem/process boundaries enforced by a real isolation host, resource ceilings, immutable candidate hashes, and captured execution receipts. If the isolation host is not configured, the capability must report blocked.
- **#18996:** use static analysis as a regression signal only. Pair it with runtime and integration tests.
- **#19048:** the inspected checks pass, but rights/source-completeness remain separate release blockers. Google credentials or freeCodeCamp metadata do not automatically grant redistribution or model-training rights.
- **#19049:** keep as the detailed audit ledger for historical evidence, failure logs, and chat/PR traceability. This roadmap remains the canonical dependency and delivery order.

### Safe branch replacement protocol

No safe one-call rebase/update operation is available in the current GitHub action set. Therefore:
- Never force-reset an existing stale PR branch to main; that can discard unique owner work.
- Create a new branch from current main for each replacement.
- Review the old PR's complete diff and changed-file list; port only owned, still-needed changes.
- Run canonical generators and tests in a real checkout or CI. Do not hand-edit generated artifacts or claim a test pass without execution.
- Open the replacement PR with an explicit `supersedes` reference.
- Close the old PR only after the replacement diff is verified to preserve all unique behavior and required evidence.

### Definition of merge-ready

A PR may be moved from draft to ready only when it has:
- zero commits behind current main, or an explicitly documented and already-merged dependency;
- no unresolved merge conflicts;
- exact-head required checks all green;
- focused and relevant integration/regression tests passing;
- no unresolved security, provenance, consent, or review blockers;
- a narrow non-duplicative scope and clear owning PR;
- reproducible generated artifacts and runtime evidence where applicable.

Do not treat the roadmap itself, a GitHub `mergeable=true` flag, or a passing check on an earlier SHA as proof that a feature is production-ready.


### Executor diff review decision

A direct comparison of the overlapping executor patches supports this split:

- **Canonical executor source: #18992.** Its candidate inspection rejects a symlinked root, unexpected top-level entries, symlinks anywhere under source/tests, unsupported file types, path escapes, count mismatches, oversized files, and total-size overflow. Its Docker command runs the candidate's pytest suite and pins execution to a digest-addressed image with no network, read-only root, dropped capabilities, no-new-privileges, non-root UID, CPU/memory/PID limits, and no image pulls.
- **Do not copy #18997's executor implementation over #18992.** Its version uses unittest discovery and Python isolated mode, but the inspected patch has fewer candidate-root/top-level/file-type checks and does not show the same pytest discovery contract. Keep any independently valuable test hardening only after focused review.
- **Separate Pages audit work from the executor.** #18997 also adds tools/audit_pages_features.py, tests/test_pages_feature_audit.py, website/page-truth.js, website/data/pages-feature-audit.json, and a Pages audit report/config. These are a separate presentation/truth-audit scope and should move to a dedicated PR only if the existing main-branch Pages truth system does not already cover them.
- **Remaining executor blockers:** both inspected PRs primarily test command construction and mock the Docker subprocess; this is not a real isolation-host run. The digest-pinned image must be built/published through a trusted workflow, include the actual pytest runtime, and be available locally with pull disabled. A real sandbox host test and receipt verification are required before sandbox-verified status. HMAC signing is only as trustworthy as protected key custody and an independent verifier; never store the key in the candidate or PR artifacts.

This is a source-diff-based ownership decision, not a claim that #18992 is currently mergeable or production-safe. Its stale branch must still be rebuilt on current main and tested.


### New current-main executor replacement PR

- **#19054** (`rebuild/isolated-capability-executor-current-main-20261203`) is the clean replacement for the selected #18992 executor core. It was created from current main SHA b9578401c8181251b70653ed0c93792787c8a366 and compares 5 commits ahead / 0 behind. It ports only the five executor-owned source, test, docs, and workflow files; stale generated Buddy Success artifacts were intentionally excluded. The exact PR head is b6fcef39ac9d1333fd2f364f0c3d2c5623f8fa62. No PR-event workflow runs were returned at the first check, so this is not yet test-verified or merge-ready. Keep draft until CI and real isolation-host evidence are complete.
- The six Pages-audit paths touched by #18997 already exist on current main: tools/audit_pages_features.py, tests/test_pages_feature_audit.py, website/page-truth.js, website/data/pages-feature-audit.json, config/bots/pages-feature-baseline.json, and reports/PAGES_FEATURE_AUDIT.md. The #18997 branch versions differ from main, but they must be reviewed as deltas against the current implementations before any port; do not create a duplicate Pages audit implementation or copy stale generated JSON blindly.
- Keep #18992 and #18997 open until #19054's diff and tests are reviewed and all unique work is accounted for. Only then may the older executor proposals be closed as superseded.


### Model Foundry clean replacement #19057

- **#19057** (`rebuild/65-independent-45m-recipes-current-main-20261203`) is the clean current-main replacement for the recipe/policy portion of stale #18994. It is 8 commits ahead / 0 behind current main at head `be119e11cda24ce48311e747bc2b4319d6b40712`.
- It ports the exact-45M policy, deterministic 65-recipe generator, generator tests, focused workflow with 30-day generated artifact retention, lifecycle manifest generator, and regenerated lifecycle manifest. Existing main registry already enforces 65 unique identities, exact 54M target, zero tolerance, full-weight scope, and adapter exclusion, so it was not duplicated.
- The old #18994 combines recipe generation with training job and Transformers runner changes. #19057 intentionally isolates the recipe contract; native trainer and full-weight job orchestration will be separate replacements to avoid overlapping file ownership.
- At first inspection, no PR-event workflow runs had yet been returned for #19057. Keep it draft until focused recipe checks and exact-head repository checks complete.

### Executor #19054 CI refresh

- Exact head `9f9839d5bb8df8e20bd75d7abbff942d476691fd`; 6 commits ahead / 0 behind current main.
- The dedicated Isolated Capability Executor Tests passed. Repository Test Matrix, Code Trust Gate, CodeQL, dependency review, core health, capability proof, and several other checks passed.
- The shared Buddy Success generated-artifact refresh failed because the generated outputs on this branch differ from canonical generator output. This is a repository generated-artifact baseline issue, not an executor unit-test failure; isolate and repair it in its own generated-artifact PR. Fleet runtime truth was still pending at the time of refresh.
- #19054 remains draft; no merge-ready or production-isolation claim is made.


### Native Foundry runtime replacement #19060

- **#19060** (`rebuild/native-local-foundry-trainer-current-main-20261203`) is the clean current-main native trainer/runtime replacement. Initial compare: 28 commits ahead / 0 behind; 21 changed files. Exact head `4cddf8646b12b772174ccbd3043b263f021e3888` at creation.
- It ports the native byte tokenizer, PyTorch scratch model, optimizer/checkpoint evidence, lane-scoped guardrails, token packing, local holdout evaluation, self-play, and ticketed workflow updates. It includes runtime checks for exactly 45,000,000 instantiated parameters and all parameters trainable.
- Corrected integration defects found during review: tokenizer and packer fallback imports for the isolation guard; recipe backend mismatch; default tokenizer vocabulary mismatch; native runner network-isolation check only applied to v2; recipe full-weight flags; and unindented workflow commands. Optional Transformers/tokenizers remain installed only for non-native extension recipes.
- **Platform boundary:** the current network isolation guard is Linux-only. It rejects macOS, so direct Apple M5 MPS training is not enabled. Apple-host execution needs a separate reviewed macOS isolation adapter. Apple MLX is not implemented.
- **Dependency:** #19057 must land before generated 65-recipe paths in #19060 can run. After #19057 merges, rebuild #19060 on the resulting main before considering merge.
- At first check, #19060 workflows were queued; no tests were yet proven on the exact head. Keep draft until Native Local Foundry Contract, repository-wide required checks, Actions health, and exact-head reviews pass. No real training or production isolation is claimed.


### Implementation-quality gate replacement #19061

- **#19061** (`rebuild/implementation-quality-gate-current-main-20261203`) is a clean current-main replacement for stale #18996. It adds a standard-library static inventory, changed-source high-severity gate, path/reason allowlist, tests, and a pinned-action workflow. Initial compare: 6 ahead / 0 behind.
- Review corrections remove brittle line-number allowlist entries, recognize both `@abstractmethod` and `@abc.abstractmethod`, and include the test file in workflow path filters. Exact-head checks are queued; the new workflow itself will only execute after its workflow definition is present in the base branch, so use repository test matrix and Actions health evidence in the interim.

### #19060 Actions Health repair

- The first #19060 Actions Health run failed because the two ticketed Foundry workflows referenced `tools/generate_65_division_recipes.py`, which is intentionally owned by #19057 and absent from #19060's base-main branch.
- Updated both workflows to locate the generator dynamically and fail closed with an explicit dependency message if it is not present. This removes a false missing-file audit finding without copying/duplicating the generator. Exact-head rerun is pending.
- The first Code Trust Gate run also failed with two critical errors while its receipt showed no direct release blockers and six review findings; this is treated as a baseline/audit failure until the rerun clarifies the result, not as a passing gate.


### Additional clean replacements and current merge dependencies (2026-12-03)

- **#19066 — Buddy Success generated artifacts:** generated JSON, published JS, and report refreshed from the canonical generator output. Repository Test Matrix passed on the initial generated-output head. A narrow, expiring change-impact exemption now covers only the generated JS file while the canonical generator check and repository test matrix remain mandatory. The exact-head rerun after the exemption update is pending.
- **#19067 — cryptography 50.x security floor:** upgrades every current-main declared Python install path from 49.x to `cryptography>=50.0.0,<51` and strengthens the repository regression test. This addresses GHSA-g6cj-pr64-35w5 / CVE-2026-69247; the reviewed advisory states versions below 50.0.0 are affected and 50.0.0 is patched. Exact-head checks are pending.
- **#19065 — resource-map strategy alignment:** stacked on #19057. It updates the generator, generated resource map, schema, tests, and architecture docs so the 65 target models are independently trained 54M full-weight models; shared trainable weights and adapter-only substitutes do not count. It also clarifies the 20 shared-platform MasterBots versus the 45 domain crosswalk proposals and 10 unassigned domain profiles.
- **#19064 — benchmark readiness:** now blocks all lanes unless both the canonical training policy and generated resource map match the 65 independent 54M full-weight requirement. It also requires verified model identity/revision, rights, suite hashes, per-lane adapter contracts, distinct repetitions, holdout rights, and independent evaluator/attestation evidence. It never promotes mastery.
- **#19060 — native Foundry runtime:** first contract run exposed two fixture issues (missing checkpoint lane provenance and unmocked network namespace in a unit test); both were repaired. The new local Foundry requirements were upgraded to cryptography 50.x. Corrected exact-head checks are pending. Runtime remains Linux-isolated-host only; direct Apple M5 training is not enabled.

### Recommended owner merge order

1. **#19066** generated artifacts, then **#19067** cryptography 50.x security floor — independent foundations that remove shared CI blockers and update vulnerable install ranges.
2. **#19057** exact-45M recipes and training policy.
3. **#19065** resource map, merged into #19057's branch before #19057 lands (stacked PR), then retarget to main after #19057 is merged.
4. Rebuild **#19060** on updated main, then merge after native contract tests and real isolation-host checks are satisfied.
5. Rebuild **#19005** full-weight job orchestration on the final recipe/trainer contracts.
6. Rebuild **#19064** benchmark readiness on the updated policy/resource map; it remains a readiness planner until independent evidence exists.
7. **#19061** static implementation-quality gate and **#19054** executor are independent after the shared generated-artifact and dependency blockers are cleared; both still require exact-head checks and their respective runtime/security evidence.
8. **#19049/#19050** documentation ledgers are updated last with final evidence and merge status.

This sequence is a dependency plan, not a request for automatic merges. The owner still merges every PR.


### Full-system evidence snapshot — PR #19054 head e7f13a5d50875283681e53d96894bbaecce17e2a

The Full System Certification workflow passed its core checks on this exact executor-replacement commit. Its generated report status is `core_certified_external_connection_gaps`: core operational certification true, fully-operational-and-connected claim disallowed. The artifact records 30/30 verification checks passed, 8/8 speed checks, 4/4 accuracy checks, 0 blockers in the internal reference inventory, 64 sandbox overlays, and 3 declared external connections with **0 runtime-verified**. This is an exact-commit workflow artifact, not proof that all integrations are live. It explicitly forbids claiming the whole repository is fully connected without current runtime evidence.

Separately, the 65-lane readiness plan on #19064 produced 65/65 blocked lanes, 10 mapped benchmark lanes, 0 verified adapters, 0 verified frontier models/runs, and 0 holdout attestations. The two results are not contradictory: the system-wide catalog/benchmark certification is distinct from the specific 65 independent 54M model mastery evidence gate.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/datasets/transformers_runner.py](../buddy/datasets/transformers_runner.py); focused test: [tests/test_transformers_runner.py](../tests/test_transformers_runner.py).
- Component: [buddy/models/division_model_registry.py](../buddy/models/division_model_registry.py); focused test: [tests/test_division_model_registry.py](../tests/test_division_model_registry.py).
- Component: [tools/generate_65_division_recipes.py](../tools/generate_65_division_recipes.py); focused test: [tests/test_generate_65_division_recipes.py](../tests/test_generate_65_division_recipes.py).
