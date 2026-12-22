# Master Implementation Plan — Whole-Repository Recovery and Buddy Production Readiness

**Repository:** `DreamCo-Technologies/Dreamcobots`  
**Planning baseline:** 2026-12-21  
**Execution model:** One coordinated program, delivered as dependency-ordered, reviewable pull requests.  
**Authority:** `main` and exact Git commit / workflow / test evidence. Gmail notifications are read-only intake, not proof of repository state.

## 1. Mission and completion definition

Bring every in-scope repository subsystem to a verifiable, supportable production state; recover valuable work from stale branches; eliminate reproducible failures without weakening gates; and make Buddy able to repeat the maintenance process under explicit owner-controlled permissions.

The program is complete only when:
1. Every tracked file, branch, open PR, open issue, workflow, integration, service, model target, and deployment dependency has a registry record or an explicit documented exclusion.
2. Every failure is assigned a stable ID, root-cause family, affected SHA, severity, owner, remediation PR, regression test, and disposition.
3. All retained branch work is classified by exact head SHA and merge base; unique commits are preserved and either recovered or explicitly dispositioned.
4. Every merge candidate passes the safe-merge contract in section 7.
5. Required tests, security checks, integration probes, rollback checks, observability, privacy, and live verification pass at the exact candidate SHA.
6. Buddy's automation is least-privilege, auditable, resumable, idempotent, local-first where possible, and cannot silently perform destructive or externally consequential actions.
7. No production, model-training, revenue, or readiness claim exceeds its evidence.

## 2. Non-negotiable engineering rules

- `main` is the integration source of truth. Pin every audit cycle to an exact default-branch SHA and every branch comparison to exact branch-head SHA.
- Do not merge, rebase, force-push, delete, deploy, spend, send external communications, modify secrets, or mutate customer data without the specific approval required for that action.
- A user-approved merge is still conditional on exact-head checks, required approvals, resolved blocking threads, and passing required CI.
- Do not infer readiness from a file name, a plan, a config, a successful lint job, a green unrelated workflow, or a partial/paginated inventory.
- Do not hide or rewrite historical failures. Link recurring failures to a common root-cause family and preserve original run IDs and SHAs.
- Never weaken tests, quality thresholds, security checks, branch protections, or certification gates to make a build green.
- Keep changes small enough to review and revert. Use isolated repair branches and dependency-ordered PRs, not a single giant integration commit.
- Prefer deterministic local/offline operation; cloud services are optional enhancements unless a feature inherently requires them. Clearly label local, LAN, and cloud-only behavior.
- Every privileged or externally visible action requires explicit scopes, consent, audit records, and a safe failure mode.

## 3. Program workstreams and deliverables

