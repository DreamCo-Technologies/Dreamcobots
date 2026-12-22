# Whole-Repository Production Readiness Registry

**Canonical source:** `DreamCo-Technologies/Dreamcobots`  
**Default branch:** `main`  
**Registry owner:** DreamCo engineering  
**Purpose:** Account for every tracked repository path, subsystem, requirement, test, workflow, integration, branch, pull request, issue, and production dependency that needs readiness assessment.

## Non-negotiable truth rules

- The registry is an inventory and evidence system, not a readiness badge generator.
- Every tracked file is inventoried. A file's existence does not mean its feature is complete.
- New or unreviewed records begin as `UNASSESSED`; never infer completion from filenames, docs, TODO absence, generated plans, or a green unrelated workflow.
- `TESTED` requires a passing test or probe bound to the exact commit SHA, with command, timestamp, environment, and evidence reference.
- `PRODUCTION_READY` is a separate gate requiring security, reliability, integration, operations, rollback, privacy, and live-verification evidence.
- A changed file invalidates evidence that was not run against the new commit.
- Never weaken or replace an existing test gate to make a result pass.
- Never automatically merge, delete, force-push, rebase, or overwrite branches as part of inventory.
- Never count a model plan, config, recipe, or generated package as training. Training requires receipts proving actual optimizer steps, weight mutation, checkpoint identity, and evaluation.
- Preserve independent fleet identities: 65 MasterBots plus 55 domain models = 120 targets.
- Respect the approved MasterBot topology: vocabulary 32,000; hidden 512; 12 layers; 8 heads; FFN 1,376; formula-derived 54,342,144 parameters. A formula is not measured runtime evidence.

## Primary statuses

| Status | Meaning |
|---|---|
| `TESTED` | Implementation has passing exact-commit test evidence |
| `READY_FOR_TESTING` | Implementation exists; required verification is pending |
| `INCOMPLETE` | Required implementation or evidence is missing |
| `FAILING` | A current, reproducible check fails |
| `BLOCKED_EXTERNAL` | External provider, permission, credential, device, or service is unavailable |
| `BLOCKED_OWNER_DECISION` | An explicit owner decision is required |
| `SUPERSEDED` | Replaced by a documented canonical implementation |
| `UNASSESSED` | Not yet reviewed; this is not a pass |

Production disposition is recorded separately: `NOT_READY`, `SANDBOX_VERIFIED`, `INTEGRATION_VERIFIED`, `LIVE_VERIFIED`, or `PRODUCTION_READY`.

## Repository-wide coverage model

The registry covers:

1. Every Git-tracked file and directory.
2. Application source, APIs, UI, services, workers, bots, and runtimes.
3. Tests, fixtures, benchmarks, evaluations, and test infrastructure.
4. GitHub Actions, release, packaging, supply-chain, and deployment workflows.
5. Configuration, schemas, migrations, secrets-handling contracts, and environment variables (never secret values).
6. External integrations, OAuth, webhooks, APIs, databases, queues, storage, and devices.
7. Model architecture, tokenizer, datasets, training, checkpoints, routing, benchmarks, and all 120 target identities.
8. Security, privacy, consent, authorization, tenancy, audit, and abuse controls.
9. Documentation, product requirements, architecture decisions, and generated catalogs.
10. Infrastructure, monitoring, backups, disaster recovery, rollback, and production operations.
11. All branches, PRs, issues, incidents, and failure history.
12. Licensing, data provenance, accessibility, performance, and operational support.

## Canonical files

- `MASTER_SCAN_CATALOG.md`: required scans, owners, scope, commands, evidence.
- `DAILY_SCAN_HISTORY.md`: dated scan executions and exact source SHAs.
- `SCAN_SOURCE_REGISTER.md`: authoritative inputs and freshness rules.
- `SCAN_REGRESSION_TRACKER.md`: new, recurring, fixed, and regressed findings.
- `SCAN_COVERAGE_MATRIX.md`: repository-wide coverage by subsystem and artifact type.
- `FALSE_READINESS_AUDIT.md`: unsupported completion claims and evidence gaps.
- `config/production_readiness_registry.json`: structured workstream and finding registry.
- `config/production_readiness_registry.schema.json`: record contract.
- `tools/production_readiness_registry.py`: tracked-file inventory and deterministic scan runner.
- `tools/github_recovery_inventory.py`: paginated, read-only GitHub inventory of branches, open PRs, open issues, and recent workflow runs.
- `tools/recovery_queue.py`: deterministic prioritized queue generated from the snapshot, with stable task IDs and explicit non-closure/non-mutation safeguards.
- `REPOSITORY_RECOVERY_CONTROL_PLANE.md`: unified lifecycle for failure clustering, branch catch-up, PR/issue reconciliation, isolated repairs, exact-SHA verification, and post-merge learning.
- `tests/test_production_readiness_registry.py`: registry contract tests.

