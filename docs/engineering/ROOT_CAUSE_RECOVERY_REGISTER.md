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
- Status: **OPEN — security triage required**.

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
- Status: **OPEN — manifest/package discovery audit required**.

### RC-07 — Generated catalog and Pages evidence drift
- Evidence: PR #18995 reported search inventory count mismatch (1,120 expected vs 1,101 generated) and a missing supplemental record. PR #18975 reported `revenue.html` regressing from working to stub. PR #18908 described curriculum files incorrectly entering public resource inventory.
- Required work: establish one canonical generator and source inventory; correct legitimate exclusions; regenerate once; compare deterministic output and regression evidence. Never change expected counts to hide missing records.
- Status: **OPEN — generator/source reconciliation required**.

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
- Evidence: PRs #14397, #13176 and #13195 failed the strict frontier-claim gate because `config/generated/sandbox-24h-tick.json` and `reports/SANDBOX_24H.md` were missing; the claim remained `incomplete_or_unproven`.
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

## PR disposition and review accounting

- The running review count reached approximately **79 distinct PRs inspected** across the three repositories in the rolling inventory. The open-PR inventory shifts when new PRs are created and the same PR can move between result pages; this is a triage/review count, not a claim that every inspected PR received complete forensic review.
- Batches 1–3 surfaced the high-frequency failures in security scanning, RLS, Code Trust, formatting, certification, API limits, and benchmark/runtime truth.
- Batches 4–8 surfaced old branch divergence, superseded PRs, change-impact policy drift, dependency manifest gaps, generated artifact drift, sandbox-soak evidence gaps, Pages inventory drift, and privacy-review requirements.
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