| ID | Workstream | Required implementation / evidence | Exit gate |
|---|---|---|---|
| WS-00 | Program control plane | Canonical registry, machine-readable schema, owner map, dependencies, status transitions, evidence links, change invalidation | Registry validates; no duplicate source of truth |
| WS-01 | Repository inventory | Complete tracked-file and generated-artifact inventory, path ownership, language/runtime map, secret and license scan | Inventory complete at exact SHA |
| WS-02 | Branch recovery | Complete remote branch inventory; pinned base/head SHAs; ahead/behind and merge-base; unique-commit manifests; PR/protection/reference checks; archive and recovery ledger | Every branch has a reviewed disposition; no unique work lost |
| WS-03 | PR and issue reconciliation | Paginated open/closed PR and issue inventory, reviews, threads, checks, dependencies, stale status, duplicate/root-cause links | All in-scope records classified; no partial search treated as complete |
| WS-04 | CI and test reliability | Workflow/job inventory; reproducible root causes; unit, integration, contract, security, build, packaging, certification suites; flaky-test quarantine with owner and expiry | Required workflows pass on exact candidate SHA |
| WS-05 | Daily scan and regression system | Scan catalog, source register, history, coverage matrix, false-readiness audit, regression tracker, run-all orchestration, durable machine-readable artifacts | Scheduled run completes, retries safely, and preserves history |
| WS-06 | Security and privacy | Secret detection, dependency/SBOM/license checks, authn/authz, consent, data minimization, tenant isolation, threat model, incident/audit logs | No unresolved critical/high findings; documented exceptions approved |
| WS-07 | API and service reliability | API inventory/contracts, schemas, input validation, auth scopes, timeouts/retries, rate limits, idempotency, health/readiness, migrations | Contract and failure-mode tests pass; live probes verified |
| WS-08 | Runtime and deployment | Reproducible builds, environments, configuration validation, deployment gates, health checks, rollback, backups, disaster recovery, SLO/alerts | Sandbox then integration then live verification; rollback demonstrated |
| WS-09 | Buddy core and reasoning | Canonical runtime, policy gates, tool routing, strategy registry, deterministic fallbacks, eval harness, provenance and audit | Capability-by-capability tests and adversarial evals pass |
| WS-10 | Buddy local-first / cross-device | Local runtime and model routing, offline mode, LAN discovery, device pairing, camera/media permissions, TV/electronics control, sync and conflict handling | Device permission tests, offline tests, pairing/security tests, supported-device matrix |
| WS-11 | Buddy Google/Gmail and connectors | Read-only failure intake by default, source provenance, dedupe, approval queue, connector scopes, reconnect/error handling | No unapproved sends/deletes; connector operations audited |
| WS-12 | Buddy revenue, commerce, and SMB | Shopify/site builder, customer workflow, payments, subscriptions, bookkeeping hooks, zero-budget paths, funding resources, business division | Sandbox payment tests, refund/webhook/idempotency tests, legal disclosures, owner approval |
| WS-13 | Events and opportunities | Event creation/discovery/RSVP, organizer tools, calendar integration, safety/moderation, grants/funding/opportunity discovery | End-to-end organizer and attendee tests; privacy and abuse controls |
| WS-14 | Knowledge and documentation | Markdown catalog, provenance, category/tag rules, duplicate detection, generated index, docs validation, new-document regression tests | New and updated docs build reproducibly; evidence defaults fail closed |
| WS-15 | Specialist bots and portals | Inventory of specialist repositories/services, API contracts, version compatibility, ownership, deployment and integration map | Every specialist has an explicit supported/unsupported status and integration proof |
| WS-16 | Model Foundry / 120-target fleet | Preserve 65 MasterBots + 55 Domain Models; architecture/config identity; compute authorization; tokenizer, training, eval and signed receipts | Each target independently proves training and evaluation; no plan-only claims |
| WS-17 | Legal, consent, and licensing | Consent vault/ledger, rights/likeness flags, commercial licensing, retention/deletion, terms and user disclosures | Consent and rights enforcement tests; legal owner sign-off |
| WS-18 | Operations and support | On-call/ownership, runbooks, alert routing, incident response, backup restore, support escalation, cost controls | Operational drills and documented service objectives pass |
| WS-19 | Cross-repository dependencies | Verify named repos and integrations, repository ownership, shared package versions, API compatibility, external blockers | Every dependency is confirmed or labeled unverified/external |

### Additional historical request threads recovered from prior conversations

The following are individually identified conversation threads from retrieved prior context. They are not a substitute for the complete last-30 transcript map; they preserve specific requirements that must not be lost in the consolidated workstreams.

