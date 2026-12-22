# Master Scan Catalog

This is the canonical catalog of repository-wide checks. Every scan execution must record timestamp, repository SHA, branch, scope, tool/version, command, exit code, duration, result, findings, evidence URI, and completeness.

| Scan family | Minimum scope | Required evidence | Status at registry introduction |
|---|---|---|---|
| Tracked-file inventory | All Git-tracked paths | Per-file inventory + SHA | Implemented by registry runner; CI test pending |
| Durable readiness history | Successful scheduled/manual mainline scans | Run ID, exact source SHA, artifact digests, completeness and branch-audit progress | Implemented by dedicated ledger branch workflow; CI verification pending |
| Source/static analysis | Python, JS/TS, HTML, config, shell | Tool reports + exact SHA | UNASSESSED |
| Test discovery and execution | All test suites and governed commands | JUnit/coverage + exact SHA | UNASSESSED |
| Workflow health | Every workflow and recent run | Run IDs, conclusions, SHAs | Read-only paginated collector added; 90-day run window; CI validation pending |
| Branch divergence | Every remote branch vs main | Ahead/behind + merge-base + head SHA | Branch recovery inventory is PR #20117; exact-head workflow evidence pending |
| PR reconciliation | Every open PR | Head/base SHA, checks, disposition | Read-only paginated open-PR collector added; CI validation pending |
| Issue reconciliation | All open issues | Pagination-complete issue snapshot | Read-only paginated issue collector added; CI validation pending |
| Dependency and supply chain | Manifests, lockfiles, advisories, provenance | Audit and SBOM evidence | UNASSESSED |
| Secrets and sensitive-data scan | Tracked source and history where authorized | Redacted findings only | UNASSESSED |
| API/security audit | Routes, auth, tenancy, permissions, rate limits | Route inventory + negative tests | UNASSESSED |
| Database integrity | Schemas, migrations, RLS, backups | Migration tests + restore proof | UNASSESSED |
| Integration probes | Every external provider and local adapter | Signed 2xx sandbox/live receipts | UNASSESSED |
| Model/fleet audit | 65 MasterBots + 55 domain models | Identity, architecture, training/eval receipts | UNASSESSED |
| Documentation drift | Requirements/docs vs implementation | Link and traceability reports | UNASSESSED |
| Accessibility/performance | User-facing pages and workflows | Automated + manual reports | UNASSESSED |
| Release/deployment | Build, package, Pages, backend, rollback | Artifact digest + deploy/rollback receipts | UNASSESSED |
| Operations/resilience | Logs, alerts, backups, DR, incident response | Recovery exercise evidence | UNASSESSED |
| Licensing/data rights | Dependencies, datasets, media, generated content | Provenance and license register | UNASSESSED |

## Recovery control plane

See `REPOSITORY_RECOVERY_CONTROL_PLANE.md` for the coordinated branch, PR, issue, CI-failure, repair, review, and post-merge lifecycle. `tools/github_recovery_inventory.py` writes a sanitized, paginated snapshot of branches, open PRs, open issues, and workflow runs from the most recent 90 days. Branch ahead/behind calculations remain owned by PR #20117. The registry coordinates branch, PR, issue, CI-failure, and evidence collection. `tools/production_readiness_ledger.py` persists successful daily scan summaries and artifact SHA-256 digests to the dedicated `buddy/production-readiness-ledger` branch; this is history, not a readiness attestation.

## Run contract

- Run all applicable scans on every PR and the scheduled mainline cadence.
- Heavy scans may be scheduled or manually dispatched, but their skipped state must be visible.
- A scan failure must itself create a finding.
- Missing tools, permissions, credentials, or runners are BLOCKED_EXTERNAL, not success.
- Do not suppress a scan because a similar scan ran on another SHA.
- Never replace a comprehensive test command with a narrow generator or smoke test.
- Preserve raw machine-readable reports as CI artifacts with retention and digest metadata.
- Heuristic matches (TODO, FIXME, pass, NotImplemented, placeholder) are triage signals only; inspect context before classifying.

## Exit criteria

The catalog is fully covered only when every listed scan family has a defined command, scope, owner, cadence, failure policy, and evidence destination. A family may be marked not applicable only with a written rationale and reviewer.
