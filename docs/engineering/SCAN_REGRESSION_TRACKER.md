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


## 2026-12-26 follow-up

| Finding | First observed | Repair branch / commit | Regression status |
|---|---|---|---|
| Connection-policy managed-vault fixture mismatch | #20125 run `51688558892`, test 165 | #20125 `ec877550aedd794d95dbf265485470f99584ce23` | Repair committed; exact-head test pending. |
| Syft/Grype Go toolchain mismatch | #20125 run `51993513179` | #20125 `c7259963ce9657cec36188558e1e625ff7e4114e` | Repair committed; exact-head scanner rerun pending. |
| Gmail OAuth routes absent from canonical server | #20125 run `51993512456` | #20125 `f037c2b4cccd98384c8055b539e7a3897b35bd8f` | Repair committed; exact-head route contract pending. |
| Local open-model provider matrix stale | #20125 run `51992984143` | #20125 `0db57f747411be066483b64134c4ebdeee7a564f` | Repair committed; generator check pending. |
| Gitleaks public metadata exceptions not path-scoped | #20125 run `51993513108` | #20125 current head `0db57f747411be066483b64134c4ebdeee7a564f`; #20134 current head `b6bd4256c2387afc410fc8f152fef0c80ffe3e2b` | Exact allowlists and policy tests committed; current-tree and history scans pending. |
| Idempotency fixture below minimum length | #20134 run `51993516790` | #20134 current head `b6bd4256c2387afc410fc8f152fef0c80ffe3e2b` | Test corrected; migration contract pending. |
| Reverse-engineering test syntax error | #20768 runs `51994439251`, `51994439202`, `51994439260` | Corrected file present on #20125 current head `0db57f747411be066483b64134c4ebdeee7a564f` | Shared fix; #20768 rebase and exact-head checks pending. |
| Public scan catalog link target missing | #20132 Pages link check | #20132 current head `0796652f906bfe9a828f66df5e7790d2f3ebb67b` | Generated public JSON added; link check pending. |
| Production readiness unavailable | #20125 full folder audit run `51992984143` | No code bypass authorized | Still blocked: `/api/ready=503` due missing Stripe readiness configuration. |


| RLS test role provisioning | #20138 run `51410336104`, job `158852557867` | #20138 `82f73b1c80db5acb30be8211effb0e64e5ba47e6`; #20137 `ad0c3bb2f3c992948a823d219b93775b5bceff6b` | PostgreSQL DO-block delimiter corrected; exact-head non-superuser and owner-isolation tests pending. |


| 65-MasterBot recipe parameter target mismatch | #20134 run `51995883364`, job `160764510385` | #20134 head `ceaa04001a724f37cc708aa877fd8470e57519b4` | Generator now enforces 54,342,144 and test loads canonical MasterBot offline policy; 55 Domain Models remain separate; exact-head checks pending. |


| Shared RLS role-provisioning delimiter | #20146 run `51409637709`, jobs `158850137196` and `158850137600` | #20146 `1358c8fc19c9d16456d716236526c74aacf8c14d` | Both role-provisioning blocks corrected; exact-head non-superuser and owner-isolation tests pending. |


| Stale SSE cancellation assertion | #20142 run `51411486322`, job `158856532447` | #20132/#20137/#20138/#20139/#20142/#20143/#20145/#20146 review branches | Replaced obsolete error-text assertion with bounded adapter timeout, abort-on-disconnect, and actual `local_model_stream_failed` checks; exact-head reruns pending. |


| Complaint-intake test runner mismatch | #20142 run `51411486299`, job `158856525823` | #20125 `b5530647574e6f34225b5a09fe5afffc4ff3fc74`; #20142 `66d18d8e030db031e254ea0c9da63679292cbe02`; propagated to affected PR branches | Converted pytest-style functions to unittest; no dependency added; exact-head complaint API checks pending. |


## 2026-12-26 PR #20142 regressions

| Failure | First observed | Repair | Regression status |
|---|---|---|---|
| setup-python rejected `cache: false` | Run `51411486029` | #20142 `117b461b767c20cb45d148b44a677bd8fc430d28` | Pending exact-head Gmail checks. |
| Reverse-engineering parser invalid-type lint | Run `51411486164` | #20142 `05f0370cd874fb935d43dc8675ffbe3d2d555387` + tests `5af25558cf1716cde480e188cfb7ffa76bab64fe` | Pending exact-head Ruff and parser tests. |
| Safe Formatter shebang/import ordering | Run `51411486141` | #20142 `62d7efae7e893a66c62ca0523d010a2d0b27d37b`, `02eab8b41cc46833ff87d6331431561765048a0e`, `85340f2a12b4d2bf1c388bdac49b13bec09d9dc3` | Pending exact-head formatter. |
| Conversation SSE test asserted obsolete error message | Runs `51411486180`, `51411486322` | #20142 `b421480525c1c900bc6c84b5f504f7b633e7345e` | Pending exact-head test matrix. |
| Complaint workflow test prohibited read-only issue permission | Run `51411486299` | #20142 test repair committed before head `9de8bb07197ddc18c562174982c40ad1ffb693e3` | Pending exact-head complaint tests. |
| Reverse-engineering pytest syntax error | Run `51411486529` | #20142 `25539ba3c30f2b49ab4032af5c055482569ad699` | Pending exact-head PR Quality Gate. |
| Markdown audit history loss on deleted path | Run `51411486504` | #20142 `7f203a61e6d883572c0d7bec54fd992e2adb2be0` + `17de1190e176cc7b5fd27989aa27c6b3a83f7399` | Pending exact-head generated-artifact checks. |
| Local model lab/router mismatch | Runs `51411486101`, `51411486056` | #20142 `9de8bb07197ddc18c562174982c40ad1ffb693e3` | Pending exact-head generator/runtime checks. |
| Current-tree secret findings | Run `51411486350` | #20142 exact digest allowlists and synthetic fixture rewrites | Manual review + current-tree/full-history rescans pending; not closed. |