| Conversation date | Requested work | Evidence-backed status from retrieved context | Required scan / exit evidence |
|---|---|---|---|
| 2026-12-04 | Build a reliable repo-wide coding agent that inventories, inspects, edits, tests, repairs and prepares evidence-backed PRs | Requested; the staged workflow was proposed, but full autonomous end-to-end completion is not verified. | Full repository, dependency/import, workflow, API, frontend, database, model/tool, security, integration and production verification scans; exact-SHA repair receipts and human approval boundaries. |
| 2026-11-26 | Prepare all PRs for merge/testing and complete the Bootcamp stages: rights/inventory, ingestion, summaries, original curriculum, sandboxes, grading, training, builder, accounts/certifications and launch | The retrieved conversation explicitly said these stages were not completed or verified. | Course/content inventory, rights/licensing, curriculum coverage, sandbox execution, grading integrity, learner/account isolation, payment/refund, accessibility and end-to-end launch scans. |
| 2026-11-09 | Build 50 coding styles, 60 generator types, a shared versioned resource library, Bootcamp/model/training/simulation tools and real GitHub Pages capability controls | Scope was proposed and approved for PR planning; retrieved evidence does not establish the 50/60 libraries or all functional controls as implemented. | Catalog-to-implementation scan for all style and generator IDs, generated-output tests, shared-resource version/provenance checks, functional UI control tests, sandbox and security receipts. |
| 2026-10-09 | Complete repository-wide dependency/import/workflow/API/frontend/database/model/tool audits with registry, generator, tests, CI and deployment evidence | Required scope was defined; the 2,200-system inventory was still specification/planning rather than verified implementation in the retrieved context. | Complete system/division identity inventory, import/dependency graph, workflow and API route inventory, frontend/database/model/tool coverage, generated registry parity, tests and deployment/rollback evidence. |
| 2026-10-08 | Maintain a master registry for 2,200 proposed systems across 220 divisions, with evidence, simulation, validation, reproducibility, benchmarks and safety review | 2,200 systems / 220 divisions were proposed specifications, not verified executable or production-ready systems. | Stable unique IDs and ownership, duplicate/missing identity scan, implementation/test/integration evidence per system, simulation/benchmark and safety receipts; preserve PROPOSED versus IMPLEMENTED/TESTED/VERIFIED states. |
| 2026-11-06 to 2026-11-07 | Resolve dependency vulnerabilities, runtime regressions and the 500-model / 7,500-combination benchmark failures | Historical evidence recorded 7 dependency vulnerabilities (3 high, 4 moderate), 195 runtime passes / 3 failures, and a benchmark run with zero verified passes; these are historical findings, not current counts. | Refresh dependency/SBOM advisories, reproduce runtime failures, execute all benchmark lanes and task combinations, retain raw results, and report exact current totals with no stale-count reuse. |

### Last-30-chat completion reconciliation

The recent conversation backlog is grouped by durable deliverable below. This is a completion register, not a claim that every conversation request has already been implemented. Each item must be tied to a repository path, PR, exact head SHA, tests, and final disposition before it can be marked complete. The older checklist draft in PR #17173 contains CHAT 01–15 only; it is not evidence that the newer last-30-chat backlog has been reconciled individually.

