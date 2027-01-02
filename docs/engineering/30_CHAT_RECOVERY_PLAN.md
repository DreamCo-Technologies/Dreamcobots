# DreamCo / Buddy — 30-chat recovery plan

**Updated:** 2026-12-26  
**Primary repository:** `DreamCo-Technologies/Dreamcobots`  
**Supporting repositories:** `ireanjordan24/Dreamcobots-frontier-trust`, `DreamCo-Technologies/dreamco-swift-platform`

## Operating rules

- GitHub workflow runs, exact commit SHAs, PR diffs, review state, and test artifacts are authoritative. Gmail is read-only failure intake.
- Consolidate repeated alerts into root causes; preserve original failure labels and history.
- Implement in isolated, reviewable PR branches and add regression tests for every code repair.
- Never push directly to `main`, weaken gates, fabricate benchmark/training/readiness receipts, rotate secrets, spend money, deploy, or dispatch production work without the required owner-controlled approval.
- Merge only after the exact final head has all required checks green, required human reviews, no unresolved blocking review threads, a current base, and a safe mergeability state.
- A plan, registry entry, configuration, queued job, or test recipe is not evidence of a trained model or live capability.

## Thirty workstreams consolidated from the prior conversations

| # | Workstream | Scope and acceptance evidence | Current tracking / state |
|---:|---|---|---|
| 1 | Repository and PR inventory | Enumerate open PRs across all three repositories; record base/head SHA, review state, checks, dependencies, and superseded work. | Root-cause register; inventory still requires full refresh. |
| 2 | CI baseline and PR quality | Fix syntax, dependency, test-discovery, workflow contract, and exact-head failures without reducing test coverage. | Dreamcobots #20125, #20138, #20768; repairs pending checks. |
| 3 | Root-cause registry | Keep a single machine-readable findings DB with evidence, severity, PRs, files, run IDs, exact SHAs, and regression state. | #20132; 58 findings recorded, verification pending. |
| 4 | Daily scan catalog and Run Everything | Catalog every scan, source, schedule, dependency, severity, and daily/max mode; publish catalog and evidence. | #20132, #20146; exact-head checks pending. |
| 5 | Scan history and regression tracking | Preserve new/recurring/fixed/regressed labels and immutable run evidence; avoid duplicate registries. | #20132; latest run set appended. |
| 6 | False-readiness audit | Distinguish specified, planned, implemented, repository-tested, sandbox-tested, integration-tested, live-verified, and production-ready. | #20132; Stripe and missing runtime receipts remain blockers. |
| 7 | Secret scanning and supply chain | Investigate every current-tree and full-history finding; retain default scanner rules; allow only exact path-scoped public metadata exceptions. | #20144, #20142; 54 findings in observed scan, still release-blocking. |
| 8 | Dependency and toolchain health | Patch vulnerable dependencies, align scanner toolchains, lock versions, and verify SBOM/Grype. | #20125, #20359, #20131; exact-head checks pending. |
| 9 | Database schema and migrations | Reconcile Drizzle schema with PostgreSQL migrations; test idempotence and indexes against real PostgreSQL. | #20142; migration added, exact-head database tests pending. |
| 10 | Owner isolation and RLS | Verify private conversations/messages and Command Center data under non-superuser, non-BYPASSRLS roles. | #20142 and related branches; retain denial tests and least privilege. |
| 11 | Gmail productivity and failure intake | Read-only Gmail triage, OAuth registration, safe drafts, provenance, and explicit send/repair approvals. | #20125, #20142, #20144; OAuth route repair committed, checks pending. |
| 12 | Buddy safe repair | Restrict deterministic repairs to allowlisted generated artifacts; require approved issues and review branches; no auto-merge or issue closure. | #20142; workflow permission regression repaired, exact-head tests pending. |
| 13 | Reverse engineering | Secure intake, redaction, parser safety, clean-room generation, API/HAR/OpenAPI support, and syntax/lint regression tests. | #20138, #20142, #20144; parser and syntax repairs committed, checks pending. |
| 14 | Local-first Buddy runtime | Prefer local/offline and local-network capability; cloud providers are optional fallbacks; report actual connection truth. | #20125, #20142; local provider status aligned, credentials/runtime remain unverified. |
| 15 | Model routing and provider registry | Align lab matrix, canonical router, credential state, model pinning, and provider execution evidence. | #20125, #20142; configuration repair committed, live execution not claimed. |
| 16 | 120 independent training targets | Preserve exactly 65 MasterBots plus 55 domain models; no collapsing or shared trainable weights. | #20134 and training registries; architecture and recipe checks pending. |
| 17 | MasterBot architecture | Use the latest approved 54,342,144-parameter specification; reconcile topology and tests consistently. | #20134; architecture PR pending its exact-head checks. |
| 18 | Training receipts and compute governance | Require tokenizer evidence, nonzero loss/gradients, pre/post weight SHA delta, evaluation, private holdout, signed tickets, and compute approval. | Foundry/training workstreams; no live training claim without receipts. |
| 19 | Model fleet health | Track all 120 targets independently; distinguish catalogued, runnable, trained, evaluated, and live-connected states. | #20134, #20137 and model progress workflows; exact evidence incomplete. |
| 20 | Benchmark reliability | Add bounded, redacted failure diagnostics; preserve benchmark identity, private holdout separation, and quality thresholds. | #20141 and Frontier #14/#15; workflow approval/checks outstanding. |
| 21 | Frontier Trust learning proof | Fix imports, dynamic fleet counts, failure-watch and learning evidence; benchmark results must bind exact model/checkpoint SHA. | Frontier #15 and #14; all observed checks require action. |
| 22 | Swift compiler and artifacts | Make SIL/symbol inspection output deterministic and toolchain-aware; retain reproducible build evidence. | Swift #25 head `5ca87c5e`; fixed Makefile shell substitution after exact job failure; 3 checks queued. #24 closed unmerged. |
| 23 | Command Center and recovery control plane | Surface real scan, PR, model, failure, and readiness state; no synthetic success counters. | #20128, #20132; checks and source reconciliation pending. |
| 24 | Cross-device and personal assistant | Device permissions, local-network controls, privacy, camera/media and phone workflows; approval gates for external actions. | #20115; readiness contract draft, integration verification pending. |
| 25 | Gaming companion | Keep game companion isolated from general assistant and enforce authorized platform actions. | #20137; draft, CI pending. |
| 26 | Business opportunity network | Local-first resource discovery, provenance, eligibility, freshness, and safe Google discovery. | #20114; large PR, requires complete test/review verification. |
| 27 | Revenue and SMB workflows | Build plans, customer intake, campaign drafts, and revenue workflows with explicit approval; no guaranteed earnings claims. | Related Buddy business workflows; planned/partial until integration receipts exist. |
| 28 | Consent, identity, media and legal | Consent vault, likeness licensing, retention, deletion/export, and human approval for sending or publishing. | Legal/media workstreams; each capability needs implementation and consent evidence. |
| 29 | Buddy product identity, creator UX and competitive parity | Benchmark leading companion, agent, coding-assistant and computer-use products; close measured capability gaps while delivering Buddy-owned UX, persistent memory, warm proactive assistance, local-first execution, browser/computer use and explicit approval gates. | #20115, #20128, #20145; competitive parity matrix and end-to-end proof still required. |
| 30 | Production certification and release | Exact-head test matrix, runtime smoke, sandbox soak, security scans, SBOM/Grype, Stripe readiness, Pages links, and live-provider evidence. | #20125, #20132, #20134, #20142; blocked until real evidence and required checks complete. |

