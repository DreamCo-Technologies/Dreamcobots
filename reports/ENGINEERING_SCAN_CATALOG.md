# Engineering Scan Catalog

- Generated: 2026-12-28T08:13:44.734955+00:00
- Repository: DreamCo-Technologies/Dreamcobots
- Commit: 12e5abceb4a0c7f78e6d2cc6e52bd4801d926fa6
- Catalog SHA-256: bde165395761b577252e616c23db08ca19fe05459c0b1dd23323c5ab581c8741
- Scans: 22
- Wired to Run Everything: 15
- Included in daily mode: 14
- Existing scheduled workflows: 5
- External dependencies: 2
- Invalid entries: 0
- Status: valid_with_external_dependencies

| Scan | Domain | Execution | Run Everything | Daily mode | Scheduled | Status |
|---|---|---|---:|---:|---:|---|
| github_pr_branch_workflow_inventory | github_operations | run_everything_step:daily_reconciliation | yes | yes | no | wired |
| repository_connectivity | repositories | run_everything_step:repository_connections | yes | yes | no | wired |
| runtime_connections | integrations | run_everything_step:connection_truth | yes | yes | no | wired |
| documentation_to_code_traceability | documentation | run_everything_step:notes_to_code | yes | yes | no | wired |
| fleet_registry_accounting | buddy_fleet | run_everything_step:bot_accounting | yes | yes | no | wired |
| model_training_evidence | model_training | run_everything_step:production_verification | yes | yes | no | wired |
| trusted_code_security | security | run_everything_step:trusted_code | yes | yes | no | wired |
| benchmark_gap_registry | benchmarks | run_everything_step:parallel_benchmark_gap_registry | yes | no | no | wired |
| sandbox_coverage | sandbox | run_everything_step:maximum_sandbox_runtime | yes | yes | no | wired |
| ontology_and_gap_closure | architecture | run_everything_step:ontology_snapshot | yes | yes | no | wired |
| production_runtime_certification | production | run_everything_step:full_certification | yes | yes | no | wired |
| gmail_github_notifications | communications | external_connector:Gmail | no | no | no | external_dependency |
| organizational_context_unblocked | organizational_context | external_connector:Unblocked MCP | no | no | no | external_dependency |
| all_branch_health_inventory | branches | run_everything_step:branch_health_inventory | yes | yes | no | wired |
| pr_work_preservation_audit | pull_requests | run_everything_step:pr_continuity_audit | yes | yes | no | wired |
| daily_portfolio_source_and_bootcamp_pipeline | portfolio_and_training | reusable_workflow:.github/workflows/buddy-trusted-daily-distillation.yml | yes | yes | no | wired |
| continuous_learning_and_four_stream_evidence | continuous_learning | reusable_workflow:.github/workflows/continuous-learning-runner.yml | yes | yes | no | wired |
| hourly_reconciliation_schedule | github_operations | workflow:.github/workflows/buddy-hourly-fleet-reconciliation.yml | no | no | yes | scheduled |
| daily_branch_health_schedule | branches | workflow:.github/workflows/branch-health-daily.yml | no | no | yes | scheduled |
| daily_portfolio_schedule | portfolio_and_training | workflow:.github/workflows/buddy-trusted-daily-distillation.yml | no | no | yes | scheduled |
| hourly_continuous_learning_schedule | continuous_learning | workflow:.github/workflows/continuous-learning-runner.yml | no | no | yes | scheduled |
| weekly_repository_scan_update | repositories | workflow:.github/workflows/repository-scan-update.yml | no | no | yes | scheduled |

## External dependencies

- **Gmail GitHub notification reconciliation**: Requires an authorized Gmail connector or separately secured service integration; no Gmail credential is available to this workflow.
- **Unblocked organizational context**: Requires an authenticated Unblocked account, supported MCP/API access and permission review.

## Evidence boundary

Catalog presence and source hashes prove traceability only; they do not prove that a scan passed, an integration is connected, a model is trained, or a system is production-ready.