| Workstream | Consolidated requests from recent conversations | Current evidence / truthful status | Completion requirement |
|---|---|---|---|
| PR recovery and safe merge | Repair all open PRs in batches of 10; repair shared causes first; prepare safe merges; preserve useful historical work | Current open-PR search: 89 results on 2026-12-22. Several older PRs are 4,909 commits behind main; current-main baseline is 2e9af65074a015dcd3c126606437e98aff269dd1. No blanket merge is safe. | Complete paginated inventory; exact-head checks/reviews/conflicts; recover unique commits; merge only individually approved candidates with passing required checks. |
| 3,000-branch recovery | Inventory thousands of stale branches, calculate ahead/behind, classify unique work, catch up or retire safely | PR #20126 contains the recovery inventory/executor/ledger implementation; full pagination and exact-head execution remain unverified. | Complete branch graph, merge-base and unique-commit evidence; dry-run dispositions; human review before destructive actions. |
| Ten shared root causes | Cluster failures by sanitized signature, prioritize failures affecting the most PRs, teach Buddy only verified lessons | PR #20116 now has formatter-classification and bounded scheduled failure-intake repairs; exact-head verification is pending. | Reproduce each cluster; map impacted PRs; repair once centrally; rerun affected workflows; human-review lessons before training. |
| Daily scan and evidence registry | Central scan catalog/history/source register/coverage matrix/regression tracker/false-readiness audit; run-all control | PR #20127 adds the registry and requested scan documents; generated completeness flags remain false until full inventory artifacts are verified. | Pagination-complete scan execution, immutable evidence, regression comparison, scheduled run and recovery tests. |
| One-Shot mission execution | Buddy should decompose a large request, plan dependencies, execute, checkpoint, verify, recover, retest and report | Mission-engine design was specified; end-to-end live execution and promotion evidence are not established. | Implement resumable/idempotent mission runtime, approval gates, holdout tests, and the 92/100 quality threshold without security/approval violations. |
| Local-first cross-device Buddy | Offline/local runtime, phone/tablet/computer continuity, camera/media permissions, TV/electronics control and sync | Cross-device gates are documented in PR #20115; production device matrix and live integration are unverified. | Implement supported device adapters; prove offline, LAN, pairing, permission, sync-conflict and recovery behavior. |
| Gmail and Google failure intake | Gmail as read-only failure intake, owner-bound OAuth, deduplication, approval queue and Pub/Sub sync | PR #19692 contains an OAuth/Pub/Sub foundation but is based on a stale mainline and is not live-verified. | Rebase/reconstruct unique work; verify OAuth scopes, webhook signatures, replay protection, owner isolation and approval-only outbound actions. |
| Model Foundry: 120 targets | Preserve 65 MasterBots and 55 Domain Models as 120 independent targets; full-weight training and receipts | PRs #19437 and #19518 contain registry/trainer work; statuses remain SPECIFIED_NOT_TRAINED / PLANNED_PATHS_NOT_CREATED unless actual receipts prove otherwise. | Independent target paths, private holdouts, authorized compute, tokenizer, optimizer steps, nonzero gradients/loss, pre/post weight SHA, checkpoint and eval receipts. |
| Approved MasterBot architecture | Use the approved 54,342,144-parameter topology, not the superseded 45,038,208 value | PR #20057 records the 54,342,144 specification; a config/specification is not a trained model. | Reconcile every registry, recipe, test and report; derive parameter count; verify actual model construction and training independently. |
| 500-model benchmark system | Evaluate model choices across task suites and routing scenarios; reduce cost without inventing capability | The 500-model / 7,500-combination catalog has no verified live benchmark passes in the prior audit evidence. | Execute reproducible benchmark jobs, private holdouts, quality/cost/latency scoring and routing regressions; report unavailable models honestly. |
| Competitive parity and differentiation | Make Buddy competitive across assistant, agent, local-first, automation, creator and SMB workflows | A competitive capability matrix and repeatable head-to-head evaluation are not yet evidenced. | Maintain a sourced competitor capability matrix; compare task success, reliability, latency, cost, privacy, offline support and user control; prioritize measurable gaps without copying proprietary IP or making unsupported superiority claims. |
| 200-skill learning corpus | Build Buddy's real skills corpus and learning/evaluation path | Prior audit found only 3 implemented skills against the 200-skill target. | Implement and test the remaining skills as real executable capabilities with permissions, evidence, docs and regression coverage. |
| Command Center and Run All | Make Dashboard, Buddy, Bots, Deals, Capabilities, Memory, Schedule, Vibe and Legal work together; Run All should trigger scans, tests and failure tracking | PR #19575 and #19519 contain portions of the control plane but are stale/non-mergeable or have failed checks. | Reconcile to current main; verify every page, API, generated dataset, action and failure state; preserve honest blocked/empty states. |
| Money OS, SMB and opportunity engines | Revenue/business division, funding, government resources, commerce/Shopify and approval-controlled workflows | PRs #19682, #20006, #19282 and #20114 contain related work; no complete live business/payment workflow is established. | Verify business logic, ownership, billing, consent, sandbox payments, idempotency, audit and explicit owner approvals. |
| Media and creator tools | Local media creation, voice/avatar features, consent vault, licensing and provenance | PRs #18975 and #18978 contain Voice Studio/consent work; some checks are action-required or failing. | Prove local execution, explicit likeness/voice consent, revocation, provenance, licensing and secure media storage. |
| Specialist repository architecture | Fourteen proposed specialist repositories with shared contracts; Python remains canonical, Swift supporting | Prior inventory found 14 proposed repositories at initial-commit state, with no verified implementation/test suites. | Keep Python canonical; do not let C/Swift compete before the 65-division Python gates; implement and test each repository's build, security, contracts and integration. |
| Durable training storage | Recoverable checkpoints/datasets across local Apple hardware, approved cloud storage, iCloud sync and external SSD | Storage topology is a requested design; no verified end-to-end backup/restore or training execution is established. | Implement encrypted ownership-scoped storage, destination/permission checks, integrity hashes, resumable checkpoints and restore drills. |
| Security, trust and production closure | RLS, owner authorization, secrets, supply chain, Stripe readiness, consent and fail-closed production certification | Multiple security/Stripe PRs remain draft, stale, failing or pending; production certification is not established. | Fix the shared causes without weakening gates; verify exact-SHA security, integration, rollback and live readiness evidence. |

