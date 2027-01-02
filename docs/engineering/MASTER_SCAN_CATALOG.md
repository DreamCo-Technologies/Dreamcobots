# Master Engineering Scan Catalog

**Snapshot:** 2026-12-22  
**Repository baseline:** `2e9af65074a015dcd3c126606437e98aff269dd1`

## Canonical source of truth

This file is an index, not a second scanner registry. The canonical machine-readable scan definitions remain:

- `config/engineering-scan-catalog.json` — 22 stable scan IDs, domains, source paths, execution targets, cadence and integration boundaries.
- `config/run-everything-now.json` — 45 maximum-mode steps and 19 daily-mode steps.
- `tools/build_engineering_scan_catalog.py` — validates source paths, execution targets and source hashes.
- `tools/run_everything_now.py` — existing orchestrator; do not create a competing scan engine.
- `docs/engineering/DAILY_ENGINEERING_SCAN_CATALOG.md` — existing operational explanation.

Generated outputs are owned by their generator and must not be hand-edited:

- config/generated/engineering-scan-catalog-latest.json (planned — not in the repository yet)
- config/generated/daily-engineering-scan-latest.json (planned — not in the repository yet)
- `reports/ENGINEERING_SCAN_CATALOG.md`
- `reports/DAILY_ENGINEERING_SCAN.md`

## Registered scans

| Stable ID | Domain | Execution target | Daily | Read-only |
|---|---|---|---:|---:|
| `github_pr_branch_workflow_inventory` | github_operations | run_everything_step: `daily_reconciliation` | yes | yes |
| `repository_connectivity` | repositories | run_everything_step: `repository_connections` | yes | yes |
| `runtime_connections` | integrations | run_everything_step: `connection_truth` | yes | yes |
| `documentation_to_code_traceability` | documentation | run_everything_step: `notes_to_code` | yes | yes |
| `fleet_registry_accounting` | buddy_fleet | run_everything_step: `bot_accounting` | yes | yes |
| `model_training_evidence` | model_training | run_everything_step: `production_verification` | yes | yes |
| `trusted_code_security` | security | run_everything_step: `trusted_code` | yes | yes |
| `benchmark_gap_registry` | benchmarks | run_everything_step: `parallel_benchmark_gap_registry` | no | yes |
| `sandbox_coverage` | sandbox | run_everything_step: `maximum_sandbox_runtime` | yes | yes |
| `ontology_and_gap_closure` | architecture | run_everything_step: `ontology_snapshot` | yes | yes |
| `production_runtime_certification` | production | run_everything_step: `full_certification` | yes | yes |
| `gmail_github_notifications` | communications | external_connector: `Gmail` | no | yes |
| `organizational_context_unblocked` | organizational_context | external_connector: `Unblocked MCP` | no | yes |
| `all_branch_health_inventory` | branches | run_everything_step: `branch_health_inventory` | yes | yes |
| `pr_work_preservation_audit` | pull_requests | run_everything_step: `pr_continuity_audit` | yes | yes |
| `daily_portfolio_source_and_bootcamp_pipeline` | portfolio_and_training | reusable_workflow: `.github/workflows/buddy-trusted-daily-distillation.yml` | yes | — |
| `continuous_learning_and_four_stream_evidence` | continuous_learning | reusable_workflow: `.github/workflows/continuous-learning-runner.yml` | yes | — |
| `hourly_reconciliation_schedule` | github_operations | workflow: `.github/workflows/buddy-hourly-fleet-reconciliation.yml` | yes | — |
| `daily_branch_health_schedule` | branches | workflow: `.github/workflows/branch-health-daily.yml` | yes | — |
| `daily_portfolio_schedule` | portfolio_and_training | workflow: `.github/workflows/buddy-trusted-daily-distillation.yml` | yes | — |
| `hourly_continuous_learning_schedule` | continuous_learning | workflow: `.github/workflows/continuous-learning-runner.yml` | yes | — |
| `weekly_repository_scan_update` | repositories | workflow: `.github/workflows/repository-scan-update.yml` | no | — |

## Run modes

| Mode | Scope |
|---|---|
| quick | Bounded diagnostics; never a readiness certification |
| daily | 19 declared daily steps, including scan catalog, PR reconciliation, branch health, sandbox, speed/accuracy and production evidence checks |
| standard | Existing standard dependency plan |
| maximum | All 45 declared maximum steps in dependency order |

The existing authorized Pages control is `website/buddy-control.html`. Its command router accepts only registered jobs and declared inputs, fixes dispatch to the default branch, checks operator/owner authorization, and blocks money/destructive tiers. External Gmail and Unblocked sources remain separately authenticated dependencies; they are not reported as successful GitHub scans.

## Evidence semantics

- `wired` means a declared execution target exists; it does not prove the latest run passed.
- `external_dependency` means a separate authenticated connector is required.
- `not_wired` means no verified execution target exists.
- `invalid` means source, workflow, or Run Everything wiring is inconsistent.
- A catalog row, scheduled workflow, or generated artifact is not proof of training, benchmark success, live verification, or production readiness.

Current run evidence and regressions are tracked in `DAILY_SCAN_HISTORY.md`, `SCAN_REGRESSION_TRACKER.md`, and `config/engineering-recovery-findings.json`.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_control_plane.py](tests/test_buddy_control_plane.py)
- [tests/test_run_everything_now.py](tests/test_run_everything_now.py)
- [tests/test_run_everything_now_workflow_security.py](tests/test_run_everything_now_workflow_security.py)
