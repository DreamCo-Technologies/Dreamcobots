# DreamCo Repository Future Plan and Recovery Ledger

**Snapshot date:** 2026-12-16 (local)  
**Canonical repository:** `DreamCo-Technologies/Dreamcobots`  
**Default branch:** `main`  
**Audited main SHA:** `fc4de700720a56a2b313c32dfc216cdea2671389`  
**Status:** Recovery in progress; this document is an inventory and governance contract, not a completion claim.

## 1. Executive state

The connected GitHub account exposes the canonical repository and specialist repositories. The first accessible repository listing page returned 23 repositories. A live pull-request search returned 82 open pull requests for the canonical repository: 74 have a base SHA different from current main, 65 are reported unmergeable by GitHub at this snapshot, and 40 are drafts. The private `ireanjordan24/dreamcobots` repository has one open PR (#7); the accessible `ireanjordan24/Dreamcobots-frontier-trust` repository has no open PRs. Gmail search returned an estimated 201 matching failure-related threads, with additional pages available.

These are different populations:
- Pull requests are GitHub work items, not necessarily defects.
- Gmail threads are notifications, not unique root causes.
- Workflow failures on old commits must not be represented as current-main failures without exact-SHA verification.
- A skipped or cancelled job is not a passing job and is not automatically a product defect.

The latest main commit observed during this audit is `fc4de700720a56a2b313c32dfc216cdea2671389`. The latest main Repository Test Matrix run reported 17 Universal Verification checks passed, 2 failed, and 11 skipped. The governed test sub-suite reported 365 passing tests and 4 failures. The four failures are concentrated in DreamSearch: the Markdown-document index reported 0 instead of 2,014; two browser-index parity tests threw `Invalid or unexpected token`; and the DreamSearch page suite failed while evaluating the malformed generated browser index. The production application build passed in that run. The current mainline is therefore **not test-ready as a whole**.

## 2. First confirmed failure clusters

| ID | Source / revision | Evidence | Root-cause classification | Required disposition |
|---|---|---|---|---|
| B1-001 | Main `fc4de700`, Repository Test Matrix run `49936758077`; Code Trust run `49936573669` | 365 governed tests passed and 4 failed: Markdown document count was 0 instead of 2,014; two browser-index parity tests raised `Invalid or unexpected token`; the DreamSearch page suite failed on generated browser JavaScript | Search-index generator emits invalid JavaScript and the Markdown index is not populated into the separate documentation dataset expected by tests | Verify PR #19618's newline emission, separate Markdown index coverage, canonical JSON parity, and page runtime tests on exact head |
| B1-002 | Main `fc4de700`, deployment-cost check | Public static site measured at 54.03 MiB against a 52 MiB cap | Actual 2.03 MiB budget overage | Evaluate PR #19616 compaction; verify all deterministic generators and exact site size without raising the cap or dropping data |
| B1-003 | PR #19615, head `8e03a77c` | Safe Formatter run `49937137265`: Ruff lint passed; Ruff format reported `tests/test_dora_aft.py` would be reformatted. The separate #19616 run reported four other files needing formatting | Formatting defects in the changed Python files, not a lint failure | Format the exact changed files with the pinned Ruff/Black versions; preserve behavior and rerun exact-head formatter and tests |
| B1-004 | PR #19619 predecessor run, commit `998d844` | Complaint API test expected a doubly escaped whitespace expression while source contained a normal `recordType: "buddy_complaint"` property | Test assertion mismatch, not evidence that the route is broken | Keep the corrected assertion in the current mainline-based PR and verify its exact head |
| B1-005 | PR #19619 predecessor run, commit `998d844` | Documentation Catalog failed because both Markdown requirements audit JSON snapshots were stale | Generated evidence drift | Regenerate both snapshots from the exact branch tree; validate paths, blob hashes, and retained stale evidence |
| B1-006 | PR #19618, head `d76f1f8f` | PR description and test history identify literal backslash-n output in generated browser index JavaScript and incorrect expectation that Markdown docs are embedded in the JSON index; exact-head workflows were queued when last checked | Generated search-index runtime and test-contract defect | Verify generated JS syntax, JSON parity, separate Markdown index coverage, and all search tests on the exact head |
| B1-007 | PR #19620, head `03dcf3b9` | Recipe fixture used `tokenizer_fit_method` where the builder reads `tokenizer.fit_method` | Test fixture schema mismatch | Verify the corrected fixture, recipe contract, and 45M artifact gate; do not claim trained weights |

### Security interpretation

The PostgreSQL log entries `buddy_conversation_rls_requires_non_bypass_database_role` and RLS policy violations were observed while the integration test exercised the expected rejection paths for bypass and cross-owner writes. They are **not classified as defects** based on those log lines alone. The isolation contract must remain fail-closed; only an independently failing assertion or an incorrect database role configuration is a repair target.

## 2A. Mainline deployment and preflight findings

Additional exact-main evidence from Repository Test Matrix, Code Trust, Buddy Fleet Execution Map, Live Dashboard, Deploy Buddy Website, and Master Preflight runs on `fc4de700720a56a2b313c32dfc216cdea2671389`:

| ID | Evidence | Classification | Disposition |
|---|---|---|---|
| B1-008 | Deploy Buddy Website run `49936757911`: static site measured 53.42 MiB against the 52 MiB limit | Current main deployment budget failure | PR #19616 compacts 16 public JSON mirrors and claims a 2,191,718-byte reduction. Its estimate was based on an older 54.03 MiB snapshot; recalculate on the latest main and verify the exact PR branch with `npm run buddy:deployment-cost-check` before accepting it |
| B1-009 | Master Preflight run `49937802694`: RC-4 blocked on safe relative Markdown links in `docs/knowledge/CORE_OPERATING_HANDBOOK.md` and `docs/MARKDOWN_CATEGORY_INDEX.md` | Broken internal documentation links | Corrected the exact safe rewrites in this recovery branch; re-run Master Preflight and Documentation Catalog on its latest head |
| B1-010 | Deploy preflight claim-trust report: `sandbox_soak=false`, `claimable=false`; missing 24-hour tick/history/report and no independent Buddy learning demonstration | Evidence/claimability blocker, not the static-site size failure | Keep frontier/learning claims unproven until a real 24-hour soak and independent baseline/candidate/holdout/safety/regression evidence exist |
| B1-011 | Main Code Trust run `49936758127`, Fleet Execution Map run `49936884770`, and Live Dashboard run `49936758026` | Generated DreamSearch browser index and Markdown ranking contract; browser JS has `Invalid or unexpected token`, and the main index reports zero indexed Markdown docs | Search repair is in #19618; #19616 overlaps with and extends that repair. The exact-head test now combines the base index and Markdown-document index; re-run all affected checks |
| B1-012 | Full System Certification run `49931990952` on older main commit `cac63de`: missing `runtime_smoke` and `verification` evidence | Historical certification evidence gap on that SHA | Do not treat this older run as a current-main result; require a fresh certification receipt on the current main SHA after its prerequisites pass |

The missing 24-hour soak and learning demonstration are not fabricated to satisfy deployment. The deployment job's fatal error in run `49936757911` was the 53.42 MiB static-site budget; the claim-trust report returned an informational non-claimable result.

## 3. Current PR recovery queue

Live open-PR inventory returned 82 entries. The current-main-based PRs with the most immediate relevance are:

- #19620 — 65-division recipe policy fixture
- #19619 — governed Buddy complaint intake and bounded repair
- #19618 — generated browser search index and Markdown coverage
- #19616 — public static-site size budget
- #19615 — DoRA/AFT binding assertion and formatter
- #19614 — earlier DoRA binding assertion repair; base SHA differs from current main
- #19610 — searchable knowledge base and lossless Markdown consolidation
- #19607 — Buddy home category navigation; merge conflict reported
- #19578 — evidence-gated Buddy PR healer and repair distillation; draft

PRs #19614, #19607, and older work must be rebased or superseded only after inspecting their changed files and history. Do not merge a stale branch merely because its title matches a current issue. Do not close an older PR until its unique changes are either preserved in a current branch or explicitly documented as obsolete.

## 4. Batch protocol: 50 issues per batch

Each batch contains up to 50 **deduplicated root-cause work items**, not 50 email notifications. The ledger uses these states:

- `DISCOVERED`: evidence found, not yet reproduced.
- `REPRODUCED`: failure reproduced on a pinned SHA.
- `ROOT_CAUSE_CONFIRMED`: failing condition and affected owner identified.
- `PATCHED`: code or test correction committed to a feature branch.
- `VERIFIED`: required tests pass on the exact patched SHA.
- `PR_READY`: PR review, required checks, and base compatibility are satisfied.
- `MERGED`: merge commit and resulting mainline SHA recorded.
- `BLOCKED_EXTERNAL`: requires a credential, external service, hardware, or owner decision not available to CI.
- `WONT_FIX_WITH_REASON`: duplicate, obsolete, unsafe, or unsupported request with rationale and provenance.

Every issue record must include:
1. Stable issue ID and deduplication key.
2. Repository, PR/issue number, workflow/run ID, job ID, and exact commit SHA.
3. First and most recent observed timestamps.
4. Failure excerpt and authoritative GitHub source URL.
5. Reproduction command and environment.
6. Root cause, affected files, and blast radius.
7. Patch commit, tests, test output, and exact verification SHA.
8. PR URL, base SHA, head SHA, merge status, and resulting main SHA.
9. Related Gmail thread IDs as notification references only.
10. Remaining risk, external dependency, or reason for closure.

**Batch 1 capacity:** 50 items. Seven root-cause clusters are currently populated above; remaining slots stay unassigned until evidence is retrieved. No defect is invented to fill the batch. Continue with the next Gmail page and GitHub workflow/PR evidence until 50 unique work items are accounted for, then open Batch 2.

## 5. Twelve repository workstreams

| Workstream | Scope | Exit evidence |
|---|---|---|
| W01 — Core runtime and Command Center | API contracts, authentication, owner isolation, health/readiness, UI truth, persistence | Integration tests, browser checks, health and readiness receipts |
| W02 — Buddy learning and self-improvement | retrieval, progressive hints, confidence calibration, learning ledger, reviewable feedback | Reproducible learning evaluations and holdout results |
| W03 — Specialist fleet and divisions | canonical bot registry, 65 divisions, four role assignments per division, runtime routing | Duplicate-free inventory, division contracts, offline and sandbox E2E |
| W04 — 120-target Model Foundry | 65 MasterBots plus 55 Domain Models, separate identities and evidence | 120 independent manifests/checkpoints/evaluation identities; no collapsed targets |
| W05 — Training and data rights | authorized datasets, provenance, split hashes, DoRA/AFT, checkpoint integrity | Rights receipts, tokenization and masking tests, real weight-update receipts, holdout evaluation |
| W06 — Data science and benchmarks | benchmark registry, baselines, metrics, statistical evaluation, drift | Versioned datasets, methodology, reproducible scores, uncertainty and regression reports |
| W07 — Research and model routing | model/provider catalog, capability routing, quality-first selection, fallback evaluation | Dated provider evidence, task-level benchmark comparisons, license and security review |
| W08 — Repository intelligence and PR recovery | Gmail alert indexing, GitHub exact-head reconciliation, root-cause grouping, branch repair suggestions | Read-only alert ingestion, deduplicated ledger, exact-SHA evidence, review-branch-only writes |
| W09 — Documentation and knowledge architecture | source maps, taxonomy, searchable MD/MDX index, duplicate/conflict register, provenance | Every tracked Markdown path indexed, source blob SHA retained, link and catalog checks pass |
| W10 — Governance and security | secrets, permissions, consent, privacy, audit trail, supply chain, approval boundaries | Security gates pass; no credential exposure; human authorization for consequential actions |
| W11 — Product, creator, and revenue | GameTitan, media/creator rights, DreamPayments, sales and permitted revenue workflows | Working sandbox flows, consent/license proofs, measured unit economics; no guaranteed revenue claims |
| W12 — Release, sandbox, and operations | local reproducibility, deployment cost, smoke tests, rollback, monitoring, operational receipts | Clean install/build, test and sandbox evidence, external dependencies explicitly separated |

## 6. Documentation volumes and source map

The knowledge base must be navigable by humans, Buddy, Google, and data-science tooling. Consolidation is additive: original files remain at their source paths unless a separately reviewed migration explicitly preserves redirects and provenance.

| Volume | Primary contents | Source map must point to |
|---|---|---|
| V01 Architecture | system boundaries, service topology, APIs, schemas, runtime diagrams | root architecture documents, `docs/`, `schemas/`, `shared/`, `server/` |
| V02 Buddy and Runtime | Buddy OS, Command Center, memory, routing, specialist runtime | `buddy/`, `buddy_os/`, `server/`, `client/`, `website/` |
| V03 Training and Model Foundry | curriculum, 120 targets, 65 divisions, DoRA/AFT, checkpoints | `training_college/`, `buddy/learning/`, model-foundry tools, training reports |
| V04 Data Science and Research | datasets, evaluation, statistics, benchmarks, research methods | `data/`, `datasets/`, `benchmarks/`, research docs and manifests |
| V05 Governance and Historical Evidence | privacy, consent, security, approvals, audit ledgers, incidents | `governance/`, `security/`, `reports/`, historical snapshots and PR records |
| V06 Product, Revenue, and Creator | GameTitan, media studio, creator rights, payments, sales, product specifications | `buddy/gaming/`, `media_studio/`, product docs, revenue and integration policies |
| V07 Engineering and Operations | CI, test matrix, release, sandbox, deployment cost, local developer workflows | `.github/workflows/`, `tools/`, `scripts/`, runbooks and test registries |

Each volume requires:
- An index with direct links to original canonical files.
- A source map with exact path, blob SHA, size, and source revision.
- A duplicate register distinguishing byte-identical duplicates from semantic overlap.
- A conflict register that preserves both claims and records the owner and resolution evidence.
- A historical section that never rewrites the original event record.
- A generated manifest consumed by Buddy and search, with deterministic `--check` validation.

## 7. Sixteen-PR implementation sequence

The 16 PRs are work packages, not permission to create duplicate subsystems. Combine adjacent work when the canonical owner and verification boundaries are identical. Keep each PR reviewable and based on the latest main SHA.

1. Repository inventory, source provenance, and live PR/failure ledger.
2. Mainline Universal Verification Engine failure isolation and exact reproductions.
3. DreamSearch generator/runtime and browser-index parity.
4. Markdown audit snapshot reconciliation and searchable category catalog.
5. Buddy PR-healer read-only Gmail/GitHub evidence intake.
6. Deduplicated failure classifier and 50-item batch ledger.
7. Safe branch freshness/rebase planner with exact-base and exact-head checks.
8. Review-branch-only repair executor with allowlisted edits and no auto-merge.
9. Core runtime health/readiness and authenticated persistence contracts.
10. Fleet registry, division assignment, and offline sandbox evidence.
11. 120 independent target manifests and crosswalk reconciliation.
12. Training College/DoRA/AFT verified data binding and actual update receipts.
13. Dataset licensing, provenance, contamination and holdout governance.
14. Creator rights, consent ledger, and KMS/HSM-backed signing evidence.
15. Product/revenue integrations with sandbox-only financial and external-action boundaries.
16. Full-system test, sandbox, security, performance, and release-readiness receipts.

## 8. Required future behavior for Buddy PR recovery

Buddy's PR recovery system must be conservative by default:

1. Read Gmail notifications as an alert index; fetch authoritative workflow jobs, logs, PR files, and checks from GitHub.
2. Pin every diagnosis to the exact failed commit and current main SHA.
3. Group repeated notifications by workflow, job, failing assertion, stack fingerprint, and changed-file range.
4. Identify the canonical owning subsystem and detect duplicate PRs before creating work.
5. Produce a minimal patch proposal with test coverage and security impact.
6. Create or update only a dedicated feature branch after policy checks.
7. Rebase/update a branch only when the merge base and file overlap are understood; never force-push or overwrite user changes.
8. Run focused tests first, then the relevant required matrix and security gates.
9. Re-read the branch head after every write and bind results to the final SHA.
10. Open a reviewable PR; never merge, deploy, trade, spend, close issues, or promote training without a separately authorized gate.

The healer must preserve failure history and report `fixed`, `still failing`, `superseded`, `blocked`, and `not reproduced` distinctly.

## 9. Canonical readiness states

Use the repository lifecycle consistently:

`CATALOGUED → DESIGNED → IMPLEMENTED → REPOSITORY_TESTED → SANDBOX_TESTED → INTEGRATION_TESTED → LIVE_VERIFIED → PRODUCTION_READY`

A green workflow alone is not proof of production readiness. A plan, catalog entry, mock, fixture, synthetic checkpoint, or skipped test does not count as implementation or training evidence. The 45,038,208-parameter MasterBot specification and the 65 + 55 independent target count must remain separate from actual trained-weight evidence.

The full repository is test-ready only when:
- All merge-blocking checks pass on the exact current main SHA.
- Required PRs are merged or explicitly superseded with all unique changes preserved.
- No unresolved high-severity security, data-rights, privacy, or correctness blockers remain.
- Local setup, build, targeted tests, integration tests, and sandbox smoke tests have reproducible receipts.
- External dependencies and missing credentials are documented as explicit blockers rather than silently skipped.
- The final inventory and Markdown source maps match the exact resulting main tree.

## 10. Provenance and change log

- Live GitHub repository inventory: connected GitHub account, listing page 1, 2026-12-16.
- Live PR inventory: GitHub search for open PRs in `DreamCo-Technologies/Dreamcobots`, 82 returned, 2026-12-16.
- Gmail failure inventory: Gmail query over DreamCo/Dreamcobots/frontier-trust failure terms, estimated 201+ matching threads, first 50-page sample inspected, 2026-12-16.
- Main Repository Test Matrix: run `49936758077`, main SHA `fc4de700720a56a2b313c32dfc216cdea2671389`.
- Safe Formatter: run `49937137265`, PR #19615 head `8e03a77ceb856f314efc4d6d88e30b19833e64f1`.
- Complaint API tests: run `49936574648`, predecessor PR commit `998d844`.
- Documentation Catalog: run `49936573791`, predecessor PR commit `998d844`.
- Deployment cost evidence: included in Repository Test Matrix run `49936758077`.
- This file is a new additive planning and evidence ledger. It does not replace prior architecture, training, governance, or historical records.

## 11. Change log

| Date | Change |
|---|---|
| 2026-12-16 | Initial live repository, PR, Gmail, and workflow audit. Added 12 workstreams, seven documentation volumes, 16-PR sequence, batch protocol, and first seven confirmed failure clusters. |

## 12. Expanded accessible PR inventory

| Repository | Open PRs | Notes |
|---|---:|---|
| `DreamCo-Technologies/Dreamcobots` | 81 | After closing duplicate PR #19582: 73 base SHAs differ from current main; 64 reported unmergeable; 39 drafts. The initial inventory before the duplicate closure was 82/74/65/40. These are snapshot indicators, not automatic closure/merge decisions. |
| `ireanjordan24/dreamcobots` | 1 | PR #7, Swift OpenRouter provider option encoding; requires its own exact-base review. |
| `ireanjordan24/Dreamcobots-frontier-trust` | 0 | No open PRs returned by the live search. |


## 13. Existing Buddy PR-healer implementation review

The canonical implementation is already present as draft PR #19578, branch `codex/autonomous-pr-healer-distillation`, latest reviewed head `d61b0beb23cf8e2c699a38e2f38552c6c9e20190`, with six changed files. Do not create a competing healer subsystem.

Changes made during this recovery effort:
- Reduced the per-run limit from 80 to 50 across workflow input, CLI default/validation, test fixture, and documentation.
- Added paginated discovery so a 50-item batch can advance beyond the first page.
- Added a non-sensitive triage receipt comment bound to source head SHA, main SHA, and a fingerprint of check-run IDs/statuses/conclusions, mergeability, and mainline distance. This lets changed checks, a new PR head, or a new main SHA be reconsidered without repeating an unchanged result forever.
- Restricted automatic reconciliation to PRs whose actual base branch is `main`.
- Corrected the no-patch path so a PR with failed required checks is escalated rather than falsely reported as already green.
- Added regression tests for exact-state skip behavior and retryable main advancement.

**Still not merge-ready:** the healer runs pytest in a separate source snapshot with a reduced environment, but that is not an OS/container/network sandbox. It does not reproduce every original check family (including Rust, Swift, browser, deployment, and external-service checks), and it has no LLM patch-synthesis adapter. Keep it draft until its tests pass and the execution isolation and full-check verification boundary are accepted or implemented. No PR fleet run or healing result is claimed.

## 14. PR verification snapshot

- PR #19618 search-index repair: Documentation Catalog, Safe Formatter, PR Quality Gate, and Master Preflight reported success at the last poll; the Repository Test Matrix and several other gates were still queued/in progress. This is partial progress, not a full green result.
- PR #19616 static-site budget repair: Safe Formatter failed because four changed Python files need Ruff formatting: `tools/audit_markdown_implementation_gaps.py`, `tools/build_buddy_learning_os_connection_graph.py`, `tools/generate_buddy_category_system_registry.py`, and `tools/generate_command_center_data.py`. Other checks were still running or cancelled at the last poll.
- PR #19615 DoRA/AFT: Training Strategy College Contract and several quality checks passed, but Safe Formatter and Code Trust failed on the reviewed head. Do not mark the DoRA/AFT change ready until the formatting and Code Trust failures are resolved.
- PR #19621 this recovery ledger: its workflow checks were queued/pending at the last poll. This documentation PR is not merged or certified.

## 15. Duplicate PR disposition

- Closed PR #19582 as superseded by #19619 after comparing the changed-file inventories and all 18 shared complaint implementation/test/workflow files. The newer main-based PR preserves the complaint route, owner-isolation tests, intake tooling, Command Center, complaint documentation, and test coverage, while carrying current-main updates and generated Markdown audit snapshots. A supersession comment was posted; the old branch and history remain available.
- The canonical complaint implementation remains PR #19619. Its exact-head CI is still pending/in progress; closing the duplicate is not a claim that the newer PR has passed or merged.