**Reconciliation rule:** a request is complete only when its implementation is merged, exact-main tests pass, required integration/live evidence exists where applicable, and the registry links that evidence. A design document, PR, generated catalog, successful lint run, or pending workflow does not count as completion.

### Model fleet invariants

- Exactly 120 independent targets: 65 MasterBots and 55 Domain Models.
- Approved MasterBot topology: vocabulary 32,000; hidden size 512; 12 layers; 8 attention heads; FFN 1,376; formula-derived parameter count 54,342,144.
- The parameter formula is a specification, not evidence that a runtime model was built or trained.
- A training receipt must bind tokenizer identity, dataset/split identity, optimizer steps, nonzero loss and gradients, pre/post weight SHA delta, checkpoint SHA, evaluation results, and signed provenance.
- Compute allocation, private holdout, approval tickets, and model readiness are separate gates.

## 4. Dependency-ordered execution waves

### Wave A — Establish complete evidence and protect work
- Validate the registry schema and all current PR branches.
- Finish full branch, PR, issue, workflow, and tracked-file inventories with pagination completeness markers.
- Repair branch-audit pinning and retry semantics; prove that incomplete or changed snapshots cannot be marked complete.
- Produce unique-commit manifests and branch disposition recommendations.
- Do not delete or rewrite any branch in this wave.

**Exit:** complete inventories at pinned SHAs; every branch and PR classified; no unknown data silently dropped.

### Wave B — Restore a trustworthy mainline
- Group failures by root cause, not by notification count.
- Repair syntax/import/formatting, contract regressions, policy/config errors, test harness defects, and broken workflow dependencies.
- Add regression tests before or with each repair.
- Run focused tests, then full required CI, then downstream dependent workflows.
- Rebase only isolated recovery branches after their unique commits are preserved and a human approves the operation.

**Exit:** mainline required CI passes; failure recurrence is covered by tests; no gate is weakened.

### Wave C — Complete platform and product implementation
- Audit each product/service workstream against actual source and executable behavior.
- Implement missing paths, API contracts, permissions, state transitions, observability, and failure handling.
- Integrate specialist components only through tested contracts.
- Keep local/offline functionality usable without cloud credentials when technically feasible.
- Add sandbox integration tests for external services.

**Exit:** feature behavior is demonstrated end-to-end in a controlled environment; all external dependencies are declared.

### Wave D — Security, operations, and live verification
- Complete threat modeling, secret/dependency/license scans, access review, consent checks, backup/restore and rollback drills.
- Verify health/readiness and critical user journeys in sandbox and integration environments.
- Perform live probes only with explicit deployment authorization.
- Record actual environment, timestamp, exact SHA, test output, operator, and rollback evidence.

**Exit:** security and operational gates pass; live evidence is current and bound to the deployed SHA.

