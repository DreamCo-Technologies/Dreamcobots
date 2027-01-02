# Root-Cause-First Repository Recovery Register

**Snapshot:** 2026-12-22  
**Repository:** `DreamCo-Technologies/Dreamcobots`  
**Recovery scope:** Open PRs reviewed across `DreamCo-Technologies/Dreamcobots`, `ireanjordan24/Dreamcobots-frontier-trust`, and `DreamCo-Technologies/dreamco-swift-platform`.

## Operating rules

1. Group failures by shared root cause, not by PR number.
2. Prefer one canonical repair on a fresh branch from current `main`; avoid duplicate implementations on stale branches.
3. Re-run the focused test, affected integration tests, security checks, Code Trust, Repository Test Matrix, and relevant certification gates on the exact resulting SHA.
4. Keep all owner-isolation, RLS, consent, secret-scanning, training authorization, and private-holdout gates fail-closed. Never repair a failing gate by weakening it.
5. A cancelled, skipped, `action_required`, missing, or stale workflow is not a pass.
6. A passing contract test is not proof of model training, deployment, or production readiness.
7. Do not merge or deploy from this recovery branch. Open a reviewable PR and wait for exact-head checks and review.

## Efficiency order

| Priority | Root-cause family | Why this order | Canonical repair / validation |
|---|---|---|---|
| P0 | Secrets and authorization boundaries | Potential credential exposure and unsafe authorization have highest impact | Secret inventory without printing values; classify fixtures vs live credentials; owner-driven revoke/rotate if genuine; verify scanning and approval-before-side-effect tests |
| P0 | Tenant isolation and PostgreSQL RLS | Cross-user data exposure risk | Fix test-role bootstrap, policy predicates, transaction setup and owner-boundary tests; retain negative spoofing tests |
| P0 | Training authorization and holdout separation | Prevents unauthorized or contaminated training and false learning claims | Bind each run to approved target, dataset, split, compute ticket and evaluator-only holdout; require receipts and fail-closed checks |
| P1 | Code Trust / change-impact evidence | Shared gate affects many PRs | Deduplicate source mappings; require relevant focused tests for changed executables; verify changed test paths and evidence receipts |
| P1 | Formatting / typing / lint | Cheap, repeatable failures across many PRs | Apply formatter/import sorting and precise exception types; validate changed files and full governed suite |
| P1 | Generated artifacts / catalog drift | Stale generated evidence causes repeated failures | Run canonical generators once, verify deterministic output, commit generated artifacts with their source changes |
| P1 | Dependency manifests / environment reproducibility | CI-only import failures | Declare dependencies in the owning environment manifest; validate clean environment install and import audit |
| P1 | Certification / benchmark prerequisites | Downstream failures are symptoms when upstream receipts are absent | Repair prerequisite evidence producers first; do not synthesize receipts or skip blocked stages |
| P2 | GitHub API rate limits / Actions health | External transient failures can fan out across workflows | Add bounded backoff, cache/reuse, explicit retry budgets and rate-limit-aware status; never convert 403 into success |
| P2 | Docs / Pages inventory drift | Lower safety impact but frequent stale evidence | Correct source inventory and exclusions, regenerate indexes, run link and regression checks |
| P2 | Legacy branch divergence / supersession | Re-testing obsolete heads wastes capacity | Close/mark superseded where confirmed; port only unique, still-needed changes to fresh main-based branches |

## Evidence-backed root-cause groups

### RC-01 — Secret detection and credential hygiene
- Evidence: PR #20131 reported 51 scanner findings across 47 fingerprint/location groups.
- Related earlier findings: PR #20008 contained a secret-like test fixture and incomplete secret-pattern coverage; PR #20125 contained another secret-like fixture.
- Required work: inspect only fingerprints and file/line metadata in shared reports; do not copy secret values into issues, comments, or logs. Determine whether each item is a synthetic fixture or an actual credential. If real, the credential owner must revoke/rotate it and history cleanup must be reviewed. Add coverage for GitHub tokens, bearer credentials, and standard `sk-` patterns where missing.
- Current-main check: `buddy/capabilities/task_store.py` defines redacted detection for AWS access keys, GitHub token families, bearer tokens, `sk-` service keys and private keys; the shared classifier is used by the reasoning engine. This suggests the earlier pattern-coverage gap has been addressed in current main. The 51 findings on #20131 still require fingerprint-only triage and cannot be assumed false positives.
- Status: **PARTIALLY RESOLVED — scanner findings still require triage**.

### RC-02 — PostgreSQL RLS and tenant/owner isolation
- Evidence: PRs #20131, #20055 and #19673 showed owner-isolation/RLS failures; #19098 had historical passing owner-isolation checks but is extremely stale.
- Required work: reproduce with the actual CI database role and transaction lifecycle; verify policy predicates and test bootstrap. Keep cross-owner read/write and spoofed-owner rejection tests. Do not relax RLS to make tests pass.
- Status: **OPEN — high-risk integration repair**.

### RC-03 — Training authorization, runtime truth and private holdout
- Evidence: PRs #18996 and #18997 failed fleet/runtime truth checks; PRs #19100 and #19102 contained older holdout-related passing checks, but their branches are stale. PR #18937 describes synthetic curriculum and experimental trainer boundaries and explicitly does not establish production graduation.
- Required work: validate the 120 independent targets without collapsing 65 MasterBots and 55 Domain Models. Each actual training run needs a separately registered evaluator-only holdout, approved compute, tokenizer evidence, nonzero loss/gradients, pre/post weight SHA delta, and evaluation receipt. Preserve `SPECIFIED_NOT_TRAINED` and `PLANNED_PATHS_NOT_CREATED` where evidence is absent.
- Status: **OPEN — evidence and runtime validation required**.

### RC-04 — Change-impact mapping and Code Trust
- Evidence: PR #20114 added focused mappings for reverse-engineering builder and inspection script; PRs #19097 and #12082 exposed stale/duplicate mapping assumptions. Current `main` policy blob `2563d01502abddc448f0a8186e478a9cd68dd65a` currently has 83 mappings, 170 unique source references, and no duplicate source entries. Current test file `tests/test_change_impact_test_policy.py` checks mapping uniqueness and explicit ownership.
- Required work: treat historical duplicate-source failures as resolved only where current-main tests confirm it. Investigate the remaining route/test ownership assertions on the exact current head; never delete mappings or reduce evidence requirements to silence failures.
- Status: **PARTIALLY RESOLVED ON CURRENT MAIN — exact-head verification required**.

### RC-05 — Formatting, lint and typing
- Evidence: PR #20116 Safe Formatter failed with nine files; PR #20055 had a formatter failure; PR #18920 reported Ruff TRY004.
- Required work: run the repository's pinned formatter and linter, fix source-level issues, and preserve test coverage. For invalid input types use the correct exception type where contractually appropriate.
- Status: **OPEN — batchable low-cost repair**.

### RC-06 — Dependency declaration and reproducible environments
- Evidence: PR #18975's Repository Test Matrix failed because imports `fastapi`, `pydantic`, `services`, and `training` were not recognized as declared environment dependencies/packages.
- Required work: distinguish third-party dependencies from repository-local packages; update the owning manifest or package-discovery configuration; verify in a clean CI-like environment.
- Current-main check: `reports/CAPABILITY_WORKBENCH_VALIDATION.md` records pandas, snowballstemmer and cryptography declared in the optional tools environment manifest, with 36 supervised-suite tests and 45 page/prospectus/runtime regression tests passing. The older failures are resolved for that dependency set on the documented current-main snapshot; other import families still need owner-specific checks.
- Status: **PARTIALLY RESOLVED — remaining manifest owners require audit**.

### RC-07 — Generated catalog and Pages evidence drift
- Evidence: PR #18995 reported search inventory count mismatch (1,120 expected vs 1,101 generated) and a missing supplemental record. PR #18975 reported `revenue.html` regressing from working to stub. PR #18908 described curriculum files incorrectly entering public resource inventory.
- Required work: establish one canonical generator and source inventory; correct legitimate exclusions; regenerate once; compare deterministic output and regression evidence. Never change expected counts to hide missing records.
- Current-main check: `reports/CAPABILITY_WORKBENCH_VALIDATION.md` reports a refreshed 224-page audit (216 wired, one partial, seven server-dependent stubs, zero broken) and says shared controls reach every HTML page. This supersedes the historical 205/223 and 226/227 counts for that documented snapshot. Keep server-dependent stubs accurately labeled and rerun the current canonical generator/checks.
- Status: **HISTORICAL COUNT DRIFT RESOLVED ON DOCUMENTED MAIN SNAPSHOT — ongoing regression guard required**.

### RC-08 — Certification prerequisite evidence
- Evidence: PR #19097's Full System Certification output listed missing evidence across manufacturing, maximum sandbox, ontology, repository connections, runtime smoke, sandbox runtime, speed/accuracy, unified bots, value discovery, verification and work benchmarks.
- Required work: trace each missing receipt to its producer and make upstream prerequisites run in dependency order. Keep certification blocked until evidence is real and exact-SHA-bound.
- Status: **OPEN — upstream producer work required**.

### RC-09 — GitHub API limits and workflow infrastructure
- Evidence: PRs #20131, #20055 and #18920 showed CodeQL/API rate limiting; PR #20128 and #20126 had action-required checks rather than executed results; PR #19097 had Actions Health failure.
- Required work: identify rate-limited endpoints, add bounded backoff/caching where supported, and rerun after limits recover. Keep rate-limit outcomes explicit; do not map them to success.
- Status: **OPEN — infrastructure hardening and controlled reruns**.

### RC-10 — Legacy branches, superseded work and mergeability
- Evidence: the inspected older PRs #18993, #18917, #18938, #18937, #18908, #18916, #18211, #12082, #469 and #682 were all divergent from current `main` by thousands of commits. PR #19282 was marked superseded by #19310; #19096 was superseded by #19163. Some had `action_required` workflows or missing current-head runs.
- Required work: do not attempt bulk merges or blind rebases. Extract unique still-needed changes, compare against current main, and port them to a clean branch with fresh tests. Close/label duplicates only after confirming all unique behavior and evidence is preserved.
- Status: **OPEN — reconciliation queue**.


### RC-11 — Frontier claim requires measured sandbox-soak evidence
- Evidence: PRs #14397, #13176 and #13195 failed the strict frontier-claim gate because config/generated/sandbox-24h-tick.json (planned — not in the repository yet) and `reports/SANDBOX_24H.md` were missing; the claim remained `incomplete_or_unproven`.
- Required work: produce real timestamped soak ticks and a reproducible report from the authorized sandbox runner, bind evidence to the exact commit and environment, and keep the claim non-claimable until the full soak is complete. Never create placeholder receipts or weaken the four-gate claim contract.
- Status: **OPEN — real sandbox evidence required**.

### RC-12 — Pages feature inventory stale against actual HTML sources
- Evidence: PRs #13176 and #13195 reported `website/data/pages-feature-audit.json` at 205 pages while the checked-out source tree contained 223 HTML pages; the feature-audit regression tests failed.
- Required work: run the canonical Pages feature audit/generator against the full source tree, reconcile the 18-page difference, and update nav/page truth only from actual source evidence. Verify all generated reports and tests together.
- Status: **OPEN ON THOSE HISTORICAL HEADS — refresh current-main state before repairing**.

### RC-13 — Dependency audit manifest gaps recur across product areas
- Evidence: PRs #18975, #476, #13176 and #13195 reported undeclared imports. One repeated group was `cryptography`, `pandas`, and `snowballstemmer`; another was `fastapi`, `pydantic`, `services`, and `training`.
- Required work: map each import to its actual owning package/environment, declare third-party dependencies in the correct manifest, and register local packages using the supported package-discovery mechanism. Validate clean installs and do not add local module names as pip dependencies.
- Status: **OPEN — consolidate by manifest owner, not by PR**.

### RC-14 — Security/route changes must not be promoted without runtime and claim evidence
- Evidence: PRs #13176 and #13195 passed Code Trust and CodeQL but failed Repository Test Matrix, Fleet Runtime Truth, Buddy Actions Test Lab, and Frontier Claim Trust. This is an important example of security scan success not implying full release readiness.
- Required work: preserve auth/session and allowlist protections, repair test/integration failures independently, and require runtime/claim evidence before promotion. No provider call or paid model route should occur without the approved caller identity and per-request policy.
- Status: **OPEN — exact-head integration validation required**.

