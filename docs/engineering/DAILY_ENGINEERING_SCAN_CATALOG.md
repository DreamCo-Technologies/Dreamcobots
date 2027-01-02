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

Daily scans are already scheduled through their existing workflows: hourly PR/failure reconciliation, hourly continuous-learning evidence, daily branch health, and daily portfolio/Bootcamp/distillation. The repository scan-update issue workflow remains weekly because it can write issues. The Run Everything button is on-demand: daily mode reruns the scan bundle, while the default maximum mode runs every declared step and invokes the daily portfolio and continuous-learning reusable workflows.

## GitHub scan scope

The catalog deliberately reuses existing scanners:

- tools/buddy_hourly_reconciliation.py inventories open PRs and issues, recent failed/cancelled workflow runs, exact-head check-runs and overlap candidates.
- tools/branch_health_daily.py inspects all fetched branches, branch freshness, required files, PR mergeability, exact-base checks and review state.
- tools/pr_continuity_audit.py checks historical PR preservation and exact commit reachability without closing or deleting work.
- tools/dreamco_portfolio_scan.py inventories accessible DreamCo repositories and reports issues, PRs, Actions, model-fleet and production evidence.
- tools/dreamco_portfolio_source_scan.py scans tracked source files and attaches exact source links.
- Existing connector capability, 120-target readiness and continuous-learning workflows provide their own focused evidence.

Run Everything invokes the hourly reconciliation, branch-health and PR-preservation tools directly. In daily and maximum modes it also calls the existing trusted daily portfolio/Bootcamp workflow and continuous-learning workflow as reusable workflows. The original scheduled workflows remain active; no parallel scanner or duplicate schedule is created.

These scans are read-only. They do not read Gmail, mutate PRs or issues, delete branches, merge, rerun arbitrary workflows, or deploy services. GitHub API calls use short-lived read-only workflow permissions. Checkout does not persist credentials. No token is written to generated files.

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

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_engineering_scan_catalog.py](tools/build_engineering_scan_catalog.py)
- [tools/daily_bot_study_scan.py](tools/daily_bot_study_scan.py)
- [tools/dreamco_daily_scan.py](tools/dreamco_daily_scan.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_daily_bot_study_scan.py](tests/test_daily_bot_study_scan.py)
