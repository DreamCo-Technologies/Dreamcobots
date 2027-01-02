# GitHub issue root-cause audit — 2026-12-11

Repository: `DreamCo-Technologies/Dreamcobots`
Base: `main`
Branch: `fix/issue-root-causes-2026-12-11`

## Scope and evidence limits

The initial GitHub issue searches returned the newest 100 open issues and newest 100 closed issues (200 issue records total). The connector search limit prevented a complete all-history enumeration in this pass. Findings below are limited to issues and Actions runs whose issue records, job summaries, logs, or source files were inspected. Do not interpret this document as a claim that every repository issue has been read or resolved.

## Verified root causes and changes in this PR

### 1. Government service navigator contract drift — issue #19333 / run 48597208140

- The focused benchmark workflow's test suite failed at `tests.test_buddy_government_operating_system.BuddyGovernmentOperatingSystemTests.test_211_navigator_remains_broad_and_user_controlled`.
- The test expected `user-supervised_submission_handoff`, while the canonical configuration contains `user_supervised_submission_handoff`.
- Fix: align the test expectation with the canonical underscore-delimited enum. No production policy or user-control behavior was changed.

### 2. Division model manifest test drift — issues #19327 and #19329 / run 48702239997

- The manifest generator correctly emits the strategy from `config/division-model-training-policy.json`: independent full-weight training for 65 MasterBots and 55 domain models.
- The test expected an obsolete phrase containing `pretraining`, so it failed despite the policy and generated manifest being consistent.
- Fix: assert the current canonical wording. The change does not weaken model-independence, parameter-count, training-evidence, or checkpoint assertions.

### 3. AI College approval evidence counting — issue #19332 / run 48598639676

- The crosswalk contains 55 domain records: 45 approved exact-name primary mappings, 10 approved collaborator mappings, and zero unresolved records.
- Each mapping stores `owner_approval` as an object containing an `approval_record_id`; the report counter previously counted only the boolean value `true`, producing a false zero.
- Fix: count explicit boolean approvals or structured approval records with a non-empty approval ID. A regression test now uses the structured approval record shape.
- The historical Actions run also showed a report-contract mismatch: the workflow expected approved-primary and collaborator count fields that were absent from that run's generated report. Current `main` contains those report fields.
- Important remaining blocker: all 65 course shells were generated, but their task pipelines remain `TASK_MAPPING_PENDING`. The assignment file has no source-backed task mappings. Course-shell generation is not curriculum completion or graduation.

### 4. 500-model benchmark execution — issue #19333 / run 48597208140

- The prospectus generation reported 0 catalogued models, 15 registered suites, and 0 matrix rows.
- The workflow explicitly reported `BLOCKED_RUNNER_NOT_IMPLEMENTED`; the matrix is an inventory/prospectus and not a real benchmark execution.
- A separate focused regression also failed on the government navigator enum mismatch fixed above.
- Not fixed by this PR: model catalog population and the real, bounded benchmark runner. Do not manufacture model results or turn unverified rows into passes.

### 5. Production certification evidence — issue #19330 / run 48665340337

- Unit tests, evidence-manifest construction, inventory, static-site preflight, and the strict production contract gate completed successfully.
- The final certification gate correctly failed because required evidence is absent, including regression fixtures/release-gate evidence, license provenance, stable action IDs/UI traces, scheduled-scan evidence, source-ingestion provenance/freshness/recovery, Superbot routing/conflict evidence, live API health, rollback drill, agent traces, cost ledger/provider attribution/budget reconciliation, and live-environment configuration.
- This is a real evidence/configuration blocker, not a test assertion to relax. No fabricated evidence or bypass is included.

### 6. Four-Language Arena — issue #19331 / run 48608030456

- Unit tests, the language arena test suite, and the native four-language challenge job passed.
- The macOS native-profile job was cancelled. Available run metadata does not establish why it was cancelled.
- Follow-up required: inspect cancellation reason and rerun the macOS profile. Do not call the whole workflow passed based on the other jobs.

### 7. Fleet runtime truth — issue #19328 / run 48701367694

- The manifest/smoke/links/regressions job passed all listed steps.
- The separate full-folder audit job failed at its final targeted-folder acceptance gate after the full audit and tests completed.
- Follow-up required: inspect the uploaded folder-audit report and per-folder failure details before changing implementation or thresholds. This PR does not weaken the zero-failure acceptance rule.

### 8. Offline native Model Foundry — issue #18991

- The issue records that the core training path still depends on Transformers/Hub loading and does not yet satisfy the requested zero-Hub offline path.
- Required work remains substantial: native local decoder/trainer, local tokenizer loading, signed dataset/run-ticket gates, strict train/validation/holdout isolation, measured metrics, safetensors checkpoints, offline CPU tests, and integration with all 65 lanes.
- Not implemented in this PR. Do not claim the native trainer or any model weights are trained.

### 9. CAP curriculum provenance and mapping — issue #19037

- The issue records that the authoritative CAP-001–CAP-300 source is absent and the requested GCAP ownership keys do not match the current canonical registries.
- Required work depends on locating and validating the authoritative 300-record source and reconciling owner mappings. No CAP records or mappings are invented in this PR.

## Root-cause categories

| Category | Evidence | Treatment |
|---|---|---|
| Test/config enum drift | #19333 | Fixed test expectation |
| Test/policy wording drift | #19327, #19329 | Fixed test expectation |
| Approval-evidence serialization mismatch | #19332 | Fixed report counter and regression test |
| Missing source-backed curriculum data | #19332, #19037 | Remains blocked; requires approved source records |
| Missing benchmark implementation/catalog | #19333 | Remains blocked; requires real catalog and runner |
| Missing production attestations/configuration | #19330 | Correct fail-closed behavior; gather real evidence |
| Cancelled platform-specific validation | #19331 | Rerun/diagnose macOS job |
| Folder-level acceptance failures | #19328 | Inspect uploaded evidence before code changes |
| Incomplete native training architecture | #18991 | Separate engineering workstream |

## Validation status

- Source changes were made on a dedicated branch from `main`.
- GitHub Actions have not yet run against this branch at the time this report was authored.
- This PR is a verified root-cause correction plus triage handoff, not a claim that the repository or every open issue is production-ready.
- Keep the production certification, training-rights, benchmark-evidence, human-approval, and safety gates fail-closed.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/github_issue_snapshot.py](tools/github_issue_snapshot.py)
- [tools/greenkeeper_root_cause.py](tools/greenkeeper_root_cause.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_github_issue_snapshot.py](tests/test_github_issue_snapshot.py)