### RC-15 — Conversation-derived governance artifacts need privacy review
- Evidence: PR #17173 explicitly requires sanitization of conversation-derived checklists before merge.
- Required work: keep only technical project decisions and evidence requirements; remove personal, family, health, financial, contact, credential, and other private information. Review the full diff before any merge consideration.
- Status: **OPEN — mandatory privacy review**.

### RC-16 — Frontier claims, payments and external actions need separate authorization
- Evidence: PR #730 includes merchant processing and revenue-share logic; PR #830 describes navigation, reservation and consequential external action architecture; PR #13195 changes API authentication defaults. These are high-impact surfaces and remain draft/failed/stale on their inspected heads.
- Required work: separate policy/architecture from live provider execution; require explicit user authorization, identity, permission checks, audit logs, and provider-specific compliance. Never infer live payment, reservation, navigation, or account-control capability from a plan or UI.
- Status: **OPEN — security/product review and current-head tests required**.


### RC-17 — Actions Control Center and repository audit contract drift
- Evidence: PR #16913 failed an Actions page assertion (expected 112, actual 111) and Keep Green; PR #13278 failed the Command Center Data Contract. PR #474's historical Repository Test Matrix, Actions Test Lab, and Code Trust checks failed.
- Required work: compare the page/test contracts with current generated inventories; correct source/test drift in the canonical owner; preserve distinct loading, error, disconnected and empty states, and keep restart actions scoped to failed tasks only.
- Current-main check: capability validation reports the canonical dependency and page audit generators were refreshed; no fresh Actions Control Center run was performed as part of this triage. Keep the old assertion mismatch historical until current-main reproduction proves it remains.
- Status: **UNVERIFIED ON CURRENT MAIN — reproduce before repair**.

### RC-18 — Shared controls and Pages inventory coverage
- Evidence: PR #13278's Repository Test Matrix failed because `website/buddy-live-demos.html` lacked the shared repository controls. PRs #13176/#13195 and #14849 showed historical 205-vs-223 Pages audit drift; PR #8925 later showed 226-vs-227 drift in the same audit family.
- Required work: use the canonical shared-controls injector/validator and page feature audit, ensure every eligible page is covered, and regenerate page metadata from actual source files. Do not hardcode counts.
- Current-main check: the same capability validation report says shared controls reach every HTML page. Historical #13278/#13176/#13195 failures are not evidence of a current-main failure; rerun current checks before reopening.
- Status: **HISTORICAL DRIFT RESOLVED ON DOCUMENTED MAIN SNAPSHOT — ongoing regression guard required**.

### RC-19 — Evidence-based benchmark results must remain explicitly non-claimable
- Evidence: PR #14603 records two pinned SST-2 evaluation runs at 0.91055 accuracy with identical predictions and explicitly says `claimable false`; its Repository Test Matrix failed despite Code Trust, CodeQL and other checks passing. PR #14849 also failed Frontier Claim Trust because sandbox-soak tick/report files were absent.
- Required work: retain the evidence as a reproducible experimental result only; do not upgrade it to model mastery or frontier capability. Require independent benchmark criteria, exact model/dataset revisions, and separate sandbox/claim gates.
- Status: **EVIDENCE PRESENT, CLAIM GATE BLOCKED**.

### RC-20 — Recovery and scan systems must preserve read-only and truthful status boundaries
- Evidence: PRs #1961, #16913, #8701 and #8702 describe scan/recovery orchestration; PR #1961 had failed benchmark builder, Actions Health, Code Trust and Repository Test Matrix checks. PR #16913's audit checks passed in some runs but its Actions/Keep Green and runtime truth checks failed in others. PR #8701/#8702 had no current-head workflow runs in the retrieved evidence.
- Required work: consolidate the strongest scan/evidence lifecycle into one canonical system; preserve `found`, `proposed`, `changed`, `verified`, `blocked`, and `unknown` as distinct states; keep scan-only jobs read-only; bind findings and receipts to exact SHAs; never auto-merge, spend, train, or deploy from a scan.
- Status: **OPEN — design consolidation and current-head validation**.

### RC-21 — API auth and model-route policy need independent integration evidence
- Evidence: PRs #13176 and #13195 passed Code Trust and CodeQL but failed Repository Test Matrix, Fleet Runtime Truth, Buddy Actions Test Lab, and Frontier Claim Trust. Both branches are over 11,000 commits behind current main in the inspected comparison.
- Required work: port only still-needed identity/session and allowlist policy changes to a fresh current-main branch, then test every affected route with unauthenticated, wrong-owner, expired-session, free-route and paid-approval cases. Preserve the no-provider-call boundary until authorization succeeds.
- Status: **OPEN — security-sensitive port required**.

### RC-22 — Large historical bundles require selective porting, not wholesale merge
- Evidence: PR #14014 changes 1,575 files with very large additions/deletions and had no current-head workflow runs returned; PR #8847 changes 161 files and #830 changes 104 files, both with no current-head runs returned. These and other older branches are more than 11,000 commits behind current main.
- Required work: decompose by bounded feature and dependency, verify each unique file/behavior against current main, and port only still-needed pieces with focused tests. Keep production, payment, device, clinical, and external integration claims gated.
- Status: **OPEN — decomposition required**.

### RC-23 — Privacy review for conversation-derived artifacts
- Evidence: PR #17173 explicitly warns that conversation-derived checklists must be sanitized before merge. Its branch is more than 11,000 commits behind current main and no current-head workflow runs were returned.
- Required work: do not merge the historical artifact wholesale. Rebuild only the technical requirement traceability on a fresh branch and verify it contains no personal, family, health, financial, contact, credential, or other private details.
- Status: **OPEN — mandatory privacy review**.


### RC-24 — Current-main governed test and parser-lint failures
- Evidence: current-main commit `2e9af65074a015dcd3c126606437e98aff269dd1` had a passing PostgreSQL `conversation-owner-isolation` job, but its Repository Test Matrix failed in `governed-local-tests` because the test expected a 90-second timeout option inside the Express route after the timeout moved into `server/buddy-local-chat-adapter.ts`. The same mainline test suite had an invalid temporary `MAX_STEPS` fixture that wrote a literal backslash-n. Code Trust found one Python syntax failure in `tests/test_reverse_engineer.py` (unterminated OpenAPI YAML fixture string). Python Vibe Coding/Reverse Engineering CI also reported six Ruff TRY004 findings in `reverse_engineer/parsers/api.py`.
- Repair PR: **#20133** changes tests to assert timeout at the local adapter boundary while retaining route abort/disconnect checks; fixes both malformed Python fixtures; changes invalid parser-container exceptions to `TypeError`; adds tests for invalid OpenAPI/HAR container types.
- Status: **REPAIR SUBMITTED — awaiting exact-head CI**. Do not call this resolved until focused tests, Code Trust, Repository Test Matrix and lint pass on PR #20133's latest SHA.

### RC-25 — Full System Certification lacks real sandbox/runtime evidence
- Evidence: current-main Full System Certification on the inspected commit reports `canonical_sandbox_runtime_evidence`, `maximum_sandbox_matrix`, missing `maximum_sandbox`, `runtime_smoke`, `sandbox_runtime`, `speed_accuracy`, `verification`, `production_runtime_smoke`, `production_verification`, and `trusted_code_static_audit`. The canonical `user-money-map.json`, `sandbox-24h-tick.json`, `sandbox-24h-history.json`, `SANDBOX_24H.md`, maximum-sandbox matrix and live-user readiness receipt are absent from current main.
- Required work: identify the authorized sandbox inputs and runtime owner; do not invent a money map, soak ticks, benchmark outcomes or production receipts. A real 24-hour soak requires the canonical prerequisite data and an authorized sandbox run. Keep release status blocked until exact-SHA-bound evidence exists.
- Status: **OPEN — genuine sandbox and runtime execution required**.


### RC-26 — 120-target Foundry implementation and evidence tests are split across stale PRs
- Evidence: PR #19437 is the implementation for 120 independent targets; #19518 is a test-only follow-up that explicitly says it should be folded into #19437. Both are stale/non-mergeable (approximately 2,828 and 1,862 commits behind current main respectively). #19518's native training recipe, target independence, and 65-division recipe contract checks passed historically; its generated-artifact refresh check failed. #19437's Code Trust, Repository Test Matrix, and Full System Certification failed; Fleet Runtime Truth and the native local-foundry contract passed on that old head.
- Spec conflict: these historical PRs describe 45M targets. The current user-approved MasterBot specification is **54,342,144 parameters** (vocab 32,000, hidden 512, 12 layers, 8 heads, FFN 1,376), while preserving exactly 65 MasterBots plus 55 Domain Models. Do not carry the obsolete 45M target size forward.
- Required work: create one fresh-main implementation branch, port only still-needed trainer/catalog behavior from #19437, fold in the unique regression tests from #19518, update the architecture contract to the approved parameter count, and preserve private holdout, signed compute approval, tokenizer, loss/gradient, pre/post weight SHA, and evaluation receipt gates.
- Status: **OPEN — consolidate implementation and tests on fresh main; no training evidence implied**.

### RC-27 — Bootcamp curriculum and Command Center readiness are duplicate overlapping deliveries
- Evidence: draft #19477 adds a 44-file G0–G6 curriculum/Command Center foundation; #19519 adds the Command Center readiness projection and overlaps its workflow, docs, data generator, app, and tests. #19519 passed its proprietary bootcamp/documentation and command-center data-contract gates but failed Repository Implementation Quality Gate; #19477 has no current-head workflow run. Both are stale/non-mergeable.
- Required work: retain one canonical curriculum foundation and one readiness projection, port them to current main, preserve private-holdout loader isolation and actual evidence-bound readiness statuses, and keep curriculum/recipes distinct from trained model evidence.
- Status: **OPEN — consolidate #19477/#19519; no duplicate merge**.

### RC-28 — Fleet runtime audit and hand-written evidence overlap with mixed success-program bundle
- Evidence: #19529 explicitly overlaps `tools/fleet_runtime_audit.py` and `tests/test_fleet_runtime_audit.py` with #19515 and #19530. #19529 has no current-head workflow run. #19515 is a 32-file, ~60k-addition mixed bundle with no current-head run; its own description says to split Media Studio consent/disclosure, generated artifacts, and CI/fleet work.
- Required work: port the hand-written evidence requirement and the empty-folder false-positive correction together on one current-main branch. Keep TESTED readiness dependent on authored, exact-SHA test evidence; do not let generated receipts or empty folders imply tested status.
- Status: **OPEN — one fleet audit repair, separate from unrelated Media Studio/generated-content work**.

### RC-29 — Recovery ledger duplication
- Evidence: #19621 adds a separate repository future plan/recovery ledger, but its historical checks failed in the folder audit, Repository Test Matrix and Code Trust. It overlaps the root-cause recovery register introduced in #20132.
- Required work: use #20132 as the canonical root-cause-first register; selectively port any unique source links or historical provenance from #19621 after validating them. Do not create parallel competing ledgers.
- Status: **OPEN — deduplicate into #20132 only where content is unique and verified**.

### RC-30 — Specialist dispatch policy is sound but old integration checks failed
- Evidence: #19418 adds pinned, production-verified specialist targets, immutable commit SHAs, payload limits and `NOT_EXECUTED` until execution receipts exist. Its Fleet Runtime Truth, fault-tolerant runtime and several quality/review gates passed on the old head; Code Trust and Repository Test Matrix failed, including the conversation owner-isolation integration test in the real-estate buyer storage path. It is approximately 2,828 commits behind current main.
- Required work: preserve the fail-closed dispatch design, port it to current main, repair the actual owner-context/storage failure, and test wrong-owner, missing-approval, unpinned SHA and no-execution cases. A GitHub dispatch acceptance response must not be called task success.
- Status: **OPEN — security-sensitive fresh-main port and integration test**.

