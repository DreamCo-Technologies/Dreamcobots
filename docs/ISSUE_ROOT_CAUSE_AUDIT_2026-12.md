# DreamCo open-issue root-cause audit — 2026-12

**Audit date:** 2026-12-11  
**Repository:** `DreamCo-Technologies/Dreamcobots`  
**Scope:** all open GitHub issues returned by exhaustive created-date windows from 2025-06 through 2026-12. Closed issues are not included.

## Inventory

A date-partitioned search returned **604 unique open issues**. November was split into smaller date windows because GitHub search returns at most 100 results per query.

| Title-level category | Open issues |
|---|---:|
| Automated Actions failure reports (`Actions run … failed`) | 464 |
| Mainline CI failure reports | 10 |
| Explicit root-cause reports | 9 |
| PR trust/contract remediation reports | 6 |
| Production/readiness/certification blockers | 16 |
| Security-titled work | 3 |
| Feature/product/architecture requests | 33 |
| Older/general backlog and other requests | 63 |
| **Total** | **604** |

These are title-based buckets, not counts of independent defects. Categories can overlap in subject matter. Labels also overlap: `buddy-incident` appears on 364 issues, `ci-failure` on 214, `ci:workflow` on 195, and `security` on 10.

### Repeated workflow families

The 464 automated failure reports are heavily concentrated in recurring workflows. The most frequent titles include:

| Workflow family | Reports |
|---|---:|
| Fleet runtime truth | 33 |
| Buddy CI Safe Generated-Artifact Repair | 28 |
| Deploy Buddy Website | 23 |
| Production Readiness Evidence | 14 |
| Code Trust Gate | 14 |
| DreamCo Live Dashboard | 13 |
| Buddy Bootcamp Curriculum | 13 |
| DreamCo Model Foundry Kits | 13 |
| Full System Certification | 12 |
| Actions Failure Watch | 10 |
| Repository Test Matrix | 10 |
| Buddy Continuous Repair | 10 |
| DreamCo 500-Model Benchmark System | 8 |
| Deploy Buddy Pages | 8 |

Repeated reports from the same workflow are not automatically separate root causes. Deduplication should use workflow identity, commit SHA, first failing job, first failing step, and a sanitized failure fingerprint. A later run on a different commit must still be checked for recurrence.

## Verified code-level causes repaired in this PR

### 1. Division model manifest assertion drift

