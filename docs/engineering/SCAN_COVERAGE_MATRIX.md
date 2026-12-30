# Scan Coverage Matrix

**Snapshot:** 2026-12-22  
**Canonical definitions:** `config/engineering-scan-catalog.json`  
**Execution scope:** 19 daily steps; 45 maximum steps in `config/run-everything-now.json`.

| Domain | Cataloged / wired coverage | Evidence status | Known gap |
|---|---|---|---|
| GitHub PRs, issues and workflow checks | Existing hourly reconciliation and Run Everything daily step | PARTIAL | Current inventory has 97 open PRs; only selected batches received deep diff/log review. |
| Branch health and PR preservation | Existing branch-health and continuity scanners | WIRED; latest exact run not established here | All branches and historical PRs still require current exact-head reconciliation. |
| Repository connectivity | Existing repository-connection audit | WIRED | Organization/repository access discrepancies must remain distinct from deletion claims. |
| Runtime connections | Existing declared-vs-implemented audit | WIRED | A declaration is not an authenticated live connection. |
| Documentation-to-code traceability | Existing Markdown gap and notes-to-code scanners | WIRED | Semantic review of every Markdown file is not complete. |
| Knowledge-base catalog | Existing builder plus #20139 fail-closed new-document repair | PENDING | Exact-head test and generated catalog refresh required. |
| Markdown requirements audit | Existing per-file audit plus #20143 history-preserving refresh | PENDING | Must rerun against current tracked Markdown tree; stale evidence cannot be reused. |
| Buddy fleet accounting | Existing bot/division registry scan | WIRED | Registry counts do not prove model weights or runtime execution. |
| Model training evidence | Existing identity/evidence scan | PARTIAL | No complete 120-target training receipts were established in this recovery. |
| Trusted-code security | Existing trusted-code and supply-chain scans | BLOCKED | 51 redacted current-tree secret detections remain manual-review-required; history scan also required. |
| Benchmarks | Existing speed/accuracy and benchmark-gap scans | BLOCKED | Speed 8/8, accuracy 3/4 on observed certification run; governed correctness failed. |
| Sandbox coverage | Existing maximum sandbox matrix and runtime audits | BLOCKED | Required matrix/runtime receipts and 24-hour soak are absent. |
| PostgreSQL owner isolation | Existing integration tests; #20138 adds least-privilege role provisioning | PENDING | Exact-head non-superuser/non-BYPASSRLS two-account integration result required. |
| Production verification | Existing verification and smoke workflows | BLOCKED | Production runtime smoke/verification receipts absent. |
| Pages / Actions UI | Existing link and Actions health checks; #20137/#20145/#20146 candidate repairs | PENDING | Exact-head Pages link, control-plane and branding checks required. |
| External Gmail intake | Cataloged external connector dependency | EXTERNAL_DEPENDENCY | Read-only Gmail connector authorization and source reconciliation remain separate. |
| Unblocked context | Cataloged external connector dependency | EXTERNAL_DEPENDENCY | Authenticated Unblocked account/API capability remains separate. |
| Continuous learning | Existing scheduled evidence workflow | PARTIAL | Heartbeat/plan/receipt does not prove weight mutation; require optimizer/gradient and evaluation receipts. |

## Interpretation

Wired means a source and execution target exist. It does not mean the latest scan passed. External dependencies remain visible and are not silently treated as GitHub scan successes.
