# Scan Regression Tracker

**Snapshot:** 2026-12-22  
**Authority:** Exact-head GitHub runs and artifacts; this table records observed regressions and candidate repair PRs, not completed fixes.

| Finding | Severity | Observed regression | Candidate repair | Current disposition |
|---|---|---|---|---|
| Secret scan | P1 | 51 redacted current-tree detections / 47 groups / 18 paths on scanned merge SHA `620840140b71dfbc88a63a86709718d311763785`; all manual review. | #20144 fixture cleanup; #20141 safe benchmark diagnostics; #20114 source PR | BLOCKED until occurrence-level review and exact-head current-tree/history scans |
| Governed correctness | P1 | `npm run test:governed` failed; speed 8/8, accuracy 3/4 on run 51009537699. | #20140 test-contract corrections; #20141 diagnostic improvements; #20133 staging branch | RETEST REQUIRED; thresholds unchanged |
| Runtime/certification evidence | P1 | Missing maximum sandbox matrix, runtime smoke/verification, production runtime smoke/verification, and 24-hour soak receipts. | #20132 evidence registry; existing certification workflow | BLOCKED; no synthetic receipts permitted |
| Reverse-engineering parser/CI | P1 | Wrong-container exception mismatch, OpenAPI/HAR JSON misrouting, malformed fixture and missing YAML dependency in required workflows. | #20138 | PENDING exact-head parser, formatter, Code Trust and matrix checks |
| PostgreSQL owner isolation | P1 | Earlier governed test job used admin database credentials; production-role verification still required. | #20138 provisions a non-superuser, non-BYPASSRLS buddy_app role and separate admin/app URLs. | PENDING exact-head PostgreSQL integration result |
| Knowledge-base new-document metadata | P2 | Newly tracked Markdown source could lack category/lifecycle/provenance and fail-closed evidence status. | #20139 | PENDING tests and catalog regeneration |
| Markdown audit history | P1 | Refresh must not drop removed paths or let changed blobs inherit prior review evidence. | #20143 | PENDING tests; source data not regenerated here |
| Buddy platform schema | P2 | Drizzle declares bot_profiles and alert_rules without matching ordered SQL migration. | #20142 | PENDING PostgreSQL migration test; no production migration run |
| Authorized Actions console/game companion | P2 | Actions page lacked an obvious device entry point; static control-plane snapshot needed Run Everything Now maximum-mode metadata. | #20137 | PENDING UI/Pages checks and manual second-screen test |
| Buddy UI branding | P2 | Default IDE co-pilot manifest carried competitor-branded naming. | #20145 | PENDING Pages and branding tests |
| Engineering scan fixture | P2 | Temporary Python source used a literal backslash-n instead of a newline. | #20146 | PENDING focused test |
| Model architecture conflict | P1 | MasterBot spec conflict between 45,038,208 and approved 54,342,144 parameter target. | #20134 decision record; follow-on registry/recipe migration still needed | SPECIFICATION DECIDED; implementation and training remain unverified |
| PR scope/duplication | P1 | Broad staging PRs overlap across parser, catalog, migration, and game companion work. | #20137-#20146 extract focused changes; #20121/#20125 require unique-diff reconciliation | DO NOT MERGE broad staging branches wholesale |

## Status rules

- A candidate repair PR is not a completed repair.
- A source change is not repository-tested until the final exact head has passing required checks.
- A passing unit suite is not sandbox, integration, live, or production verification.
- Preserve previous failures and add a new row/event when a regression recurs.
