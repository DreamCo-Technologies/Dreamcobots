# Daily Engineering Scan Catalog and Run Everything Integration

## Purpose

The machine-readable source of truth is config/engineering-scan-catalog.json. It catalogs each engineering scan by stable ID, domain, purpose, source paths, execution target, cadence and integration boundary.

The generated evidence views are:

- config/generated/engineering-scan-catalog-latest.json
- reports/ENGINEERING_SCAN_CATALOG.md
- config/generated/daily-engineering-scan-latest.json
- reports/DAILY_ENGINEERING_SCAN.md

Generated files are created by the owning tools and must not be hand-edited.

## Run Everything integration

The existing Run Everything system remains canonical:

- Runner: tools/run_everything_now.py
- Run configuration: config/run-everything-now.json
- Workflow: .github/workflows/run-everything-now.yml
- Authorized Pages control: website/buddy-control.html
- Registry: config/buddy/control-plane.json
- Authorization router: .github/workflows/buddy-command-router.yml

The existing control-plane job ID onet_catalog is retained for compatibility. Its display title describes the full Run Everything mission. Its default mode is maximum; operators can select quick, daily, standard, or maximum.

### Modes

| Mode | Purpose |
|---|---|
| quick | Bounded diagnostic pass; does not certify readiness |
| daily | Catalog validation, read-only GitHub inventory, fleet/connectivity/code-trust/sandbox scans and production verification |
| standard | Broad verification with the existing standard dependency plan |
| maximum | Every declared Run Everything step in dependency order |

The daily schedule runs at 13:15 UTC (07:15 Central Standard Time / 08:15 Central Daylight Time). Scheduled events explicitly select daily; manual control-plane dispatch defaults to maximum.

## GitHub scan scope

tools/run_daily_engineering_scans.py performs read-only metadata retrieval for:

- Repository/default-branch metadata.
- Branch inventory.
- Open pull requests.
- Open issues.
- Recent workflow runs on the default branch.
- Completed check-runs on open PR head SHAs.
- Check-runs for the exact workflow commit SHA.

Each finding records a stable finding ID, severity, category, source URL, relevant SHA or PR number, and an explicit status indicating that root-cause diagnosis is still required.

The scanner does not read PR bodies or comments, download arbitrary artifacts, execute repository code from branches, modify issues, rerun workflows, merge PRs, or deploy services.

The workflow uses a short-lived GitHub Actions token with read-only contents, actions, pull-requests, issues, and checks permissions. Checkout does not persist credentials. No token is written to generated files.

## Source and readiness rules

Every catalog entry includes source paths. The catalog builder resolves those paths within the repository, rejects traversal and symlink sources, calculates SHA-256 for each source file, and emits immutable GitHub source links when a workflow commit SHA is available.

A scan is marked wired only when its declared execution target exists. A daily scan is marked included in daily mode only when the target is present in both the Run Everything runner and the daily-mode configuration.

External connectors are never represented as successful GitHub scans:

- Gmail notification reconciliation requires a separately authorized Gmail connector.
- Unblocked context retrieval requires an authenticated Unblocked account and supported MCP/API access.

These dependencies remain explicitly visible in the catalog until separately connected and tested.

## Retention and evidence

Run artifacts include the machine-readable catalog and daily scan outputs. The Run Everything workflow retains these artifacts for 90 days, subject to GitHub repository and organization retention policy.

Every result binds to the workflow run ID and exact source commit SHA. A workflow dispatch acceptance, catalog validation, metadata inventory or generated report is not proof that a defect was fixed or that production readiness passed.

## Verification

Run locally:

    python3 tools/build_engineering_scan_catalog.py
    python3 -m unittest tests.test_engineering_scan_catalog tests.test_run_everything_now
    python3 -m unittest tests.test_run_everything_now_workflow_security tests.test_buddy_control_plane

The authoritative result is the exact-head GitHub Actions run and its artifacts. Missing permissions, unavailable APIs or incomplete source coverage must be reported as partial or blocked, never green.