## Dependency-ordered execution and merge sequence

1. **Unblock workflow execution and repair baseline failures:** #20125, #20138, #20142, #20144, #20146, #20768, and dependency PRs. Keep fixes on existing branches and retest exact heads.
2. **Resolve security and database prerequisites:** complete scanner review, current-tree/full-history scans, migration integration, and least-privilege RLS tests.
3. **Reconcile evidence and architecture:** #20132, #20134, #20139, #20143; validate all generated catalogs and the 120-target architecture.
4. **Verify model and benchmark work:** #20141, Frontier #14/#15; require actual evaluation/training receipts before any trained/live status.
5. **Verify product workstreams:** #20114, #20115, #20128, #20137, #20145 and related UI/product branches.
6. **Verify Swift:** #25 after its queued Swift Platform CI completes; treat #24 as superseded/closed, not merged.
7. **Merge serially, not all at once:** after each dependency PR merges, update dependent branches to the new base, rerun required checks on their new exact heads, resolve reviews, and merge only when green.
8. **Post-merge verification:** run main-branch certification, Pages/link checks, API readiness and runtime smoke. Keep Stripe `/api/ready=503` blocked until required owner-controlled configuration is supplied.

## Current merge gate

**Live snapshot:** 2026-12-26 21:22 UTC. GitHub exact-head checks are authoritative.

