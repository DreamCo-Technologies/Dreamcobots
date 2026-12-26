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
| 22 | Swift compiler and artifacts | Make SIL/symbol inspection output deterministic and toolchain-aware; retain reproducible build evidence. | Swift #25; two checks passed, Swift CI queued; #24 closed unmerged. |
| 23 | Command Center and recovery control plane | Surface real scan, PR, model, failure, and readiness state; no synthetic success counters. | #20128, #20132; checks and source reconciliation pending. |
| 24 | Cross-device and personal assistant | Device permissions, local-network controls, privacy, camera/media and phone workflows; approval gates for external actions. | #20115; readiness contract draft, integration verification pending. |
| 25 | Gaming companion | Keep game companion isolated from general assistant and enforce authorized platform actions. | #20137; draft, CI pending. |
| 26 | Business opportunity network | Local-first resource discovery, provenance, eligibility, freshness, and safe Google discovery. | #20114; large PR, requires complete test/review verification. |
| 27 | Revenue and SMB workflows | Build plans, customer intake, campaign drafts, and revenue workflows with explicit approval; no guaranteed earnings claims. | Related Buddy business workflows; planned/partial until integration receipts exist. |
| 28 | Consent, identity, media and legal | Consent vault, likeness licensing, retention, deletion/export, and human approval for sending or publishing. | Legal/media workstreams; each capability needs implementation and consent evidence. |
| 29 | Buddy product identity and creator UX | Buddy-owned UI/IDE branding, accessible product flows, and competitive local-first execution. | #20145; draft, exact-head verification pending. |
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

No PR in this inventory is certified merge-ready solely from the evidence currently observed. Latest snapshots: #20125 head `b5530647574e6f34225b5a09fe5afffc4ff3fc74` has 57 checks (52 queued, 1 pending, 4 cancelled); #20132 plan head `f26a53f28e3a6b61675905cef2a7aec5fc15e272` has not yet returned a workflow run; #20134 head `9b570a0905a411e4904a7819261b3896217d874f` has 67 checks (50 queued, 13 pending, 4 cancelled); #20142 head `dfd23481c57af333fde2f373c449f27499dba3af` has 44 checks (27 pending, 14 queued, 3 cancelled); #20143 has 29 approval-required checks; #20144 has 52 checks (48 queued, 4 cancelled). Frontier Trust #14/#15 have 18/21 approval-required checks. Swift #25 has two successful workflows; its previously cancelled Swift CI job has been re-queued. No merge should occur until the exact-head gates and required reviews are satisfied.
