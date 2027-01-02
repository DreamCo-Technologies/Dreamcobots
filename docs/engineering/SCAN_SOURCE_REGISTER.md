# Scan Source Register

**Snapshot:** 2026-12-22  
**Rule:** Reuse these canonical sources. Do not create duplicate schedulers, registries, or scan engines.

| Source | Responsibility | Authority |
|---|---|---|
| `config/engineering-scan-catalog.json` | Stable scan IDs, domains, source paths, cadence and execution targets | Canonical scan registry |
| `config/run-everything-now.json` | quick/daily/standard/maximum modes; 19 daily and 45 maximum steps | Canonical run scope |
| `tools/build_engineering_scan_catalog.py` | Validate catalog paths, symlink/traversal safety, workflow wiring and source hashes | Catalog validator/generator |
| `tools/run_everything_now.py` | Execute declared Run Everything steps and record independent failures | Canonical orchestrator |
| `.github/workflows/run-everything-now.yml` | Scheduled/manual workflow entry point | GitHub Actions scheduler |
| `config/buddy/control-plane.json` | Registered jobs, risk tiers, declared inputs, owner approval | Canonical dispatch allowlist |
| `.github/workflows/buddy-command-router.yml` | Actor authorization, job/input validation and allowlisted workflow dispatch | Dispatch enforcement |
| `website/buddy-control.html` / `website/buddy-control.js` | Browser control surface; no GitHub token in client storage | Authorized UI |
| config/generated/engineering-scan-catalog-latest.json (planned — not in the repository yet) | Generated catalog validation output | Generated evidence; never hand-edit |
| config/generated/daily-engineering-scan-latest.json (planned — not in the repository yet) | Generated daily scan output | Generated evidence; never hand-edit |
| `docs/engineering/DAILY_ENGINEERING_SCAN_CATALOG.md` | Existing catalog/run-mode explanation | Human-readable operations guide |
| `docs/engineering/FAILURE_REGISTRY.md` | Historical engineering failures and status vocabulary | Historical failure ledger |
| `docs/engineering/PR_RECONCILIATION_LEDGER.md` | Historical PR inventory and reconciliation notes | PR preservation ledger |
| `docs/engineering/ROOT_CAUSE_RECOVERY_REGISTER.md` | Current verified recovery root causes, evidence and PR mapping | Current recovery register |
| `docs/engineering/DAILY_SCAN_HISTORY.md` | Exact workflow-run snapshots for this recovery | Append-only run history |
| `config/engineering-recovery-findings.json` | Structured current findings, severity, status, evidence, PRs and blockers | Structured recovery findings database |

## External dependencies

- Gmail notification intake is read-only and requires its own authenticated connector.
- Unblocked organizational context requires a separately authenticated integration.
- Neither dependency is marked complete by a GitHub Actions run.
- Local Buddy, Xbox companion, or browser pages are not GitHub Actions runners.

## Source precedence

1. Exact-SHA source code, schemas, tests and configuration.
2. Exact-head workflow runs, job logs, artifacts and runtime receipts.
3. Approved canonical architecture and policy decisions.
4. Active implementation PRs with explicit status.
5. Historical reports, chat plans and generated snapshots.

Generated evidence must carry the exact source commit and workflow run. Missing evidence remains missing; never infer success from a planned job or registry entry.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_control_plane.py](tests/test_buddy_control_plane.py)
- [tests/test_run_everything_now.py](tests/test_run_everything_now.py)
- [tests/test_run_everything_now_workflow_security.py](tests/test_run_everything_now_workflow_security.py)