- Dreamcobots main SHA: `2e9af65074a015dcd3c126606437e98aff269dd1`; branch API reports main unprotected. No repository settings changed; owner review required.
- Complete open PR inventory: Dreamcobots 107 (57 drafts, 50 non-drafts; 67 not updated since Dec 20), Frontier Trust 5, Swift Platform 1. PR #18975 remains stacked on `feat/cap11-consent-vault-phase1-20261201`.
- Integration branch graph: #20125 (252 commits/106 files), #20142 (82/47), #20132 (155/32), #20138 (45/30), #20146 (11/8), #20768 (5/4). They are based on the same main SHA but diverge and overlap. No branch-to-branch merge or duplicate closure until file-by-file reconciliation and exact-head CI.
- PR #20125 has 57 workflow runs in `action_required` and no jobs created. A repository owner/maintainer must approve the pending workflows in GitHub; these are not source failures or passes. Frontier Trust PRs #15/#14/#13 have the same approval gate.
- PR #20142 current head `1e89c8f3ab610e289e45d1cfec71d5e20bde9403`: database migration, parser/router/redaction/dependency fixes, path-scoped Gitleaks contract, `es-toolkit@1.54.0`, local-chat timeout correction, scan-catalog mirror, and bounded GitHub API retry. Exact-head checks 43 queued, 1 skipped, 1 external status failure.
- PR #20142's guarded review-branch refresh job is queued to regenerate Markdown audit/catalog and Buddy artifacts on the PR branch only. Link, generator and audit checks remain pending.
- PR #20768 current head `7cc0017b540edfaf3d94af4ee3510e1972cc7387`: Dependabot auto-merge disabled by default, same-repo/main scoped, admin-read token gated, exact-head checked; four static policy tests. Checks 20 queued, 1 in progress, 3 skipped, 1 external status failure.
- PR #20132 current head `4ba64f85a0dc2dbfdee108f3373cec7cdece177e`: 3 workflow runs queued and 39 cancelled after successive head updates; current check set is not green.
- PR #20138 current head `405cb659b572f9d44c66dc17f9cb9a19101c6162`: 30 workflow runs queued, 4 pending, 3 cancelled; overlapping changes are represented in #20142.
- PR #20146 current head `c0373858a80dab85e179000ca2ce53e356fbb087`: overlapping scan/RLS/parser work represented in #20142; keep draft until exact-head reconciliation.
- PR #20125 remains the broad baseline branch; do not treat its 57 action-required runs as green.
- PR #20359's dependency update is included in #20142's patched lockfile; re-evaluate after base integration.
- PR #20134 remains specified, not trained. 65 MasterBots and 55 Domain Models stay independent; no training or parameter-count evidence is inferred.
- Swift Platform PR #25's cancelled build/lint/test/inspection job was re-queued; two other checks remain successful.
- CodeQL API rate-limit failures on PR #20114/#20131 could not be rerun through the current connection (GitHub 403); keep CodeQL required and fail-closed.
- Secret findings remain manual-review-required. Runtime smoke, sandbox and production receipts remain outstanding.

**Merge rule:** No PR is certified merge-ready from the observed evidence. Continue isolated repairs and exact-head verification. No main pushes, force-pushes, merges, deployments, production dispatches, secret changes, or branch-protection changes.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-local-chat-adapter.ts](server/buddy-local-chat-adapter.ts)
- [tools/buddy_branch_recovery.py](tools/buddy_branch_recovery.py)
- [tools/buddy_branch_recovery_executor.py](tools/buddy_branch_recovery_executor.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-local-chat-adapter.test.ts](tests/buddy-local-chat-adapter.test.ts)
- [tests/test_buddy_branch_recovery.py](tests/test_buddy_branch_recovery.py)
- [tests/test_buddy_branch_recovery_executor.py](tests/test_buddy_branch_recovery_executor.py)