### RC-31 — Sanitized telemetry preview has useful privacy controls but incomplete readiness
- Evidence: #19438's privacy/security, implementation quality, production closure, CodeQL and dependency checks passed on its historical head; Repository Test Matrix and Full System Certification failed. It is mergeable according to GitHub metadata but is still approximately 2,828 commits behind current main.
- Required work: retain the aggregate-only export contract (no raw prompts, customer records, secrets, logs, weights or checkpoints), port only if the feature is still needed, then rerun all current-main tests and certification. Do not treat metadata mergeability as readiness.
- Status: **OPEN — optional feature port after core recovery work**.

### RC-32 — 65-division bootstrapper is dependent on superseded Golden Division foundation
- Evidence: draft #18951 depends on #18948 and #18965 and has only historical `action_required` checks. Its base is more than 6,000 commits behind current main.
- Required work: do not port the bootstrapper independently. Reconcile only if the current 65-division registry still lacks the required non-overwriting bootstrap behavior after checking current main.
- Status: **HISTORICAL / DEPENDENCY CHECK REQUIRED**.


### RC-33 — MasterBot architecture decision and per-model parameter contracts are inconsistent
- Current-main evidence: `config/model-architecture-decision.json` remains `OWNER_DECISION_REQUIRED`; its later user-specified MasterBot topology (vocab 32,000; hidden 512; 12 layers; 8 heads; FFN 1,376) computes to **54,342,144**, while the registered target remains **45,038,208**. The training gate correctly blocks optimizer execution while these conflict.
- User-approved requirement: the **65 MasterBots** use the 54,342,144-parameter topology. Preserve exactly 65 MasterBots plus 55 independent Domain Models. Do not silently assume the 55 Domain Models must use the MasterBot topology; the existing 45,038,208 Domain Model contract must remain separately identified until independently changed.
- Candidate reference: draft PR #20057 contains a broad 92-file/167-commit architecture migration that separates 54,342,144 MasterBots from 45,038,208 Domain Models, including per-target recipe generation, registry changes and tests. It also overlaps reverse-engineering and bootcamp work and is not a safe merge unit.
- Phase 1 submitted as draft PR **#20134**: resolves the architecture decision record and tests while deliberately keeping optimizer execution blocked. Main remains unchanged until that PR is reviewed and merged.
- Required work: decompose #20057 into focused current-main PRs: (1) canonical architecture decision + 65 MasterBot registry/runtime contract; (2) class-specific 120-target recipe generation, checkpoint verification and training gate; (3) bootcamp/benchmark projections. Keep optimizer execution blocked until all registry, tokenizer, recipe, runtime tensor-count and tests agree. Runtime parameter count remains `NOT_MEASURED_NO_VERIFIED_MODEL_INSTANCE`; no training is claimed.
- Status: **P0 — canonical architecture migration required; #20057 must not merge wholesale**.

## Current-main reconciliation notes

- The root-cause register is intentionally updated when later mainline evidence disproves an old PR-branch failure. Historical failures remain in the record but are not treated as current blockers without reproduction.
- Current-main report `reports/CAPABILITY_WORKBENCH_VALIDATION.md` records: 224 Pages, 216 wired, one partial, seven server-dependent stubs, zero broken; all HTML pages have shared controls; pandas, snowballstemmer and cryptography are declared in the optional tools manifest; 36 supervised tests and 45 regression tests passed. The report also says browser binary installation was unavailable and a build subprocess hit a local tsx IPC socket restriction, so those are not claimed as passed.
- Current-main `buddy/capabilities/task_store.py` includes GitHub token, bearer, `sk-` service-key and private-key patterns; the earlier missing-pattern finding is therefore not automatically a current blocker. The separate #20131 scanner fingerprints still need triage.
- Current-main conversation ownership is now implemented in schema, OAuth routes and owner-scoped storage. The mainline `conversation-owner-isolation` PostgreSQL integration job passed on the inspected SHA; the remaining Repository Test Matrix failure was a stale timeout assertion in the governed test suite and is included in PR #20133. Production deployment-role verification, migration application and two-account production smoke remain unverified and are still release gates.

## PR disposition and review accounting

- The running review count reached approximately **94 distinct PRs inspected** across the three repositories in the rolling inventory. The open-PR inventory shifts when new PRs are created and the same PR can move between result pages; this is a triage/review count, not a claim that every inspected PR received complete forensic review.
- Batches 1–3 surfaced the high-frequency failures in security scanning, RLS, Code Trust, formatting, certification, API limits, and benchmark/runtime truth.
- Batches 4–10 surfaced old branch divergence, superseded PRs, change-impact policy drift, dependency manifest gaps, generated artifact drift, sandbox-soak evidence gaps, Pages inventory drift, API/model-route authorization gaps, scan lifecycle drift, privacy-review requirements, and overlapping Foundry/Bootcamp/fleet deliveries.
- No PRs were merged in this recovery pass.
- Earlier confirmed code commits remain limited to PR #20114, #20115 and #20116; their new-head checks were pending or partially failing in the last recorded verification. Do not infer that they are now green without refreshing their exact current heads.

## Next execution sequence

1. Refresh open PR inventory and exact head SHAs.
2. Reconcile P0 security and RLS findings first; do not expose credential material.
3. Verify current-main training authorization/holdout contract and fleet truth.
4. Finish one canonical Code Trust/change-impact repair and run all affected focused tests.
5. Batch formatting/lint and dependency-manifest repairs.
6. Reconcile generated catalog and Pages evidence through canonical generators.
7. Rebuild certification prerequisites and run the full matrix.
8. Port unique changes from stale branches to fresh main-based PRs; mark confirmed superseded work.
9. Retest each PR on its exact head; merge only after all required checks, reviews, and mergeability conditions are satisfied.

## Truth boundary

This register is a triage and execution-control artifact. It does not claim any PR is production-ready, any model is trained, any benchmark has passed on current main, or any historical workflow result is current. All final status changes require fresh, exact-commit evidence.


## Exact-head CI evidence update — 2026-12-22

The following findings were taken from completed GitHub Actions runs for the then-current PR heads. They are recorded as observed failures, not as current-main certification claims. Later commits to PR #20133 require fresh workflow evidence before status changes.

| Root cause | Observed evidence | Disposition |
|---|---|---|
| SSE regression assertion drift | Core Health failed one test because the assertion expected the removed literal `provider stream initialization failed`; the current SSE route emits a structured `local_model_stream_failed` code. | PR #20133 updates the assertion to the actual error contract; retest required. |
| Formatter drift in newly edited tests | Safe Formatter identified two changed test files with exact formatting diffs. | PR #20133 applies the formatter's two-file diff; retest required. |
| New Markdown catalog entries lack fail-closed defaults | Knowledge-base generation rejected newly tracked `REPOSITORY_INVENTORY.md` because the new-document path omitted `evidence_status=not_assessed` and complete catalog metadata. | PR #20133 adds complete conservative metadata for new documents and a regression test. Never default new evidence to verified. |
| Reverse-engineering test-evidence map incomplete | Code Trust reported changed parser/spec-builder/inspection sources without relevant changed-test evidence. | PR #20133 adds focused mappings to `tests/test_reverse_engineer.py` for the uncovered sources. Retest required. |
| Speed/accuracy benchmark has a real correctness miss | Full System Certification benchmark reported speed 8/8 and accuracy 3/4, with blocker `accuracy:governed_correctness`. | Keep blocked until the failed case is identified and corrected; do not lower the threshold or mark the benchmark passed. |
| Certification receipts are absent | Exact-head certification reported missing runtime smoke and verification, production runtime smoke and verification, and speed/accuracy evidence. | External/live evidence remains a release blocker. Do not fabricate receipts. |
| Fleet Pages-link regression | Fleet Runtime Truth reported one broken internal Pages link; the same run's page inventory separately reported 245 pages, 234 working, 3 partial, 8 stubs, 0 broken page classifications. | Identify the exact link and compare with baseline before changing the target. Page classification count is not a substitute for link validation. |
| PostgreSQL negative-case logs | The RLS integration logs include expected SQLSTATE 42501 denials for cross-owner writes and the explicit rejection of a BYPASSRLS role. | These denials are security assertions, not by themselves evidence of an RLS test failure. Evaluate the test assertion summary separately. |

### PR #20133 follow-up commits

- Applied exact formatter corrections to `tests/test_engineering_scan_catalog.py` and `tests/test_reverse_engineer.py`.
- Updated the SSE source-contract assertion in `tests/conversation-owner-isolation.test.mjs`.
- Added fail-closed metadata defaults and a regression test for newly catalogued Markdown sources.
- Added Code Trust focused-test mappings for reverse-engineering parser, spec-builder, and inspection sources.
- These commits have not yet been independently verified by a completed workflow run on the final updated head. Keep PR #20133 in **Repository-tested: pending** until then.


## Duplicate-PR consolidation guard — 2026-12-22

The refreshed open-PR inventory surfaced overlapping repairs that must be reconciled before any merge:

- **#20121** independently carries the new-Markdown metadata fix and reverse-engineering parser type/formatting work. Its latest branch head inspected was `605d0be0e1cff27be6287a2564ae80d6bd65cb69`; no PR workflow runs were returned for that exact head.
- **#20125** is a broader baseline-gate repair containing overlapping scan-fixture, parser, formatter, and knowledge-base generator changes. Its inspected head `0dd20b9646db42c807c86739245d778722c2defe` returned 41 checks with `action_required`, not passing evidence.
- **#20133** is the current consolidation branch for the specific current-main test, formatter, dependency, parser, knowledge-base metadata, and Code Trust mapping repairs. Its later commit sequence now has a fresh 32-check run set on head `a5af574251dff5ccc58134d2f5c605173162058a`; all 32 were queued/pending at the last poll.
- Do not merge #20121 or #20125 wholesale alongside #20133. Compare unique files and tests, retain only non-duplicate changes, and re-run checks on the final exact head. If #20133 becomes green, close or mark the duplicate PRs superseded only after their unique changes are accounted for and reviewed.

This consolidation rule prevents multiple PRs from independently editing the same canonical parser, formatter, catalog, or CI behavior.


## Redacted secret-scan triage — PR #20114 exact head

The Release Supply Chain Evidence artifact for PR #20114 head `57096c883e4506fa964952224eb73399a87165c9` reports **51 current-tree detections across 47 redacted occurrence groups**: 49 `generic-api-key`, one `private-key`, and one `aws-access-token`. The artifact deliberately redacts all secret and match values; none are reproduced here.

- Reviewed contexts show several groups are non-credential metadata: 64-character SHA-256 file/content digests in generated manifests and evidence indexes; commit SHAs and artifact metadata; and `requested_division_key` domain identifiers in the Google Bootcamp registry.
- The private-key and AWS-token rule hits occur in test files that appear to construct synthetic negative-test fixtures. They should be rewritten as runtime-assembled dummy fixtures where possible, then re-scanned.
- Other generic-rule hits occur in generated technology-radar/search/fleet/prospectus data and bot seed descriptions. These remain **manual-review-required** until each exact fingerprint is tied to a documented non-secret field or replaced at the generator/source.
- The current artifact marks all 47 groups `manual_review_required`; no finding is being auto-classified as false positive. Do not add broad path exclusions, disable the generic-api-key rule, or expose the redacted values to make the gate pass.
- If any finding is confirmed to be a real credential, treat it as exposed: revoke/rotate it, remove it from current files and reachable history as appropriate, then rerun both current-tree and history scans.

**Status:** P0 security review remains open. The 51-count is evidence from #20114's exact head, not a statement that all current-main files or secrets have been verified.


## Markdown audit path-migration defect — 2026-12-22

The current documentation-catalog run exposed a second, distinct audit-generator defect after the new-document metadata issue was addressed: the committed inventory still recorded `.github/PULL_REQUEST_TEMPLATE.md`, while the tracked file is `.github/pull_request_template.md`. The refresh tool correctly refused to discard the old audit record but lacked a case-only rename migration.

PR #20133 now migrates a uniquely matching case-folded path, preserves its checklist/evidence, records `path_migration.from/to/kind`, and fails closed if the match is ambiguous. Regression tests cover both the safe migration and ambiguous collision. The generated JSON snapshots still need to be regenerated and committed from the workflow artifact; do not mark the docs catalog green until the exact-head snapshot check passes.


## Batch 1 — ten-PR / ten-root-cause implementation update — 2026-12-22

This batch covers PRs #20132, #20134, #20133, #20135, #20131, #20114, #20115, #20116, #20128, and #20126. Code changes below are committed to review branches; a commit is not a test pass. Exact-head CI must complete before any PR is promoted.