### Wave E — Safe merge and branch disposition
- Merge dependency foundations before dependent product PRs.
- Recheck the exact head SHA immediately before every merge.
- Merge only eligible PRs using the required repository method.
- Retain archived refs for any branch that is approved for retirement.
- Close or supersede redundant branches/PRs only with traceable links to preserved work.

**Exit:** all approved changes integrated; no unreviewed unique work discarded; branch ledger reconciles with GitHub.

### Wave F — Buddy learns and operates the recovery process
- Turn scan and repair workflows into a policy-governed Buddy capability.
- Buddy can detect, classify, diagnose, propose isolated patches, run tests, collect receipts, and prepare PRs.
- Buddy cannot autonomously merge, delete, force-push, deploy, spend, or send messages.
- Add dry-run mode, bounded batches, checkpoints, idempotency keys, cancellation, rate-limit handling, audit logs, and human approval queue.
- Use historical failure labels as training/evaluation examples only after deduplication, provenance, privacy review, and holdout separation.

**Exit:** repeatable scheduled operation and a supervised recovery drill pass without bypassing approval gates.

## 5. Root-cause repair lifecycle

For each failure:
1. Capture repository, workflow, run ID, job ID, event, branch, exact head SHA, base SHA, timestamp, failing step, and log excerpt.
2. Normalize to a stable failure signature; link duplicates without deleting original occurrences.
3. Identify the earliest causal failure; distinguish primary failures from downstream skipped/blocked jobs.
4. Reproduce with the same command, dependency lock, runtime, and relevant environment.
5. Add a regression test or explain why a non-testable operational control is used.
6. Implement the smallest safe fix in an isolated branch.
7. Run focused test, affected suite, full required CI, and relevant integration checks.
8. Recheck security, changed-file scope, review comments, and exact SHA.
9. Merge only under section 7; then observe mainline and dependent workflows.
10. Mark fixed only after the post-merge regression check passes; otherwise mark recurring or regressed.

## 6. Evidence record required for every readiness claim

Every evidence object records:
- stable finding/workstream ID and evidence ID;
- repository and exact commit SHA;
- source branch, base SHA, and merge base where applicable;
- command/workflow/run/job/test name;
- start/end timestamps and environment/runtime/dependency identity;
- pass/fail/blocked result and exit code;
- artifact/log/report reference and content hash;
- scope, exclusions, and completeness limitations;
- reviewer/approver and approval timestamp where required;
- invalidation reason if any source file, policy, environment, or dependency changes.

A changed commit invalidates tests and readiness evidence unless a documented impact analysis proves the evidence remains applicable. Evidence never silently carries forward.

## 7. Safe-merge contract

A PR may be merged only when all applicable conditions are true:
- It is open and not a draft.
- The current PR head SHA equals the SHA reviewed and tested.
- Base branch and merge base are known; no unreviewed base drift exists.
- GitHub reports mergeability true and no conflict.
- Required CI checks are present and successful on that exact head SHA.
- Required human approvals are present and no blocking change request remains.
- All blocking review threads are resolved.
- Security, license, generated-file, migration, and scope checks pass.
- Dependent PR ordering is satisfied.
- The merge is explicitly authorized by the repository owner for the specific PR.
- The merge call supplies the exact `expected_head_sha`; a changed head aborts the operation.
- Post-merge CI and mainline health are checked before dependent merges proceed.

If any condition is unknown, stale, missing, or failed, leave the PR open and report the blocker. A general request to make the repository production-ready is not blanket authorization for branch deletion, history rewriting, deployment, spending, or external communications.

## 8. Branch recovery and retirement policy

Classify each branch as one of:
- `CURRENT`: no commits behind and no unique commits;
- `BEHIND_ONLY_NO_UNIQUE_COMMITS`: candidate for fast-forward/recreation only after reference/protection checks;
- `UNIQUE_COMMITS_RECOVERY_REQUIRED`: preserve and port/review unique commits;
- `DIVERGED_REVIEW_REQUIRED`: preserve both sides and produce a conflict/recovery plan;
- `OPEN_PR_HEAD`: do not retire while an open PR references it;
- `PROTECTED_OR_RELEASE_REFERENCED`: preserve and require owner review;
- `AUDIT_RETRY_REQUIRED`: no disposition until exact comparison succeeds;
- `STALE_UNREFERENCED_REVIEW_REQUIRED`: candidate for archive and retirement only after owner approval.