Generated run artifacts are written to `artifacts/production-readiness/` and retained by CI for 90 days. Successful scheduled/manual runs on `main` append a provenance-bound summary and artifact SHA-256 digests to `buddy/production-readiness-ledger`; the ledger is history, not a readiness attestation. Do not commit secrets, raw personal data, or credential-bearing environment values.

## How to run

```bash
python3 tools/production_readiness_registry.py --repo-root . --output-dir artifacts/production-readiness
python3 -m unittest tests.test_production_readiness_registry
```

The scanner requires a Git checkout and inventories `git ls-files` so ignored build output and dependencies do not masquerade as first-party source. It emits one record per tracked file, a coverage summary, heuristic signals, a run manifest, and append-only local scan history. Heuristic signals are review leads, never automatic defect or readiness decisions.

## Unified recovery system

The registry coordinates three linked review streams: PR #20126 owns Git graph branch recovery, PR #20125 addresses shared CI contract failures, and PR #20127 owns this registry and the read-only GitHub evidence collector. Their work must be reconciled on current main before production closure. The daily/manual workflow runs the file inventory and paginated GitHub snapshot. See `REPOSITORY_RECOVERY_CONTROL_PLANE.md` for the end-to-end repair lifecycle and human approval boundaries.

## External evidence ingestion

CI, GitHub, Google, and other reviewers may supply snapshots for PRs, issues, branch comparisons, workflow runs, integration probes, and tests. Store the source URL/ID, retrieval timestamp, exact SHA, pagination completeness, and raw-evidence digest. Paginate to completion. Mark a collection incomplete if the API or permissions prevent full retrieval.

## Acceptance criteria

- [ ] Every tracked path appears exactly once in the latest inventory.
- [ ] Every subsystem has an owner, scope, status, test contract, and production gate.
- [ ] Every finding has a stable ID and evidence provenance.
- [ ] Every open PR and issue has a recorded disposition.
- [ ] Every remote branch has an exact head SHA and main comparison, or an explicit retrieval blocker.
- [ ] Every workflow failure has a run ID, commit SHA, root cause, and remediation state.
- [ ] Every claimed integration has a sandbox or live probe receipt.
- [ ] Every TESTED record points to passing exact-SHA evidence.
- [ ] Every production-ready record passes all required production gates.
- [ ] No unknown or unassessed record is silently treated as complete.

## Current baseline notes

The initial connector inspection used main commit `2e9af65074a015dcd3c126606437e98aff269dd1` on 2026-12-21. It observed 88 open PR search results, 12 failed workflow runs among 27 runs returned for that SHA, 4 successful runs, and 11 cancelled runs. This is a partial evidence snapshot, not a complete branch/issue/file audit. The complete live details must be refreshed by the scanner and GitHub evidence collectors; do not treat these counts as timeless.

Initial observed failure names included Full System Certification, Actions Health, DreamCo Live Dashboard, DreamCo Mainline Health Watch, Repository Test Matrix, Release Supply Chain Evidence, Deploy Buddy Website, Python Vibe Coding and Reverse Engineering CI, Code Trust Gate, Actions Page Gate, DreamCo Core Health, and Master Preflight and Root Cause Gate. Refresh exact run IDs and causes before marking them resolved.

The repository's architecture decision file at that baseline still declared `OWNER_DECISION_REQUIRED` and a 45,038,208 registered target while recording the approved 54,342,144 topology as conflicting. The migration must reconcile generators, registries, runtime factories, tests, and docs without starting training before the migration and training gates pass.

The runtime connection evidence file was empty at the inspected baseline. No production integration may be claimed without its required signed probe receipt.

This registry PR itself is not evidence that the repository is fully inventoried or production-ready. Its CI must pass, and the full scan must run on the resulting merge commit.