### Ten pull requests

| PR | Exact current head at update | Implementation performed in this batch | Verification state |
|---:|---|---|---|
| #20132 | Recovery register branch | This register is the canonical batch ledger; no parallel recovery ledger created. | Documentation CI queued/pending. |
| #20134 | `119e03b22622336611d73f0b3064fe0c69100a8d` | Formatted the architecture contract, retained the approved 54,342,144 formula target, repaired shared parser and owner-isolation test fixtures, added the conservative Markdown metadata generator repair and test mapping. | New exact-head checks pending; prior failures include syntax, formatter, documentation catalog, supply-chain scan, and core tests. |
| #20133 | `f6ef1a131ffa6c5465801fff332b233f69a45b7d` | Current-main consolidation for parser/clean-room validation, declared test dependencies, Markdown catalog metadata, owner-isolation assertions, and Code Trust mappings. | Six successes were visible; most of its 32-check set was still queued/pending at last poll. |
| #20135 | `34061196376ba6b5315e84da05ea400941854663` | Implemented provider-neutral game contracts and Fortnite aggregate-metrics validation; repaired reverse-engineering test syntax and local-chat owner/timeout test source binding. | Fresh 34-check set queued/pending; do not claim Xbox execution or live game integration. |
| #20131 | `ef613515cdf9e3003c2a2f744f691a0e3873919f` | Kept the dependency bump isolated and added shared parser/owner-isolation regression repairs to its branch. | Earlier exact head had 9 failed checks; supply-chain scan found 51 detections / 47 redacted groups, CodeQL analysis failed, and the RLS workflow's SQL denials were expected while two source-contract assertions failed. New head must be rerun. |
| #20114 | `caf84426debd063842b1a1b943fcbdc86a84a828` | Fixed native-provider test formatting and nested context managers, restored executable modes for four shebang CLI scripts, repaired shared parser/owner-isolation tests, added focused mappings for safe inspection and API parser changes, and implemented bounded retries for primary/secondary GitHub rate limits with tests that reject long waits and ordinary permission denials. | Fresh 44-check set queued/pending; earlier formatter and Code Trust failures require exact-head retest. |
| #20115 | `943513088e7e5d6275c304d94af27eeb18975d0b` | Repaired shared parser syntax and owner/timeout assertions; mapped API parser changes to focused tests. | Fresh 35-check set queued/pending. |
| #20116 | `dea96922f488a888bb26b9e5558bfc0b191ccb29` | Repaired shared parser syntax and owner/timeout assertions; mapped API parser changes to focused tests. | Fresh 38-check set queued/pending. |
| #20128 | `ec4f62c347218f8c3f7ded1f795ba8ce3c8ec5ec` | No branch write made; preserve the control-plane implementation for review rather than guessing at a gated workflow. | All 39 reported checks were `action_required`; none is a pass. |
| #20126 | `3bec6c92eec8176a7d903d5e3655bcb1fff70337` | No branch write made; keep isolated branch recovery non-destructive and do not execute a rebase from an unapproved workflow. | All 39 reported checks were `action_required`; none is a pass. |

### Ten highest-impact root causes and implementation disposition

1. **RC-01 — Secret detection / credential hygiene (P0).** The supply-chain run reported 51 detections across 47 redacted occurrence groups. Values remain redacted. Each fingerprint requires manual classification; no broad exclusions, weakened scanner rules, or automatic false-positive labels are permitted. Any confirmed credential must be revoked/rotated by its owner and rescanned in current files and relevant history.
2. **RC-02 — PostgreSQL RLS / owner isolation (P0).** The integration log showed the RLS isolation test passing and expected SQLSTATE 42501 denials for cross-owner writes and BYPASSRLS roles. The actual two failing Node assertions were source-contract regressions: missing local-chat adapter binding and stale timeout assertion. The corrected test now binds `server/buddy-local-chat-adapter.ts` and checks `timeoutMs: 90_000`; the RLS policies were not weakened.
3. **RC-03 — Training authorization / private holdout / runtime truth (P0).** PR #20134 keeps the approved 54,342,144 MasterBot formula target for 65 MasterBots and separately preserves 55 domain models. Training remains unauthorized; runtime parameter count is not measured. No optimizer run, training receipt, or production readiness is claimed.
4. **RC-04 — Code Trust / change-impact mappings (P1).** Added focused source-to-test mappings for `scripts/re_inspect.py`, `reverse_engineer/parsers/api.py`, the Markdown knowledge-base generator, and Buddy game contracts on the affected branches. A generated coverage artifact and exact-head Code Trust pass are still required.
5. **RC-05 — Formatting / lint / executable file modes (P1).** Corrected the native-provider test's SIM117 nested context managers, formatted MasterBot tests, and restored 100755 mode to the four CLI files whose shebangs require executability. The new exact-head formatter runs remain pending.
6. **RC-06 — Dependency declaration / reproducible environments (P1).** PR #20133 changes CI installation to use the declared reverse-engineering and Buddy OS/learning requirement files. PR #20131's Transformers major-version bump remains separately blocked until its clean environment, import, compatibility, and security checks pass.
7. **RC-07 — Generated catalog / Pages evidence drift (P1).** Ported the conservative new-Markdown metadata generator and regression test into #20134; new documents must default to `not_assessed`. Generated catalog/index snapshots still require exact-head regeneration and validation. No evidence status may be upgraded merely because a file exists.
8. **RC-08 — Certification prerequisite evidence (P1).** Full System Certification remains blocked where runtime smoke, sandbox, verification, benchmark, or production receipts are absent. No placeholder receipts, benchmark threshold reductions, or synthetic readiness evidence are allowed.
9. **RC-09 — GitHub API / Actions infrastructure (P2).** CodeQL telemetry reported installation API rate limiting. Retry/backoff and re-run only after the service budget recovers; an API warning or missing status is not a successful security scan.
10. **RC-10 — Stale branches / superseded work (P2).** PRs #20128 and #20126 returned `action_required` for their reported check sets. Do not treat those checks as executed, merge stale branches wholesale, or run destructive branch recovery without an approved, isolated review path.

### Batch 1 merge gate

No PR in this batch is marked merged by this update. The updated branch commits require fresh exact-head CI, focused regression tests, Code Trust, security scanning, and applicable certification. Keep PRs draft/blocked where checks are queued, failed, cancelled, action-required, or missing. Continue the next batch only after recording the final exact-head outcomes for this batch.


**Head refresh:** The four rows above were refreshed after subsequent branch updates. PR #20134's latest head is `119e03b22622336611d73f0b3064fe0c69100a8d`; no workflow runs were returned for that SHA at the last poll, so its verification remains pending rather than passed.


**RC-09 implementation update:** PR #20114 now has bounded GitHub API retry handling: at most three attempts, a maximum two-second wait, explicit primary/secondary rate-limit detection, and no retries for ordinary 403 permission errors. The tests assert successful short-delay retry and fail-closed behavior for long retry windows. The latest PR #20114 head is `5e5bd5fb12015569bf5c1ac147d2505806ed8aa8`; exact-head CI has not yet been returned for this final commit.


### Test-fixture cleanup after secret-scan review

PR #20114 now rewrites several clearly synthetic test fixtures so the source tree does not contain scanner-shaped credential literals: the PEM header and AWS access-key prefix are assembled at runtime, the GitHub-token redaction fixture is assembled at runtime, and the connection secret reference / PostgreSQL approval reference use deterministic low-entropy test identifiers. These changes do not weaken the runtime redaction or approval tests. A new current-tree scan is still required; the other generated-data and identifier findings remain individually review-gated.


**Final PR #20114 head refresh:** `caf84426debd063842b1a1b943fcbdc86a84a828` preserves the executable bit on the rate-limit-aware PR triage CLI after the API retry implementation. The latest exact-head workflow result has not yet been returned.


## CI queue and exact-head polling

At the latest polling pass, the four active recovery/product PRs had these GitHub Actions counts on their exact current heads:

| PR | Checks | Completed | Queued | Running/pending |
|---|---:|---:|---:|---:|
| #20132 root-cause register | 20 | 2 | 1 | 17 |
| #20133 current-main CI repairs | 32 | 3 | 27 | 2 |
| #20134 MasterBot architecture decision | 31 | 0 | 22 | 9 |
| #20135 game companion foundation | 37 | 2 | 6 | 29 |

These counts are a point-in-time snapshot, not a final conclusion that runner capacity is exhausted. Avoid creating additional broad PRs or repeatedly changing these heads while their checks are queued. Continue polling the existing exact-head runs; if queued jobs remain stalled, inspect repository Actions capacity/concurrency before dispatching more work. No check is considered passed while queued, pending, cancelled, or absent.


## PostgreSQL RLS and benchmark diagnostics — additional root causes

- The Repository Test Matrix had two RLS jobs. The dedicated `conversation-owner-isolation` job passed after provisioning and using `buddy_app`; the `governed-local-tests` job also provisioned `buddy_app` but ran `npm run test:oauth-login` without overriding `DATABASE_URL`, so it reused the administrative connection and correctly tripped the non-BYPASSRLS guard. PR #20133 now sets that step's `DATABASE_URL` to `BUDDY_RLS_TEST_DATABASE_URL`. This preserves the security assertion and fixes the test harness.
- The Core Health exact-head log showed 48/49 governed regression tests passing. The failing route contract test expected the 90-second timeout to be declared in the Express route; the implementation correctly places `timeoutMs: 90_000` and its abort timer in `server/buddy-local-chat-adapter.ts`, while the route passes an AbortSignal and handles disconnects. PR #20133 moves the assertion to the adapter boundary and retains route cancellation checks. The SSE error assertion is separately aligned with the route's structured `local_model_stream_failed` code.
- Full System Certification's speed/accuracy artifact reported the governed-correctness suite as failed and listed 11 affected test names, but the benchmark wrapper retained no actionable error/location metadata. PR #20133 now stores only safe failure metadata (`failureType`, `code`, `location`, and exception class); it deliberately excludes expected/actual values, response bodies, and raw command output. A fresh certification run is required to identify the remaining test-level root cause without leaking test data.


## Secret-scan artifact review — exact scanned tree 2026-12-22