Never infer safe deletion solely from behind count. Archive refs must be verified to point at the exact audited SHA. Re-fetch and re-compare immediately before any owner-approved deletion.

## 9. PR batching strategy

Create PRs in dependency order and keep each PR independently reviewable:
1. Registry, inventory, branch/PR/issue collectors, schemas, and policy docs.
2. Shared CI/test harness fixes and regression tests.
3. Branch recovery tools and isolated recovery PRs.
4. Security, identity, permissions, and privacy foundations.
5. Runtime/API reliability and observability.
6. Buddy core/reasoning/tool routing.
7. Local-first device and cross-device integrations.
8. Google/Gmail/connectors and approval queue.
9. Knowledge/docs and specialist bot contracts.
10. Revenue, commerce, payments, events, and opportunity workflows.
11. Model Foundry and the 120-target training/evaluation pipeline.
12. Deployment, rollback, operations, and live certification.

A PR may be split further when the diff crosses subsystem boundaries, contains unrelated root causes, or cannot be verified independently.

## 10. Current known state and immediate next actions

Known in-progress recovery PRs:
- PR #20126: branch recovery inventory. Full inventory and all exact-SHA classifications remain unverified.
- PR #20118: shared CI/contract repairs. Some focused tests have passed in earlier runs, but formatting, code-trust, certification, and subsequent-head checks require fresh verification.
- PR #20127: readiness registry and recovery control plane. New branch audit and knowledge-catalog fixes are being added; the latest changes require fresh workflow execution and test evidence.

Immediate actions:
1. Fetch the current head SHA and diff for all three PRs.
2. Run or inspect required workflows on those exact SHAs; retrieve failed job logs and artifacts.
3. Validate the new branch-audit code and tests, especially pinned base/head compare semantics, retry cursor handling, and snapshot drift.
4. Validate the knowledge-base generator fix and its new-document metadata test.
5. Complete paginated branch/PR/issue/workflow inventory; keep completeness false until every page and batch is accounted for.
6. Reconcile the failure register against workflow runs and exact SHAs.
7. Publish the prioritized PR dependency graph and merge queue.
8. Begin the next implementation batch only after its prerequisites and acceptance tests are explicit.



### Initial CI incident cohort to reconcile first

The current open-issue sample contains repeated failures on the same mainline revisions. These are triage inputs, not proof that each title is a separate root cause.

| Priority | Issue(s) | Reported failure family | Required investigation |
|---|---|---|---|
| P0 | #20052, #20053, #20051 | Mainline / Fleet runtime truth | Inspect first failing job and annotations; reconcile internal Pages-link regression with folder audit and exact source SHA |
| P0 | #20106, #19598, #19710 | Core Health / governed regression tests / typecheck | Group by failing command and changed path; run focused tests before full core suite |
| P0 | #19537, #19712, #20103 | Code Trust / secret-like strings | Separate true secret exposure from fixture/test false positives; keep scanner strict and redact evidence |
| P0 | #20112, #20095, #20069 | Five-Minute Repository Health Audit / repository test matrix | Repair collector completeness and inventory/test contracts; never mark truncated scans complete |
| P1 | #20111 | Division Mastery resource readiness | Verify generated resource and owner-review manifests against source registry |
| P1 | #20109 | Trusted Daily Distillation Rollup | Identify which daily stage is incomplete; preserve fail-closed behavior and source provenance |
| P1 | #20110, #20107, #20092, #20067 | Buddy Continuous Repair / autonomous PR healer | Verify Actions-page access, dedicated repair-token configuration, and least-privilege permissions; no token bypass |
| P1 | #20108, #20049 | Repository System Watch / repo and Pages contracts | Reconcile required files, generated evidence, and Pages routing/links |
| P1 | #20105, #20091 | Deploy Buddy Website | Diagnose deployment preflight; do not deploy as a workaround |
| P1 | #20104 | Production Readiness Evidence | Diagnose static-site preflight and source evidence; keep production status blocked |
| P1 | #20102 | Daily Research and Benchmark Control | Verify dependency lock, availability, and reproducible research inputs |
| P1 | #20101, #20100, #20099, #20098, #20097, #20093, #20078–#20072 | Buddy Complaint Intake and Triage | Deduplicate by failure fingerprint; validate complaint registry and focused tests; keep private payloads out of public issues |
| P1 | #20090, #20089, #20088, #20087, #20086, #20085, #20084, #20083, #20082, #20081, #20080, #20079 | Release evidence, certification, Core Health, reverse-engineering, trust, Actions, and fleet checks | Retrieve original run/job logs; identify shared primary cause versus downstream blocked jobs; verify exact head after repair |