**Issues:** [#19327](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19327), [#19329](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19329)

The test required the literal phrase `From-scratch native PyTorch full-weight pretraining`, while the canonical training policy and generated manifest state `From-scratch native PyTorch full-weight training`. The policy's meaning and full-weight requirement were already explicit; the test asserted stale wording.

**Repair:** align the assertion with the canonical policy wording. No training requirement was weakened and no model is claimed trained.

### 2. Course-registry expected-count drift

**Issues:** [#19290](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19290), [#19293](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19293)

The course loader creates a FreeCodeCamp specialist authoring-path row for every catalog video outside the explicit unclassified-metadata triage queue. The test counted only videos with an explicit override or matched routing rule, omitting non-triage videos that the parser still emits. CI therefore reported **4,755 actual lessons versus 4,751 expected**.

**Repair:** compute the specialist-path contribution from the loader's actual partition: all catalog videos minus the unclassified triage queue. Keep uniqueness and track-coverage assertions intact.

### 3. Government navigator test typo

**Issues:** [#19333](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19333)

The test expected `user-supervised_submission_handoff`, but the canonical configuration contains `user_supervised_submission_handoff`. This was an assertion typo, not a missing user-control safeguard.

**Repair:** correct the expected identifier. The human-supervised submission boundary remains unchanged.

### 4. Changed-file detection must be isolated from inherited Git context

**Issue:** [#19328](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19328)

The failing regression was `tests/test_implementation_quality_gate.py::QualityGateTests::test_changed_file_selection_uses_git_diff`: the temporary feature branch changed `a.py`, but `changed_files()` returned an empty set. The helper invoked Git in a temporary repository without clearing parent-process `GIT_DIR` / `GIT_WORK_TREE` context.

**Repair:** run Git inventory/diff commands with inherited repository-selection variables removed, and extend the regression test to simulate those variables leaking from the parent checkout. The change is deliberately narrow; it does not suppress implementation findings.

## Important failures that must remain blocked until real work/evidence exists

These are not repaired by changing test expectations, and this PR does not manufacture artifacts, source mappings, credentials, model runs, or production status.

### Production evidence is genuinely absent

**Issue:** [#19330](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19330)

The production gate correctly failed because required artifacts were missing, including:

- artifacts/production-readiness/live-api-health.json (planned — not in the repository yet)
- artifacts/production-readiness/rollback-drill.json (planned — not in the repository yet)
- artifacts/observability/benchmark-agent-traces.json (planned — not in the repository yet)
- Cost-accounting usage, provider-attribution, and budget-reconciliation evidence

**Disposition:** keep the gate fail-closed. Generate these only from actual protected deployment, rollback, observability, and cost-accounting runs. Placeholder JSON would falsify readiness.

### Fleet implementation-reference gaps

**Issue:** [#19328](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19328)

The Fleet Runtime Truth audit reported:

- 1,626 implementation references missing
- 107 test references missing
- 108 broken path references
- 85 reference-only entries
- 16 implementation/test paths referenced but not verified

These are inventory/audit gaps, not proof that 1,626 distinct runtime defects exist. Each reference needs path-level classification: real missing implementation, stale documentation, renamed/moved file, generated artifact, or intentionally deferred capability. Do not create empty stubs to satisfy path checks.

### Curriculum mappings and source snapshots are incomplete

**Issues:** [#19332](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19332), [#19042](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19042), [#19037](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19037)

The 65-lane curriculum report has 65 canonical lanes but `TASK_MAPPING_PENDING`; task validation errors are zero because no verified task assignments have been populated. The four tier assignment arrays remain unpopulated. The O*NET task snapshot is still awaiting a verified source build, and the CAP-001–CAP-300 source is absent from the audited main branch.

**Disposition:** retrieve and hash authorized source snapshots, build reproducible records, map only supported ownership, and retain uncertain assignments in review. Do not invent O*NET tasks, CAP modules, or division mappings.

### Benchmark runner is not implemented

**Issue:** [#19333](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19333)

The benchmark workflow explicitly reported `BLOCKED_RUNNER_NOT_IMPLEMENTED`; all matrix rows remain unverified and no model calls or training were started.

**Disposition:** implement a real bounded runner, evidence schema, reproducible fixtures, and held-out evaluation before claiming benchmark execution. The test typo fix does not make the 500-model benchmark system operational.

### Specialist repository fleet is not runtime-verified

**Issues:** [#19351](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19351), [#19279](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19279)

The current specialist registry reports 14 manifest PRs open and zero runtime-verified capabilities. Some foundational PR branches are diverged/non-mergeable; runtime evidence and authenticated Buddy dispatch receipts remain outstanding.

**Disposition:** refresh branches, validate exact-head CI, sandbox each specialist independently, and promote lifecycle state only with its own evidence. Repository existence or CI alone is not production verification.

### Security history requires credential-level triage

**Issue:** [#19035](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19035)

The historical Gitleaks scan reported 283 detections across 96 commits and 45 unique file/rule pairs. These are scanner findings, not 283 confirmed live credentials.

**Disposition:** group by fingerprint, inspect redacted source context, rotate confirmed live secrets, and allowlist only individually verified non-secret fixtures. Do not disable scanning or blanket-ignore tests.

### Biomedical reference inputs need independent rights/provenance validation

**Issue:** [#19286](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19286)

Reference sequences require their own origin, item-level manifest, rights, and privacy checks; query-only provenance must not imply a verified reference baseline.

**Disposition:** complete the separate validation and regression suite before allowing reference comparisons.

### Runtime/provider integration remains incomplete

**Issues:** [#19045](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19045), [#19288](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19288)

The async chat/provider work still needs a real session-store lifecycle, distributed rate-limit storage, bounded streaming, provider-neutral contracts, tenant isolation, failure injection, and integration evidence. The opportunity engine still needs authorized provider adapters, scheduler/router integration, tenant-safe document handling, and live verification.

**Disposition:** keep these as implementation workstreams; do not represent documentation or declared dependencies as connected production services.

## PR change list

- Correct model manifest test wording.
- Correct the government navigator test identifier.
- Reconcile the course-registry expected count with the actual FreeCodeCamp parser partition.
- Isolate Git changed-file checks from inherited repository environment variables and add a regression case.
- Add this root-cause audit so future incident triage starts from evidence rather than title-only grouping.

## Verification and closure policy

- Run the four focused test modules changed by this PR, then the affected repository test groups and exact-head CI.
- Do not close an incident solely because a new PR exists. Close only after the fix is merged or the exact-head checks demonstrate the repaired behavior and the linked issue's remaining acceptance criteria are met.
- Keep missing evidence, unimplemented runners, unverified repositories, and unresolved security findings open.
- Keep owner-controlled merges and protected production state unchanged.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_dreamco_control_plane.py](tools/audit_dreamco_control_plane.py)
- [tools/greenkeeper_root_cause.py](tools/greenkeeper_root_cause.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