Artifact `release-supply-chain-evidence` from the Release Supply Chain Evidence workflow was downloaded and inspected locally. The current-tree scan artifact binds to synthetic PR merge commit `620840140b71dfbc88a63a86709718d311763785` (PR #20114 merged with base `2e9af65074a015dcd3c126606437e98aff269dd1` for CI). It reports:

- 51 findings in 47 redacted occurrence groups.
- Rule counts: 49 `generic-api-key`, 1 `aws-access-token`, 1 `private-key`.
- 18 affected paths, all present in the scanned tree.
- All 47 groups remain `manual_review_required`; no finding was auto-classified.
- The workflow's release policy remains fail-closed for any unresolved finding.

### Contextual review (no secret values copied)

The affected paths include several classes that appear to be non-credential data by source context and need an explicit safe disposition rather than blanket suppression:

- Generated SHA-256/provenance material: `study_packs/career_pathways/evidence/GENERATED_MANIFEST.json`, tokenizer study-session indexes, and `KEY_COMMITMENT.txt`.
- Registry identifiers and generated catalog/index content: `registry/google_bootcamp_track.json`, `website/data/dreamco-search-index.js`, `website/data/run-prospectus-bots.json`, `website/data/bot-fleet/DreamCodeLab.json`, and generated technology-radar data.
- Test-only credential patterns and placeholders: `tests/test_buddy_task_store.py`, `tests/test_system_speed_accuracy_benchmarks.py`, `tests/test_buddy_pr_triage.py`, `tests/connection-policy.test.ts`, and `tests/test_postgres_training_queue.py`.
- Other source/documentation matches: `server/seed-codelabs.ts` and career-pathway gate summaries.

The report intentionally redacts every `Secret` and `Match` value. Therefore the artifact alone cannot prove that a given finding is a real credential or a false positive. The current PR #20114 branch head has since evolved beyond the scanned merge commit: the task-store and speed/accuracy tests now construct sensitive marker strings from separate fragments, avoiding contiguous scanner signatures while preserving the runtime test input. This later branch state is awaiting fresh CI evidence.

### Required disposition

1. Re-run current-tree and full-history scans on the exact current PR head.
2. For each remaining occurrence group, inspect the raw finding only in the controlled CI environment; do not export raw values to artifacts, logs, or chat.
3. Confirm any real credential with its owner and rotate/revoke it; remove exposed material from repository history where required.
4. For confirmed non-secret values, add narrow, evidence-backed exclusions only where the exact value/context can be constrained. Do not ignore whole files or suppress the generic detector globally.
5. Preserve the release blocker until the exact-head scan and the history scan both pass.

No credential was exposed in this report, no value was copied, and no finding was declared a false positive. The finding counts above describe the older scanned merge commit, not the current PR #20114 head.


## Xbox / universal game companion extraction — 2026-12-22

The broad PR #20135 contained the game companion plus unrelated parser, knowledge-base, migration, and test repairs. It diverged from the current-main recovery branch; its 43-commit branch is not a clean merge unit. The game companion and Actions-page entry point have been isolated into draft PR #20137 instead.

- **PR #20137:** `feature/buddy-game-companion-actions-console-20261222`, 11 changed files, 12 commits, based directly on main. It contains only the provider-neutral game adapter, Fortnite aggregate-metrics validator, local second-screen page, navigation/sitemap entry, Actions-page link to the existing governed run console, focused tests, and change-impact mapping.
- The adapter contract now validates stable game/platform identifiers and timezone-aware ISO-8601 timestamps; event attributes are finite JSON values, bounded, and recursively immutable.
- Fortnite observations reject unknown top-level/player-scoped fields, malformed island codes, unsupported metric names, booleans/non-finite/negative metric values, and invalid period types.
- The new focused test suite covers the run-console link and verifies the browser control script does not embed a GitHub token.
- PR #20137 exact-head GitHub checks were observed queued/pending at the last poll; no green result or Xbox hardware validation is claimed.

### Existing governed run console verified on main

The Actions page does not directly execute arbitrary workflow names. It links to the existing Buddy Control Panel, where each Run with Buddy button opens a prefilled GitHub issue. The default-branch router then checks the operator/owner allowlist and live repository write permission, validates the registered job and declared inputs, fixes the dispatch ref to main, and dispatches only registered workflows. The current main registry snapshot contains 28 jobs: 22 runnable and 6 policy-blocked (15 read-only, 8 writes-reports, 3 writes-code, 2 money-tier). Money and destructive jobs are blocked; owner approval is required for designated jobs. The public page holds no token.

This supports browser access from an authorized phone, tablet, or PC. The in-app Buddy chat is not yet directly wired to this router, and Xbox remains a companion display/client rather than a GitHub Actions runner. Keep that distinction explicit.

Do not merge broad PR #20135 as a whole. Reconcile its remaining unique non-game changes separately; do not duplicate the current-main CI repairs from #20133 or the knowledge-base metadata repair from #20121.


## Governed correctness benchmark failure — evidence and test repairs

The Full System Certification run `51009537699` (head `a58492849ccac75e55a8cce14c7bf6d358c49e27`) produced a downloadable artifact. It reports speed **8/8**, accuracy **3/4**, with the only failing accuracy suite `governed_correctness` (`npm run test:governed`, exit 1). The artifact contains 11 bounded failure identifiers; no raw command output or credentials were persisted.

The failures exposed stale test contracts and mixed gate assertions:

- Safe Markdown test searched for `document.createTextNode` only inside `renderSafeMarkdown`, while the implementation correctly creates text nodes in the separate `highlightBuddyCode` helper. The test now inspects that helper and the renderer call boundary.
- Interface-studio test searched for literal `data-buddy-*` attributes in the script, while the implementation uses `document.body.dataset.buddyShell/persona/io`, which creates the corresponding DOM attributes. The test now asserts the actual dataset assignments.
- Model-routing tests conflated independent quality, cost, and per-request approval gates. They now assert the corresponding `qualityGateStatus` and `costEvidenceStatus` independently, and isolate approval cases with a positive cost ceiling and `minimumQuality: 0`. No quality floor, budget requirement, approval requirement, or provider-call guard was removed.
- The local task workspace initializes tasks as `queued` and then `planned`; it does not claim `ready_for_review` before work is done. The test now checks those truthful states and describes the workspace as local.
- The setup test now expects `Task packet prepared`, not the stale phrase `Direct task started`; the implementation explicitly says repository code/external actions have not executed.
- The SSE test's stale provider-error text was replaced with the structured `local_model_stream_failed` code, and the 90-second timeout assertion remains at the adapter boundary.

These changes are test-contract corrections, not benchmark threshold changes. PR #20133 contains the updates; its latest exact head at this note is `8f2cb0b0bb2080271ca4463daee91e40b0227a9e`. A fresh full certification result on that exact head has not yet been observed, so governed correctness remains **retest pending**, not passed.


## Focused PR decomposition and scan registry — 2026-12-22

The existing canonical scan registry was inspected before adding documentation. It already defines **22 stable scans**, the Run Everything configuration defines **19 daily steps** and **45 maximum-mode steps**, and the existing runner/control plane is the canonical execution path. This recovery adds indexes and findings, not a second scanner engine:

- `config/engineering-scan-catalog.json` remains the source of scan definitions.
- `config/run-everything-now.json` remains the source of execution modes and step order.
- `tools/build_engineering_scan_catalog.py` and `tools/run_everything_now.py` remain the canonical validator and orchestrator.
- `config/buddy/control-plane.json` and `.github/workflows/buddy-command-router.yml` remain the authorized workflow-dispatch boundary.
- Existing `DAILY_ENGINEERING_SCAN_CATALOG.md`, `FAILURE_REGISTRY.md`, and `PR_RECONCILIATION_LEDGER.md` remain authoritative existing ledgers in their respective scopes.

This PR adds `MASTER_SCAN_CATALOG.md`, `SCAN_SOURCE_REGISTER.md`, `DAILY_SCAN_HISTORY.md`, `SCAN_REGRESSION_TRACKER.md`, `SCAN_COVERAGE_MATRIX.md`, `FALSE_READINESS_AUDIT.md`, and the machine-readable `config/engineering-recovery-findings.json`. The structured findings test rejects duplicate IDs, missing exact-SHA evidence shapes, unredacted credential patterns, and trained/production-ready status promotion without evidence.

### Extracted focused review units

| PR | Scope | Exact-head validation state at extraction |
|---|---|---|
| #20137 | Xbox second-screen game companion, Fortnite aggregate-only adapter, Actions-page entry point, Run Everything Now maximum-mode static metadata | Draft; checks/manual device validation pending |
| #20138 | Reverse-engineering parser/router, dependency installation, focused test mappings, and least-privilege PostgreSQL app-role test setup | Draft; required checks queued/pending |
| #20139 | Fail-closed metadata for newly catalogued Markdown documents | Draft; checks pending |
| #20140 | Governed UI/model/SSE test-contract corrections without relaxing quality, cost, approval, or execution gates | Draft; checks pending |
| #20141 | Bounded allowlisted benchmark failure diagnostics; raw command output is not persisted | Draft; checks pending |
| #20142 | Idempotent bot_profiles and alert_rules SQL migration with Drizzle contract tests | Draft; PostgreSQL checks pending |
| #20143 | Markdown audit refresh that preserves history and invalidates evidence when blobs change | Draft; checks pending |
| #20144 | Scanner-safe synthetic test fixtures that preserve runtime redaction tests | Draft; secret-scan retest pending |
| #20145 | Buddy-owned IDE co-pilot branding in the interface manifest | Draft; Pages/branding checks pending |
| #20146 | Engineering scan AST fixture newline correction | Draft; focused test pending |

PR #20133 now contains 41 changed files and is a staging branch, not a clean merge unit. PR #20135 is also a broad overlapping branch. The focused PRs above extract their unique repair areas; do not merge either staging branch wholesale. PRs #20121 and #20125 also contain overlapping knowledge-base/parser work and require unique-diff reconciliation before any closure or merge.

### Current state semantics

- The secret-scan finding remains `MANUAL_REVIEW_REQUIRED`; fixture cleanup does not resolve the 51 historical detections.
- The governed correctness benchmark remains `RETEST_PENDING`; the recorded 3/4 accuracy result is not a pass.
- Runtime, production, and 24-hour soak receipts remain missing until generated by their real controlled environments.
- The 65 MasterBot architecture decision is specified; the 55 Domain Models remain separately specified; no model is claimed trained.
- All newly extracted PRs remain drafts until the exact final head has the required passing checks and any applicable sandbox/integration/live evidence.


## 2026-12-23 repair batch — committed, exact-head verification pending

The following repairs have been committed to focused PR branches. They are **not merged** and are not counted as verified until the exact current head completes the required focused and repository checks.

| Root-cause family | Repair recorded | PR | Evidence head | State |
|---|---|---:|---|---|
| Test execution | Run function-style portfolio intake tests with pytest rather than allowing unittest to report zero tests. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Audit reporting | Fail closed when PR audit comment/issue synchronization fails. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Chat timeout contract | Assert the timeout value in the shared local-model resolver. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Secret redaction | Preserve Python assignment syntax while redacting AWS secret values; parse sanitized Python in regression coverage. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Approval boundary | Assert complaint repair dispatch chooses the dedicated approval environment. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| GitHub API rate limits | Recognize HTTP 429 and secondary-rate-limit 403 responses without conflating ordinary authorization failures. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Triage accounting | Do not count uninspected rate-limit placeholders as completed inspection attempts. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Markdown audit history | Archive removed records and accumulate stale evidence across restored, changed blobs. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Scan catalog output | Write the public engineering scan catalog alongside private generated evidence. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Benchmark privacy | Ignore multiline payload blocks and redact retained diagnostic metadata. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |
| Formatter evidence | Dispatch a formatter verification run against the updated PR head after a formatter commit. | #20125, #20114 | `04adee7aad2ba29bb627366574697291cead8d9e` / `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Opportunity identity | Normalize Opportunity instances and prevent empty dedupe keys from overwriting unrelated records. | #20114 | `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Feed occurrence identity | Include iCalendar recurrence identity in stable event keys. | #20114 | `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Feed source isolation | Namespace JSON/ICS identifiers by source and format; retain original provider IDs. | #20114 | `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Feed fallback identity | Distinguish same-named records by URL and occurrence metadata. | #20114 | `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Vertex regional routing | Match documented global/us/eu locations to the corresponding Discovery Engine host. | #20114 | `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Authenticated redirect safety | Reject redirects for bearer-authenticated metadata requests. | #20114 | `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Test environment isolation | Clear ambient Google credentials before missing-credential tests. | #20114 | `5145797cb18149c34908b8e7d8164dcd6ec13b84` | Pending exact-head CI |
| Buddy branding regression | Update interface-studio anchor expectation to the Buddy-owned IDE Co-Pilot label. | #20125 | `04adee7aad2ba29bb627366574697291cead8d9e` | Pending exact-head CI |

The 47 generic API-key detections in the separate secret-scan finding remain **manual-review-required**. Their redacted artifact does not establish that they are false positives. No credential is cleared or allowlisted based only on placeholder-like length or entropy.


## Additional cross-PR root causes — 2026-12-23

| Root cause | Fix now recorded | Affected PRs | Current evidence state |
|---|---|---|---|
| Shared Python syntax defect | Escaped the OpenAPI YAML fixture newline on all four affected branches. | #20143, #20146, #20145, #20139 | Pending exact-head CI |
| RLS role bootstrap | Unconditionally ALTER the existing `buddy_app` role to `NOSUPERUSER` and `NOBYPASSRLS`. | #20138, #20146 | Pending exact-head CI |
| Parser exception contract | Use `TypeError` for wrong OpenAPI/HAR input types and add malformed-input tests. | #20138, #20146 | Pending exact-head CI |
| Knowledge-base metadata | Populate all metadata for newly discovered Markdown files and keep evidence status `not_assessed`. | #20143, #20139 | Pending exact-head CI |
| Markdown audit archive | Archive removed records; restore history and accumulate stale evidence safely. | #20143, #20139 | Pending exact-head CI |
| Formatter lint | Correct non-executable shebangs, unused mode variables, import formatting, and unordered set iteration. | #20143, #20139, #20145 | Pending exact-head CI |
| Public control-plane registry | Synchronize the public curated job registry from canonical config. | #20145 | Pending exact-head CI |
| Scan-catalog fixture | Write an actual newline in generated Python fixture content. | #20146 | Pending exact-head CI |
| Credential redaction | Add AWS temporary-session-key coverage and syntax-preserving redaction tests. | #20125, #20138 | Pending exact-head CI |
| Opportunity identity | Preserve source-path case and include record kind in stable feed identities. | #20114 | Pending exact-head CI |

The latest exact-head status check found **no successful required-check set yet** across the ten tracked PRs: all have queued/in-progress checks and some skipped/neutral checks. A zero-failure list at this stage does not mean green; every repair remains pending until its exact-head workflow runs complete.


## Platform and architecture verification guards — 2026-12-23

| Root cause / risk | Repair recorded | PRs | Evidence state |
|---|---|---|---|
| Migration not proven to be discovered at runtime | Added a focused test for the SQL filename contract, migration ledger, and `db:migrate` package command. | #20115, #20134, #20135, #20142 | Pending exact-head CI |
| Stale model-architecture provenance | Marked 45,038,208 as a historical fixture/domain-model target, preserved 120 independent identities, and asserted the approved 54,342,144 MasterBot target for the 65 MasterBots. | #20134 | Pending exact-head CI |

The architecture record is a specification, not training evidence. No training receipt, nonzero loss/gradient evidence, pre/post weight mutation receipt, private-holdout evaluation, or live fleet verification is inferred from this documentation change.


## Game companion contract review — 2026-12-23

The game-adapter protocol's no-effect ellipsis body was replaced with an explicit `NotImplementedError` contract, and the focused game-adapter test is now mapped to the protocol source. PR #20135 remains a staging/integration branch; this review fix does not authorize a merge or establish live Xbox/game integration.


## Game companion integration branch repair port — 2026-12-23

PR #20137 received a consolidated repair commit set covering the shared parser/credential policy, RLS role bootstrap, Markdown metadata and audit history, public scan catalog and control-plane registry, formatter verification, triage, benchmark diagnostics, migration discovery, branding, and the local-chat timeout assertion. Its current head is `f7160e0ef7a1c8f6c6341399a2eae8a8f0f3469c`. The exact-head workflow set has 41 queued/in-progress checks and no completed successes yet; it is not merge-ready.

The same branch still has non-code evidence blockers: sandbox soak receipts, a genuine independent learning demonstration with weight-mutation and holdout evidence, and live authenticated deployment/device validation. Those cannot be satisfied by synthetic receipts or documentation edits.


## 2026-12-26 exact-head follow-up — repairs committed, verification pending

Source of truth remains GitHub run IDs and exact commit heads. Gmail is read-only intake; notifications are deduplicated against GitHub runs.

### Confirmed failures and review-branch repairs

| Root cause | Exact evidence | Repair committed | Current disposition |
|---|---|---|---|
| Connection-policy test treated a valid managed-vault locator as an opaque credential | Repository Test Matrix run `51688558892`, head `dbfe2276261ae6b54274fc6fea113cd74eca2c6d`: 429/430; test 165 failed at `tests/connection-policy.test.ts`. Full System Certification run `51688559274`: speed 8/8, accuracy 3/4. | PR #20125 commit `ec877550aedd794d95dbf265485470f99584ce23`: valid locator accepted; high-entropy opaque value remains rejected. Also makes the connection-policy test a changed test for the token-transfer change-impact audit. | Pending exact-head Repository Test Matrix and certification reruns. |
| Syft v1.58.0 could not install with the pinned Go 1.24.3 toolchain | Full System Certification run `51993513179`, job `160757010067`: Syft requires Go >=1.26.8. | PR #20125 commit `c7259963ce9657cec36188558e1e625ff7e4114e`: pin Go 1.26.8. | Pending exact-head SBOM/Grype and certification checks. |
| Gmail OAuth module existed but canonical Express route initialization never registered it | Buddy Gmail Productivity Contracts run `51993512456`: route-registration contract failed. | PR #20125 commit `f037c2b4cccd98384c8055b539e7a3897b35bd8f`: call `registerGmailOAuthRoutes(app)` from `server/routes.ts`. | Pending exact-head OAuth contract and integration tests. |
| Local model lab provider matrix contradicted the canonical router | Full Folder Audit run `51992984143`: `local_open_model` was `contract_only` in the lab but `adapter_implemented` in the router. | PR #20125 commit `0db57f747411be066483b64134c4ebdeee7a564f`: align the lab status and keep connection truth explicitly unverified. | Pending generator/check rerun. |
| Current-tree Gitleaks findings included public digests, exact metadata labels, generated taxonomy and test literals | Release Supply Chain Evidence run `51993513108`: 42 generic-api-key detections, 38 groups, 13 paths. Raw secret values were redacted in the artifact. | PR #20125: path-scoped exact metadata allowlists; Gitleaks policy test now requires anchored paths and regexes; idempotency fixtures use generated non-secret values. PR #20134 receives the same test-policy repair. | Do not mark secret scanning clear until the latest current-tree and full-history scans pass. No false-positive or credential-rotation claim is made. |
| Idempotency test used a key shorter than the production minimum | Division Lifecycle Migration Contract run `51993516790`: `idempotency_key_invalid` from fixture `idem-1`. | PR #20134: use a valid generated fixture value and add an explicit short-key rejection regression. | Pending exact-head migration-contract checks. |
| Gitleaks test incorrectly prohibited every path-scoped allowlist | Release Supply Chain Evidence run `51993517102`: test rejected legitimate path-scoped metadata exceptions. | PR #20134: assert one exact global redaction marker and require every other exception to be secret-targeted, anchored and path-scoped. | Pending exact-head supply-chain checks. |
| Python syntax error in reverse-engineering test file caused three downstream failures | PR #20768 runs `51994439251` (Code Trust), `51994439202` (PR Quality), and `51994439260` (Five-Minute Repository Health Audit). | Corrected `tests/test_reverse_engineer.py` is present on the PR #20125 integration branch. | Update/rebase #20768 after #20125 is verified; do not duplicate the fix. |
| Public engineering scan catalog link targeted a file absent from the recovery branch | PR #20132 internal Pages link check identified `website/buddy-control.html` → `website/data/engineering-scan-catalog.json`. | PR #20132 commit `0796652f906bfe9a828f66df5e7790d2f3ebb67b` adds `website/data/engineering-scan-catalog.json`, byte-identical to the canonical config. | Pending exact-head link check. |

### Non-bypassable blockers and evidence boundaries

- Full production verification returned `/api/ready=503` because Stripe readiness configuration is missing. This remains blocked; do not weaken readiness checks, alter secrets, or claim live external-flow completion.
- The migration PR for `bot_profiles` and `alert_rules` remains a separate dependency; verify the SQL migration against a real PostgreSQL service before merging.
- RLS tests must execute under the intended non-superuser, non-BYPASSRLS application role. A superuser test connection is not valid RLS evidence.
- Preflight artifact upload `ECONNRESET` is a transient GitHub artifact-service failure, not proof of a code defect; rerun after code gates are stable.
- No model-training receipt, nonzero training loss/gradients, weight delta, private-holdout evaluation, or live-provider receipt is inferred from configuration or CI success.

### Latest branch verification state

| PR | Latest reviewed head | Workflow runs observed | State |
|---|---|---:|---|
| #20125 | `0db57f747411be066483b64134c4ebdeee7a564f` | 56 | 47 pending, 9 queued; no exact-head green result yet |
| #20134 | `b6bd4256c2387afc410fc8f152fef0c80ffe3e2b` | 67 | 14 pending, 49 queued, 4 cancelled; still requires shared-base integration |
| #20132 | `0796652f906bfe9a828f66df5e7790d2f3ebb67b` | 41 | 3 pending, 38 queued; no exact-head green result yet |

Older `action_required` runs on #20125 head `dbfe2276261ae6b54274fc6fea113cd74eca2c6d` are superseded by the newer head. The latest heads have queued/pending checks rather than action-required conclusions. No PR has been merged, no main-branch write has been made, and no production deployment or dispatch has occurred.


### RLS role-provisioning follow-up — 2026-12-26

Exact PostgreSQL logs for Repository Test Matrix run `51410336104` (job `158852557867`) and the related RLS run `51683833045` (job `159765475138`) show an `unterminated dollar-quoted string`: the role-provisioning block opened with `DO $$` but closed with `$;`. This is a SQL syntax defect, not a reason to bypass RLS or grant elevated privileges.

- PR #20138: corrected both role-provisioning blocks in `.github/workflows/repository-test-matrix.yml`; repair commit `82f73b1c80db5acb30be8211effb0e64e5ba47e6`.
- PR #20137: applied the same delimiter correction; repair commit `ad0c3bb2f3c992948a823d219b93775b5bceff6b`.
- Verification remains pending. The tests must still demonstrate a non-superuser, non-BYPASSRLS role and enforce conversation-owner isolation.


### APR-021 recipe-contract correction — 2026-12-26

The 65-Division Recipe Contract run `51995883364` (job `160764510385`, prior #20134 head `b6bd4256c2387afc410fc8f152fef0c80ffe3e2b`) found that `tools/generate_65_division_recipes.py` still hardcoded 45,038,208 even though the approved MasterBot policy declares 54,342,144. The test also loaded a nonexistent config/division-model-54m-offline-policy.json (planned — not in the repository yet).

PR #20134 now:
- enforces 54,342,144 in the 65-MasterBot recipe generator;
- loads the canonical config/masterbot-65-offline-policy.json (planned — not in the repository yet);
- renames the adapter-only guard so it describes independent MasterBot counting rather than the obsolete 45M label;
- explicitly tests that adapter-only entries do not count as independent MasterBot targets.

The 55 Domain Models remain a separate 45,038,208 proposal and are not approved by APR-021. The architecture status remains `SPECIFIED_NOT_TRAINED`; no runtime parameter count, trained weights, optimizer run, or evaluation receipt is claimed. Exact-head CI remains pending on #20134 head `ceaa04001a724f37cc708aa877fd8470e57519b4`.


The same malformed DO-block delimiter was confirmed in PR #20146 Repository Test Matrix run `51409637709` (jobs `158850137196` and `158850137600`). Both blocks were corrected in PR #20146 commit `1358c8fc19c9d16456d716236526c74aacf8c14d`. The shared RLS fix is now present on #20137, #20138, and #20146; all three exact-head test sets remain pending.


### Shared SSE cancellation-test correction — 2026-12-26

Repository Test Matrix run `51411486322` on #20142 head `c68316017cd1374a18691ec8f7c6d9387755c9a7` failed at `tests/conversation-owner-isolation.test.mjs:205-214`. The test expected the obsolete phrase `provider stream initialization failed`; the implementation returns `local_model_stream_failed`. The integration branch's stronger test was propagated to #20132, #20137, #20138, #20139, #20142, #20143, #20145 and #20146. It checks the local adapter's bounded timeout, abort-on-disconnect behavior and actual error code. No owner-isolation or cancellation assertions were removed. All affected exact-head Repository Test Matrix runs remain pending.


### Complaint-intake Python test-runner correction — 2026-12-26

Buddy Complaint API Tests run `tests/test_buddy_portfolio_repair_intake.py` through `python -m unittest`, but the module imported `pytest` and defined bare pytest functions. Run `51411486299`, job `158856525823`, failed with `ModuleNotFoundError: No module named pytest`; unittest would also not discover the bare functions. The suite is now a `unittest.TestCase` with equivalent source-URL validation, duplicate-ID rejection, no-self-authorization, sandbox-only and no-training assertions. No new dependency was added. The repair is on #20125 and #20142 and propagated to the affected review branches. Exact-head Buddy Complaint API checks remain pending.


## 2026-12-26 PR #20142 CI triage and follow-up repairs

The observed PR #20142 run set was triggered against merge commit `a526af8601bb4da217e534c45dbd49d47fec4542` (head `c68316017cd1374a18691ec8f7c6d9387755c9a7`). It produced 14 failed workflow runs. These failures were grouped by root cause; expected RLS denial logs were not misclassified as a test failure.

| Root cause | Exact run / job | Repair on PR #20142 | State |
|---|---|---|---|
| Unsupported `cache: false` passed to setup-python | Run `51411486029`, job `158856523453`: “Caching for 'false' is not supported.” | Removed the unsupported input in commit `117b461b767c20cb45d148b44a677bd8fc430d28`. | Pending exact-head Gmail checks. |
| Owner-isolation regression expected obsolete provider error text | Runs `51411486180` and `51411486322`; job `158867333679` failed the obsolete text assertion. | Updated route contract and added explicit bounded timeout coverage in commit `b421480525c1c900bc6c84b5f504f7b633e7345e`. | Pending exact-head Actions Health and Repository Test Matrix. |
| Complaint repair test rejected required read-only issue validation | Run `51411486299`, job `158856525823`. | Test now requires `issues: read` and rejects `issues: write`; repair committed on #20142. | Pending exact-head complaint API tests. |
| Reverse-engineering test file had an unterminated string literal | Run `51411486529`, job `158856526929`: pytest collection failed at `tests/test_reverse_engineer.py:56`. | Replaced malformed module with the reviewed formatted regression suite in commit `25539ba3c30f2b49ab4032af5c055482569ad699`; parser type tests added in `5af25558cf1716cde480e188cfb7ffa76bab64fe`. | Pending exact-head PR Quality and reverse-engineering tests. |
| Ruff rejected invalid-type exceptions | Run `51411486164`, job `158856524675`: six TRY004 findings in `reverse_engineer/parsers/api.py`. | Use TypeError for invalid container types; commit `05f0370cd874fb935d43dc8675ffbe3d2d555387`. | Pending exact-head Ruff. |
| Safe formatter found a non-executable shebang and import ordering issues | Run `51411486141`, jobs `158856527813` and `158856529168`. | Remove the invalid shebang from Python-invoked script; sort import blocks in commits `62d7efae7e893a66c62ca0523d010a2d0b27d37b`, `02eab8b41cc46833ff87d6331431561765048a0e`, and `85340f2a12b4d2bf1c388bdac49b13bec09d9dc3`. | Pending exact-head formatter checks. |
| Markdown audit refresh refused to retain history for a removed tracked file | Run `51411486504`, job `158856528977`: `.github/PULL_REQUEST_TEMPLATE.md` was no longer tracked. | Archive prior audit records for removed paths instead of discarding them; commits `7f203a61e6d883572c0d7bec54fd992e2adb2be0` and regression tests `17de1190e176cc7b5fd27989aa27c6b3a83f7399`. | Pending exact-head generated-artifact checks. |
| Local model lab provider matrix disagreed with canonical router | Runs `51411486101` and `51411486056`. | Copied router-aligned `adapter_implemented` state while retaining `credentials_unverified` in commit `9de8bb07197ddc18c562174982c40ad1ffb693e3`. | Pending generator/runtime verification. |
| Current-tree secret scan still found credential-shaped content | Run `51411486350`, artifact `17700934014`: 54 findings across 20 paths (50 generic API-key, 2 GitHub PAT, 1 AWS token, 1 private-key). | Added exact 64-hex digest allowlist scoped to six named evidence paths; rewrote scanner-sensitive test fixtures and corrected Google division-key metadata. Commits recorded in `config/engineering-recovery-findings.json`. | Still release-blocking; remaining findings require individual manual review and full-history scan. |
| Certification receipts were absent | Run `51411486504`, job `158856527912`. Missing `maximum_sandbox`, `runtime_smoke`, `sandbox_runtime`, `speed_accuracy`, and `verification`. | No fabricated receipts or lowered gates. | Blocked until real controlled evidence exists. |

The RLS integration job emitted expected policy-denial logs for spoofed cross-owner writes. Its only failing test in this run was the obsolete provider error-text assertion; do not weaken owner-isolation policies.

### Latest PR #20142 verification snapshot

At head `9de8bb07197ddc18c562174982c40ad1ffb693e3`, GitHub reported 44 workflow runs: 23 pending and 21 queued. No completed exact-head check set was available. All new repairs remain `REPAIR_COMMITTED_PENDING_EXACT_HEAD_CI`; no merge is authorized by this evidence.

 
## 2026-12-26 exact-head follow-up — 20:35 UTC

### Current authoritative baseline

- Dreamcobots main: `2e9af65074a015dcd3c126606437e98aff269dd1`.
- Dreamcobots open PR search reached its 100-result limit; do not report the inventory as complete.
- Frontier Trust: 5 open PRs. Swift Platform: 1 open PR.
- GitHub branch metadata reports `main.protected=false`; this was not changed. Treat branch protection as an owner-review security item.
- No PR is certified merge-ready from the observed exact-head evidence.

### Focused repair progress

- **#20138 — reverse engineering:** new exact head `ebf8e41a2639556fcde00d142ae3926994c862b8`. Commits `d57563e4655c2019b847fecc8774230175741e52` and `ebf8e41a2639556fcde00d142ae3926994c862b8` correct Ruff formatting in `reverse_engineer/clean_room_gen/generator.py` and align the redaction test with quote-preserving sanitizer output. Required exact-head checks are pending.
- **#20132 — recovery records:** new exact head `94f88e89b81418cfa45bd2614deef05456a46922`. Updated the 30-chat plan, structured findings DB, and daily scan history. Check runs remain queued; no green certification.
- **#20125 — baseline integration:** head `dc599e7f108d80ae049a70973106b907a2b3e1a6`; required checks remain incomplete. It contains fixes for unsupported setup-python cache configuration, complaint-repair workflow test contracts, reverse-engineering contracts, and other shared baseline issues.
- **#20142 — database/schema integration:** head `974c114133befe799379dc1b4e5f98e1f076db10`; migration and related repairs remain pending exact-head verification.
- **#20144 — secret fixture cleanup:** fixture changes do not establish that all current-tree or historical findings are false positives. Manual fingerprint-level review and full-history scan remain required.

### Confirmed shared failure families

1. **Formatting and parser contracts:** #20138 earlier head failed Ruff on the clean-room generator and had a redaction assertion inconsistent with quote-preserving output. Two targeted fixes are committed on its current branch; validation pending.
2. **Environment reproducibility:** an earlier reverse-engineering workflow lacked PyYAML and failed OpenAPI JSON detection. Dependency installation and content-aware routing changes are present in #20138; exact-head retest required.
3. **Safe-repair workflow contract:** an earlier test incorrectly prohibited read-only `issues: read` permission needed to validate owner-approved issues. #20125 carries the corrected test contract; do not grant issue-write permission.
4. **Buddy public-site integrity:** an earlier UVE site check found legacy/third-party branding and a missing scan-catalog data reference. #20145 and #20132 contain related focused work; integration remains pending.
5. **Supply-chain findings:** an observed scan found 54 redacted current-tree findings across 20 paths. All remain manual-review-required until each occurrence is classified and full-history scanning is complete.
6. **PostgreSQL owner isolation:** preserve a non-superuser, non-BYPASSRLS application role and negative cross-owner tests. Individual RLS denial log entries may be expected assertions; rely on test outcomes, not raw log lines.
7. **GitHub API throttling:** CodeQL status publication encountered an API rate-limit/configuration error. This is an infrastructure/status-reporting failure, not a reason to weaken CodeQL or declare it passed.
8. **Certification evidence:** missing runtime, sandbox, speed/accuracy, and live-provider receipts remain blocked. No plan, catalog, or workflow configuration can substitute for them.

### Verification rule

Keep findings in `REPAIR_COMMITTED_PENDING_EXACT_HEAD_CI` or `PR_OPEN_PENDING_CHECKS` until the exact final head passes the applicable required checks. Do not merge, deploy, dispatch production work, modify secrets, or change repository settings as part of this recovery run.

 
## Swift Platform — 2026-12-26 exact-head follow-up

- PR #25 prior head `6bd3aa88235e5d367b8f52fd28ef6abca4b8fe0b` failed workflow run `51686236690`, job `160777095544`, after the Swift build and tests passed but the SIL inspection command failed with `error: no input files`.
- Root cause: the Makefile recipe used `$(cat .build/re/source-files.txt)`. Make expanded this as a make-variable reference before the shell ran, leaving `swiftc -emit-sil` without source files.
- Repair: PR #25 commit `5ca87c5e8710894a5cd0cea1cfd3b2b3d0978d26` escapes the command substitution as `$$(cat .build/re/source-files.txt)`. The existing source-list non-empty check remains intact.
- Current PR #25 head is `5ca87c5e8710894a5cd0cea1cfd3b2b3d0978d26`; three check runs are queued. Keep the finding pending until the full Swift build/lint/test/inspection workflow passes on this exact head.

 
## 2026-12-26 — scan catalog formatter follow-up

PR #20146's exact-head Ruff check failed on `tests/test_repository_test_matrix_rls.py` because imports were ordered `pathlib.Path` before `unittest`. Commit `c0373858a80dab85e179000ca2ce53e356fbb087` sorts the imports without behavior changes. The new exact-head check set is not green (24 queued, 3 skipped, 1 external Workers Builds failure); keep SCAN-003 pending.

The same scan confirms the current main test module `tests/test_reverse_engineer.py` contains a malformed physical newline inside a quoted string (line 56, blob `cda8ae3a4a8e37d3901f5043ad9ac40ef36672fe`). PR #20138's current branch corrects it with an escaped newline. Parser TRY004 findings are also corrected on #20138. PR #20142 carries the missing `bot_profiles` / `alert_rules` migration; full DB verification depends on migration application in the integration environment.

 
## 2026-12-26 — focused repair consolidation

PR #20138 is now at `405cb659b572f9d44c66dc17f9cb9a19101c6162`. Its branch incorporates the exact scan-catalog fixture fix and RLS import/role-contract fixes previously present in #20146. It already contains the richer reverse-engineering parser tests, explicit least-privilege RLS app URL, dependency installation, and related portfolio/conversation test corrections. PR #20146 is an overlapping superseded candidate; keep it draft/open until #20138 passes and final diff reconciliation confirms no unique change was lost.

Full open-PR inventory: Dreamcobots 107, Frontier Trust 5, Swift Platform 1. Frontier Trust #15/#14/#13 workflow runs are `action_required` and produced no jobs, so they are not code failures or passes. Swift #25 has 2 successful checks and 1 queued; full verification remains pending.

 
## 2026-12-26 — migration PR CI repair batch

PR #20142 advanced from `974c114133befe799379dc1b4e5f98e1f076db10` to `fcf6b1e40df79d004972601e4aa36d1784c11a84` with three focused root-cause repairs:

1. Replaced the Gitleaks test's brittle `len(allowlists) == 2` assertion with validation that all additional exceptions are exact, secret-targeted and path-scoped.
2. Updated the locked `es-toolkit` package from vulnerable 1.50.0 to patched 1.54.0, retaining the rest of the lockfile.
3. Consolidated the verified reverse-engineering parser, content-aware intake router, redaction policy, regression tests and dependency installation in PR Quality Gate.

The prior Documentation Catalog run produced exact generated Markdown audit artifacts (ID `17934668289`, source tree SHA `2096f145025612425d4e7501d4f0439081f50acf`). The PR's guarded review-branch refresh job is set to regenerate and commit those outputs to the review branch only.

PR audit comment synchronization failed when the workflow token attempted to list issue comments. The failure output did not expose the HTTP reason; keep this fail-closed and investigate permissions/rate limits. The new exact-head checks are pending; no pass is claimed.

 
## 2026-12-26 — full open-PR inventory

A complete paginated GitHub REST inventory found 107 open Dreamcobots PRs (57 drafts, 50 non-drafts); 67 were last updated before 2026-12-20. 106 target `main`; PR #18975 (Voice Studio Phase 2) targets `feat/cap11-consent-vault-phase1-20261201` and was last updated 2026-12-03. Preserve it as a potentially stacked dependency until its base branch and dependent work are reconciled. Frontier Trust has 5 open PRs (1 draft); Swift Platform has 1. Do not mass-close stale PRs or flatten stacked dependencies without a reviewed diff.

 
## 2026-12-26 — PR #20142 follow-up test repairs

- Updated `tests/conversation-owner-isolation.test.mjs` in commit `67a98417ead6698a312c51c28f455f9b8380b3e7` so both local-chat timeout assertions match the actual `config.timeoutMs` timer source.
- Updated `tests/test_engineering_scan_catalog.py` in commit `7db90e234fc1c897e7ee4c9f1158b149b933fd0a` to sort imports, separate standard-library and repository imports, and keep the fixture's actual newline escape while avoiding a long line.
- Current PR #20142 exact head `7db90e234fc1c897e7ee4c9f1158b149b933fd0a`: 42 checks queued, 1 skipped, 1 external status failure. Keep all findings pending exact-head CI.

 
## 2026-12-26 — Buddy Control Center scan-catalog link

The full folder audit on PR #20768 failed because `website/buddy-control.html` links to `website/data/engineering-scan-catalog.json`, resolving to missing `website/data/engineering-scan-catalog.json`. The canonical input existed at `config/engineering-scan-catalog.json`.

PR #20142 now fixes the source-of-truth flow:
- `tools/build_engineering_scan_catalog.py` writes the canonical config mirror to `website/data/engineering-scan-catalog.json`.
- `tests/test_engineering_scan_catalog.py` verifies the mirror is created and byte-identical to the canonical source.
- The file is included in the review branch.
- The guarded Full System Certification refresh job runs the generator, tests it, and stages the generated mirror plus result/report outputs to the review branch only.

Current #20142 head: `e4acf2b45d2dbf16405afee94daad9a3c6a27b07`. Mirror matches source; exact-head checks remain pending.

 
## PR #20768 — governed-local-tests failure classification

The prior PR #20768 run had two failing tests in `tests/conversation-owner-isolation.test.mjs`: non-streaming and SSE timeout assertions. The PostgreSQL subtest `PostgreSQL RLS isolates Buddy conversations and messages for non-bypass OAuth owners` passed. Database log entries showing the non-bypass-role guard and row-level-security denials are expected negative probes and must remain fail-closed; they are not the failure cause.

PR #20142 now asserts the 90-second timeout at the adapter timer/config boundary, while retaining route-level abort-signal assertions. Do not weaken RLS enforcement to address these test failures.

 
## PR #20768 — Dependabot auto-merge safety

The original workflow used `GITHUB_TOKEN` to query `/branches/main/protection`, which requires repository administration-read access; it also did not constrain the PR to the same repository and `main` base or pin the current head to the event SHA.

The updated workflow is disabled unless repository variable `DREAMCO_DEPENDABOT_AUTOMERGE_ENABLED=true`; requires a same-repository Dependabot PR targeting main; uses a separate `DREAMCO_REPO_ADMIN_TOKEN` with `administration:read` only for protection inspection; compares current `headRefOid` with the event SHA; and still requires strict checks and at least one approval. It only enables auto-merge for patch updates or security-labeled minor updates. Added four static contract tests and a focused test mapping. No variable, secret, or branch setting was changed. Exact-head CI pending.

 
## GitHub API/CodeQL publication blockers

PR #20114 and #20131 `Analyze (python)` jobs failed while publishing analysis status due GitHub API rate-limit responses; no source-code vulnerability was reported in these failed jobs. Rerun attempts were rejected with HTTP 403 because the current GitHub connection could not rerun those workflow jobs. Keep CodeQL required and fail-closed; an authorized Actions-write connection or a fresh run after the rate limit clears is required.

PR #20142's PR Trust/MR Issue Gate also failed during issue-comment listing. Its subprocess suppressed the HTTP body, so the exact cause remains unknown. Add sanitized diagnostics or retry after rate limits clear; do not weaken the reporting gate.

 
## PR Trust/MR Issue Gate — bounded GitHub API retry

The issue-comment synchronization workflow previously used `subprocess.run(check=True)` directly, suppressing the underlying HTTP response and failing immediately on rate limits. PR #20142 adds `scripts/github_api_retry.py` with at most four attempts and exponential backoff only for explicit primary/secondary rate-limit or HTTP 429 responses. Permission errors and all other failures still fail closed immediately; error text is bounded and token-like values are redacted. The workflow now uses the helper, and tests cover retry/backoff, permission-denial behavior, token redaction, invalid retry budgets and workflow integration. Focused test mapping added. Current exact head `1e89c8f3ab610e289e45d1cfec71d5e20bde9403`; CI pending.

 
## Integration branch dependency graph and owner approval

The six major Dreamcobots branches compared against main are all based on the same main SHA but diverge from one another: #20125 (252 commits/106 files), #20142 (82/47), #20132 (155/32), #20138 (45/30), #20146 (11/8), and #20768 (5/4). Several share the same parser, workflow, local-chat, scan and security files. Treat #20125 as broad baseline integration; #20142 as database/parser/supply-chain integration; #20132 as recovery/scan registry; #20138/#20146 as overlapping focused repair branches; #20768 as the separate Dependabot policy change. No branch-to-branch merge or duplicate closure until file-by-file reconciliation proves no unique change is lost.

PR #20125 currently has 57 GitHub workflow runs in `action_required` and no jobs created. Frontier Trust PRs #15/#14/#13 also have action-required runs with no jobs. This is a maintainer approval gate, not a source failure or pass. The current connection cannot approve pending runs; an authorized repository owner must approve and run the workflows.


## 2026-12-27 — prior-chat requirement routing and live repair batch

The following routing preserves existing PR ownership and avoids creating competing implementations. A listed PR is an implementation home, not proof that the full feature is complete.

| Prior-chat requirement / workstream | Existing PR home(s) | Current boundary |
|---|---|---|
| Tenant-isolated L1 exact + L2 semantic cache; local ONNX / Sentence-Transformers; FastAPI per-principal and division savings; optional Redis + pgvector | #20784 | These components are present in the PR's code and description. Exact-head test evidence is still absent. L3 prompt-prefix/KV reuse is not present in the current cache implementation and must not be claimed as implemented. |
| Gmail productivity, thread-size limits, owner approval, draft-only actions, no send/delete, separate metadata-only GitHub alert intake | #19692, #20780 | #20780 fixes the per-thread message cap. A shared fake-analyzer and bounded-thread fixture defect was repaired on #20780 and #20774; exact-head Gmail checks remain pending. OAuth owner binding and sync foundation remain with #19692. |
| Read-only GitHub PR/failure triage, bounded rate-limit handling, shared CI and scan-catalog integration | #20774 | Added bounded retry to the triage API client and a regression test. PR Review issue-gate and CodeQL rate-limit/configuration failures remain separate blockers. |
| Machine-readable recovery findings, daily scan history, source register, regression tracker, coverage matrix, false-readiness audit | #20132 | Structured findings updated to 68 entries and Dec 27 run evidence appended. This is the evidence ledger, not a competing scanner engine. |
| Buddy recovery control plane, Command Center metrics and run-all orchestration | #20128, #19575 | Keep the existing control-plane and Run Everything implementation; do not introduce a parallel scheduler or duplicate registry. |
| Approved 65 MasterBot architecture and separate 55 Domain Model target family; G0–G6 and evidence-gated Foundry | #20134, #19518, #19437 | Preserve 65 + 55 independent identities. The approved 54,342,144-parameter MasterBot specification supersedes the earlier 45M MasterBot figure. No plan/config/queue entry is training evidence. |
| Full-weight training execution, evaluator-only holdout, signed compute approvals and runtime receipts | #19005, #19100, #18887, #19518 | Preserve the separate holdout, authorization and exact-SHA weight/evaluation receipts. Keep unexecuted targets SPECIFIED_NOT_TRAINED. |
| PostgreSQL owner isolation and RLS | #19698, #20138, #20142 | #20142 owns the missing Buddy profile/alert-rule migration; RLS repairs remain fail-closed and must use a non-superuser, non-BYPASSRLS role. |
| Scanner-safe fixtures and secret-pattern policy | #20144, #20125, #20132 | Keep raw secret values out of reports. The latest 45 redacted findings remain manual-review-required; no blanket allowlists or false-positive claims. |
| Bounded benchmark failure diagnostics and truthful fleet evidence | #20141; Frontier Trust #14, #12, #9, #15 | Diagnostics remain redacted and bounded. Benchmark/fleet status requires exact receipts; planned targets are not trained or independently verified. |
| Documentation catalog, Markdown audit history, and scan fixture correctness | #20139, #20143, #20146, #19660 | Preserve historical review evidence and use canonical generators; do not hand-edit generated outputs. |
| Reverse-engineering parser contracts and dependency coverage | #20138, #20125 | Keep clean-room authorization and safe parser boundaries; no private-target harvesting or bypass. |
| Buddy local-first/offline assistant and cross-device production-readiness gates | #19694, #20115 | Local/offline capability remains preferred where available; cloud is optional, and camera/device/app actions remain permission- and approval-gated. |
| Buddy-owned IDE co-pilot and interface studio | #20145, #19689 | Preserve Buddy-owned branding and the shared renderer; preview-only interfaces are not represented as live integrations. |
| Governed business divisions, SMB/revenue workflows and Money OS | #20006, #19682 | Keep tenant/owner approvals, no unauthorized spend, and no claims of active revenue without verified execution evidence. |
| Swift symbol and SIL inspection artifacts | dreamco-swift-platform #24, #25 | #25 is the newer explicit-path SIL artifact repair; do not revive superseded #23 or duplicate the artifact pipeline. |
| Frontier Trust benchmark/failure evidence and study-resource policy | Dreamcobots-frontier-trust #9, #10, #12, #13, #14, #15 | Keep the separate repository as source of truth for fleet/benchmark evidence; PR #15 repairs proof imports and dynamic fleet counts. |

### Repairs committed in the current batch

- #20780: corrected test persona assumptions and supplied required sender/subject headers in the bounded-thread fixture.
- #20774: corrected the same shared Gmail test fixture; corrected a short idempotency test value without relaxing production validation; added bounded rate-limit retry to read-only triage with a regression test.
- #20132: appended the Dec 27 exact-head scan history and updated the structured recovery findings. The new documentation head is pending its own checks.

### Remaining work and merge gate

- Re-run Gmail tests, Ruff, Repository Test Matrix, Code Trust, CodeQL, supply-chain scans, and certification against the exact updated heads.
- Review the 45 redacted Gitleaks findings individually; do not store raw values or widen allowlists.
- Complete #20774 formatter cleanup; manually review the five Ruff unsafe-fix candidates.
- Apply #20142's migration in the disposable certification database before rerunning Full System Certification.
- Add L3 prompt-prefix/KV reuse to #20784 only after defining a real inference-backend contract that can prove prefix reuse and measured savings; do not label prompt deduplication as token savings.
- Keep all PRs draft or open until required exact-head checks and human review pass. No PR in this batch has been merged.


## Batch 1 execution snapshot — 2026-12-27

| Root cause | Primary owning PRs | Current disposition |
|---|---:|---|
| RC-01 Secrets and credential hygiene | #20144, #20138 | Existing scanner patterns are improved on main; fingerprint-only triage remains required. Never expose values or dismiss findings without classification. |
| RC-02 PostgreSQL RLS and tenant isolation | #20138, #20142 | Open; validate with the actual CI role and preserve spoofed-owner negative tests. |
| RC-03 Training authorization and private holdouts | #20134, #20125 | Open; retain 65 MasterBots + 55 Domain Models and require actual weight/eval receipts. |
| RC-04 Change-impact mapping and Code Trust | #20132, #20128 | Partial; verify exact changed-file ownership and avoid deleting required mappings. |
| RC-05 Formatting, lint and typing | #20774, #20146 | Open; repair only current-head findings and keep isolated fixture changes separate. |
| RC-06 Dependency declaration and reproducible environments | #20138, #20125 | Partial; verify clean environment manifests for each actual import owner. |
| RC-07 Generated catalog and Pages evidence drift | #20774, #20132, #20139 | Open; deterministic generator output and source parity required. |
| RC-08 Certification prerequisite evidence | #20125, #20128, #20134 | Open; missing producer receipts remain blockers, never fabricate them. |
| RC-09 GitHub API limits and Actions health | #20774, #20768 | Open; bounded retry/backoff and explicit rate-limit outcomes, never pass-on-403. |
| RC-10 Legacy branch divergence and supersession | #20126, #20132 | Open; port only unique changes and do not bulk-merge stale branches. |

Actions page subfinding: stale Run Everything anchor `#job-onet_catalog` on main is replaced by `#bcp-jobs` in PR #20125 with a regression test. O*NET/data-package shortcut is included in the same canonical owner. Duplicate page change removed from #20774. This is implemented on review branches; exact-head test status pending.