**Triage rule:** first failure per workflow/run is the primary candidate; downstream skips are dependent symptoms until logs prove otherwise. Multiple issue records that share a stable fingerprint should be linked to one root-cause family while preserving each run occurrence.

### Inventory observations from the latest linked GitHub connector pass

- Open PR search returned **89** open PRs on 2026-12-22 for the current query; this is a fresh snapshot and must be rechecked before the merge queue is finalized. This is a complete search result for the current query, but each PR still needs exact-head checks, review-thread inspection, changed-file classification, dependency mapping, and workflow evidence before it can enter the merge queue.
- Branch search returned **1,284 distinct branch names across 14 cursor pages**. This is a useful current count, not yet the authoritative branch audit: exact branch head SHAs, protected status, open-PR references, default-branch comparison, unique commits, and API pagination must still be verified by the recovery collector. This differs from the earlier rough estimate of approximately 3,000 branches; do not assume either count without the pinned collector artifact.
- Open-issue search returned **100 records in the broad query limit**. Date-partitioned queries returned 57 records for 2026-12-21 through 2026-12-22, while two wider historical partitions each reached the 100-result cap. Therefore the open-issue inventory is explicitly **incomplete** until narrower partitions or a pagination-capable collector reconcile all results.
- The newest incident records repeatedly identify shared workflow failure families (Core Health, Fleet runtime truth, Code Trust, Repository Test Matrix, documentation catalog, branch audit, deployment preflight, and Buddy repair/triage). Treat repeated workflow issues as occurrences linked to stable root-cause fingerprints, not as independent fixes by default.
- PR #20118 currently has a new CI attempt queued/pending on head `453d04c546bfc2b648dd282617c7c628697132f9`; a cancelled daily capability job is not a pass. PR #20126 currently has no workflow run returned for its latest head. PR #20127 remains mergeability-false and has no workflow run returned for its latest head. All three remain drafts.

## 11. Explicit non-goals without separate approval

- No blanket branch deletion or mass rebasing.
- No automatic merge queue bypass or branch-protection changes.
- No production deploy, live data migration, payment capture, spending, external email/message, or customer data mutation.
- No secret creation, disclosure, or rotation without the specific approved workflow.
- No claim that models are trained, continuously learning, or production-serving without the required runtime and training receipts.
- No claim that an external repository, provider, device, or integration is connected until verified.

## 12. Definition of done

The program is done when every workstream is either:
- `PRODUCTION_READY` with current, exact-SHA, reviewed evidence and operational ownership; or
- explicitly `BLOCKED_EXTERNAL` / `BLOCKED_OWNER_DECISION` with a named dependency, reason, safe fallback, and next action.

There must be no unclassified tracked files, branches, open PRs, open issues, active workflows, critical failure signatures, or production dependencies hidden behind a summary status. The final report must list verified complete, incomplete, blocked, and not-in-scope items separately.
