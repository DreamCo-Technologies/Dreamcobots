# DreamCo: Last Ten Chats — Production Closure Plan

**Date:** 2026-12-05  
**Repository:** `DreamCo-Technologies/Dreamcobots`  
**Baseline inspected:** `main` at `e3e09b21f1fc6655c3c7b412f562bf9c25379ed1`  
**Purpose:** One coordinated implementation and merge plan for the ten most recent DreamCo conversations. This document is an execution register, not a production certification.

## Operating rules

1. The user reviews and merges pull requests. Do not merge, deploy, dispatch production workflows, train models, publish datasets, or change production credentials as part of this plan.
2. Every capability moves through explicit states: `planned → implemented → repository-tested → sandbox-tested → integration-tested → live-verified → production-ready`. A skipped, missing, stale, or unrelated check is not a pass.
3. Never fabricate training, benchmark, dataset-rights, runtime, integration, or deployment evidence. Keep private holdouts isolated and fail closed when rights, owner authorization, approval, or compute budget are missing.
4. Keep the canonical registry at 65 MasterBot identities (45 domain divisions + 20 shared platform MasterBots). Treat the 55-domain crosswalk as a separate mapping layer; unresolved mappings remain `needs_review`.
5. **Superseded by owner approval APR-020 (2026-12-07):** the canonical target is 120 independent, fully trainable 45,038,208-parameter models: 65 MasterBots plus 55 domain-specialist models. The 55 domain profiles are separate model targets, not routing-only curriculum labels. A shared backbone plus adapters cannot count toward this fleet. This approval does not claim training has occurred.
6. GitHub Pages is not the priority deployment target. Static pages must remain read-only and must not imply that backend persistence, live integrations, or production operations exist when they do not.
7. Prefer consolidating overlapping branches and fixing the existing PR portfolio over opening duplicate PRs.

## Ten-chat scope and acceptance criteria

| Recent conversation | Required outcome | Acceptance evidence |
|---|---|---|
| 1. Finish last chats / production readiness | One sequenced, reviewable closure program across the ten conversations | This register plus linked implementation PRs, dependency order, owner approvals, and evidence index |
| 2. Check Buddy Learning — Workstream 6 capability library | SQLite-backed global capability catalog for languages, frameworks, packages, databases, and runtimes; 22-field profiles; truthful lifecycle | Schema/migration tests, deduplication and provenance tests, evidence-weighted selection tests, and no insert path that silently marks a profile verified |
| 3. Build Command Center | Unified Command Center for stored records, search, task plans, benchmark contracts, activity, registry and sync audit | Owner-isolation PostgreSQL integration tests, authenticated same-origin APIs, migrations, UI/API contract tests, backup/restore and retention evidence |
| 4. Media Studio / voice, image, rap-video and movie workflows | Consent-gated local media workflow for user-provided voice/image; explicit rights and consent for every source; staged generation adapters | Consent API tests, ownership/authorization tests, media provenance, revocation/deletion, safe local test fixtures, and no claim of completed video generation without a real end-to-end artifact |
| 5. Buddy Master Teacher Benchmarks / universal code intelligence | Catalog programming languages and tools by capabilities, project fit, constraints, build outputs, runtimes, licenses and verification tier | Coverage report with source provenance, reproducible capability tests, selection benchmarks and evidence-backed recommendations; unknowns remain unknown |
| 6. DreamCo implementation plan / Google architecture and model distillation bootcamp | Original clean-room DreamCo curriculum and model-foundry course, rights-aware references, staged architecture, reproducible labs | Curriculum manifest validation, source policy gate, synthetic/original lab fixtures, held-out evaluations, reproducibility metadata, and explicit compute authorization |
| 7. List divisions and purposes | All 65 mission contracts, one shared schema/validator, package structure, priority 15 first then remaining 50 | Exactly 65 unique IDs, contract/schema validation, no duplicate orchestrators, import/route tests, and per-division evidence |
| 8. Implementation plan corrections / Wave 2 | Divisions 16–30 and CommandCore 65-division router adapter integrated without duplicating Wave 1 | Wave-specific tests, stable routing contract, fallback/authorization tests, integration against canonical registry |
| 9. Continue DreamCo Work / CI/CD | Event-driven, fail-closed CI, PR Sentinel, controlled repair, dependency and issue triage, evidence artifacts | Workflow syntax and permission tests, fork/PR safety tests, exact-head checks, bounded retry/rollback, no automatic merge/deploy |
| 10. Production Readiness / Pages | Truthful product surfaces and operational status; Pages remains non-priority and read-only | Link/asset parity, status-source tests, no fake live badges, API/backend distinction, no Pages-only claim of production readiness |

## Current repository and PR inventory

The repository is public, uses `main` as its default branch, and the inspected main revision is `e3e09b21f1fc6655c3c7b412f562bf9c25379ed1`. The repository reports 603 open issues. That count is inventory context, not a quality metric. Several active implementation branches are materially stale relative to this baseline: inspected heads for #19100, #19102, #19098, #19099, #18997, #18996 and #18995 are 105 commits behind current main; #19097 is 121 commits behind. These branches have diverged, not merely fallen behind. Do not merge them as-is. Rebase or replay each intended change onto current main, resolve overlaps, and rerun exact-head checks.

### Already merged baseline

- **PR #19129 — Command Center persistence and universal search:** merged to main as `e3e09b21f1fc6655c3c7b412f562bf9c25379ed1`. Its scope includes PostgreSQL-backed owner-scoped records, authenticated write/search APIs, transactional artifact sync, sync audit, and Command Center persistence surfaces. Merge status does not establish that live OAuth, production PostgreSQL, backup/restore, load, or deployment verification has passed.

### Open implementation PRs to reconcile

| PR | Area | Required treatment |
|---|---|---|
| #19100 | Separate private holdout enforcement | Keep as a prerequisite to any training execution path; verify fail-closed behavior and independent holdout isolation |
| #19102 | Training planner import and readiness | Reconcile with #19100 because both touch training-job readiness; combine/rebase overlapping changes rather than merging conflicting copies |
| #19099 | Bootcamp 20 platform profiles and robotics gates | Review curriculum track schema and workflow changes; require curriculum and rights-policy tests |
| #19098 | PostgreSQL conversation row-level isolation | Security prerequisite for private multi-user conversation data; prove database-enforced isolation, not only application filters |
| #19097 | Durable idempotent conversation turns | Keep behind verified owner isolation; resolve its historical failing checks before release |
| #19096 | Redacted Gitleaks triage | Keep draft until CodeQL and full-folder audit failures are resolved; never expose raw secret values in artifacts |
| #19092 | Buddy chat runtime audit correction | Documentation-only correction; ensure claims match merged code and current main |
| #19005 | Full-weight 45M training for 65 divisions | Do not authorize broad training by default; reconcile with #19100/#19102 and require per-run rights, compute, holdout, budget, and owner approvals |
| #18997 | Isolated network-disabled capability executor | Candidate canonical executor; security-review sandbox boundaries and test network/process/filesystem isolation |
| #18996 | Repository implementation quality gate | Integrate only after confirming it measures real implementation evidence and cannot pass on placeholders |
| #18995 | 65-lane benchmark evidence | Tie benchmark results to exact model/data/code hashes and sealed holdouts |
| #18993 | Markdown capability compiler integration | Rebase onto current builder/compiler interfaces and prove generated output is deterministic and safe |
| #18992 | Second isolated capability executor | Likely overlaps #18997; compare diffs and consolidate into one maintained executor |
| #18981 | Buddy world knowledge, avatars and speech | Separate sourced knowledge from generated claims; require consent for identity/voice features |
| #18978 | Media Studio consent API and CAP-11 gate | Foundation for media workflows; verify consent lifecycle and access controls before enabling generation |
| #18975 | Local Voice Studio Phase 2 | Base currently targets a phase-one feature branch, not main; rebase only after phase-one dependency is identified and merged |
| #18951 | Shared division runtime and bootstrapper | Depends on stable 65-division contract; test idempotent, non-overwriting behavior |
| #18948 | Golden Division Blueprint audit gate | Foundation for mission-contract validation; align with the canonical 65-ID registry |
| #18943 | PR Sentinel and controlled branch healer | Ensure repairs are bounded, auditable, permission-minimal, and never auto-merge |
| #18938 | Universal model-family router | Enforce allowlists, policy checks, cost/compute limits and safe fallback |
| #18937 | Curriculum contracts and specialist registry | Align with the same canonical division and curriculum schemas |
| #18917 | Global programming-language bootcamp | Connect to the capability catalog and verify source provenance and testable project-fit claims |
| #18887 | GPU scheduling, QLoRA and distillation control plane | Scheduling/planning only until explicit compute authorization; distinguish LoRA/QLoRA from full-weight training |

Older open PRs remain in the repository. They must be classified as current, superseded, duplicate, stale, or unrelated before any merge recommendation. Do not merge old PRs merely because they are open.

## Dependency-aware merge sequence

### Gate 0 — Reconcile repository truth
- Refresh all PR bases against current `main`.
- Compare overlapping diffs and identify duplicate executors, duplicate division schemas, duplicate model routers, and competing training manifests.
- Preserve the merged Command Center persistence work in #19129 as the baseline.
- Record every PR's exact head SHA, base SHA, changed files, review state, check-run conclusions, and ahead/behind state.

### Gate 1 — Security and data integrity
1. Conversation PostgreSQL row-level isolation (#19098).
2. Durable turn idempotency (#19097), after owner isolation is verified.
3. Command Center authorization, migrations, sync integrity, retention and recovery tests.
4. Secret scanning and redacted triage (#19096) after its CodeQL/audit failures are fixed.
5. Media consent API and CAP-11 (#18978), before voice/image generation features.

### Gate 2 — Canonical capability and division foundations
1. Golden Division Blueprint (#18948).
2. Shared division runtime/bootstrap (#18951).
3. Curriculum contracts/specialist registry (#18937).
4. 65-division router (#18938).
5. Programming-language/capability catalog and bootcamp (#18917 plus Workstream 6 implementation).
6. CommandCore routing and Wave 2 (divisions 16–30), then remaining divisions.

### Gate 3 — Safe execution and quality controls
1. One canonical isolated capability executor (#18997 or consolidated successor to #18992).
2. Markdown capability compiler integration (#18993).
3. Repository implementation quality gate (#18996).
4. PR Sentinel/controlled healer (#18943).
5. Verify that workflow permissions, branch protections, retries, and rollback are least-privilege and non-destructive.

### Gate 4 — Training and benchmark pipeline
1. Separate holdout enforcement (#19100).
2. Training planner entry-point repair (#19102), consolidated with #19100 where overlapping.
3. Benchmark evidence contracts (#18995).
4. GPU scheduling/distillation controls (#18887).
5. Full-weight 45M experiment proposal (#19005) only after dataset rights, isolated holdout, signed evaluation approval, compute feasibility, and explicit per-run authorization are evidenced.
6. Run divisions in bounded waves; do not represent a planned matrix as completed training.

### Gate 5 — Product workflows and release
1. Media Studio consent foundation (#18978), then rebase Voice Studio Phase 2 (#18975) onto the merged foundation.
2. Buddy knowledge/speech/avatar capabilities (#18981) with consent and provenance.
3. Command Center user flows and persistent data recovery validation.
4. Product-facing status and docs; Pages remains read-only and secondary.
5. Release only after integration, security, operational, and rollback evidence is complete.

## Required production evidence per capability

Every shipped capability must provide:
- Stable capability/mission ID and versioned contract.
- Named owner and permission boundary.
- Source/data/model provenance, rights status, and immutable hashes.
- Unit, integration, security and negative-path tests.
- Exact workflow run and commit SHA for repository checks.
- Sandbox test evidence for executable code or external integrations.
- Runtime health and observability evidence for deployed services.
- Rollback, recovery, retention and deletion behavior where applicable.
- Human approval for sensitive data, spending, external side effects, model promotion, or production release.
- Explicit blockers and expiry/freshness for evidence.

## Release-blocking conditions

- Missing or shared private holdout; train/evaluation leakage.
- Unknown dataset/model license or missing provenance.
- Unapproved compute spend or unattended training.
- Missing database owner isolation or unsafe legacy records.
- Consent absent, revoked, or not scoped to the requested media operation.
- Untrusted generated code running with network, host, credential, or unrestricted filesystem access.
- A check passing on a different commit than the PR head.
- Placeholder data, mocked integrations, skipped tests, or stale reports presented as live verification.
- Automatic merge, production deployment, or destructive repair without explicit authorization.

## Initial failure observations (2026-12-05)

A limited exact-commit check-run inspection was performed after the PR inventory; this is not a complete repository-wide failure audit.

- Current main `e3e09b21f1fc6655c3c7b412f562bf9c25379ed1` has a failing scheduled **Buddy Preventive Engineering** run (#47566748753). The `preflight` job fails at `Detect accidental secret-like strings`; the `summary` job then fails at `Enforce preventive gate`. The precise flagged locations/value were not available from the exposed job summary, so treat this as an unresolved finding and inspect the run log before changing scanner rules. Do not print candidate secret values into comments or artifacts.
- Current main's **Buddy In-House Capability Certification** run (#47570763334) completed successfully. This is one workflow result, not certification of every capability or all 65 divisions.
- **Actions Failure Watch** run (#47570871947) was skipped, not passed.
- The new documentation PR's validation job completed successfully; its `index` and `train` jobs were skipped by path filters. This does not validate application code.
- PR #19097's inspected check run contains failures in folder audit, trusted-code, audit, Actions Page Contract Gate, typecheck/tests/build/fleet/security, governed local tests, isolated committed-tree typecheck, certification, and required tests. Its conversation owner-isolation job passed. These results are tied to the inspected PR head/check run and must be refreshed after branch changes.
- PR #19096's inspected check run has a CodeQL failure and a full-folder audit failure; its supply-chain job was cancelled. Keep it draft until these are understood and corrected.
- Exact-head comparisons against current main show #19100 and #19102 are diverged and 105 commits behind. #19098 and #19099 are also diverged and 105 commits behind; #19097 is 121 commits behind. #18997, #18996 and #18995 are each 105 commits behind. Rebase/replay and conflict resolution are mandatory before merge review.
- PRs #18997, #18996, and #18995 each have a full-folder audit failure in their inspected check runs. Their other successful checks do not erase that failure.

## Execution ledger

This plan does not mark any open PR production-ready. The next implementation work must be performed in focused, dependency-aware PRs against current main, with real code and tests. Existing branches should be repaired or consolidated before duplicate PRs are created.

| Workstream | Current state | Exit requirement |
|---|---|---|
| Command Center persistence | Merged baseline (#19129) | Production DB/OAuth/recovery and end-to-end verification |
| Conversation security | Open (#19098) | PostgreSQL RLS integration and negative isolation tests |
| Durable conversation turns | Draft (#19097) | Idempotency/retry/cancellation integration tests |
| Capability catalog | Present on main: `buddy/knowledge/capability_library.py` and `tests/test_capability_library.py` | Verify full suite on current main; confirm 22-field contract, receipt provenance, lifecycle monotonicity, stack matching and catalog coverage |
| 65 divisions | Existing foundation PRs | Exactly 65 unique contracts and validated routing |
| Bootcamp | Multiple open PRs | Rights-aware curriculum and verified labs |
| Model Foundry | Multiple open PRs | Holdout-safe, authorized, reproducible experiments |
| Media Studio | Consent foundation open | Consent, revocation, provenance and real output tests |
| CI/CD | Existing sentinel/quality PRs | Safe permissions, exact-head evidence and bounded recovery |
| Pages/product surfaces | Existing historical PRs | Truthful read-only status and asset parity |

**Final status:** Planning and repository inventory are recorded. Implementation, repository tests, sandbox tests, integration tests, live verification and production certification remain separate required stages.

## Complete open-PR register snapshot (refreshed 2026-12-06)

GitHub per-repository searches returned **58 open PRs** in the primary repository (including this audit PR) and **43 open PRs** across the 14 specialist repositories, for **101 open PRs across 15 repositories**. This is a point-in-time inventory, not a merge recommendation. Every PR requires exact-head checks, conflict review, dependency review, and evidence-backed scope validation.

### Primary repository: Dreamcobots

| Repository | PR | Title | State |
|---|---:|---|---|
| `Dreamcobots` | [#19102](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19102) | fix(foundry): repair training planner import on GitHub Actions | Draft |
| `Dreamcobots` | [#19098](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19098) | security(buddy): enforce PostgreSQL row-level isolation for conversations | Open |
| `Dreamcobots` | [#19100](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19100) | fix(training): block jobs without a separate holdout | Open |
| `Dreamcobots` | [#19097](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19097) | Buddy: add durable idempotent conversation turns | Draft |
| `Dreamcobots` | [#19099](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19099) | feat(bootcamp): add 20 platform profiles and robotics curriculum gates | Open |
| `Dreamcobots` | [#18997](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18997) | Add isolated network-disabled capability execution on current main | Open |
| `Dreamcobots` | [#18995](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18995) | Connect 65-lane benchmark readiness to mastery orchestrator on current main | Open |
| `Dreamcobots` | [#19096](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19096) | security: add redacted fingerprinted Gitleaks triage | Draft |
| `Dreamcobots` | [#18996](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18996) | Add repository-wide implementation quality gate on current main | Open |
| `Dreamcobots` | [#19092](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19092) | docs: correct Buddy chat runtime audit after security merge | Draft |
| `Dreamcobots` | [#19005](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19005) | Enforce full-weight 45M training jobs for all 65 divisions | Draft |
| `Dreamcobots` | [#18992](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18992) | Add hardened offline executor for generated capability candidates | Draft |
| `Dreamcobots` | [#18975](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18975) | feat(media): build consent-gated local Voice Studio Phase 2 | Draft |
| `Dreamcobots` | [#18951](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18951) | feat(divisions): add shared runtime and non-overwriting 65-division bootstrapper | Open |
| `Dreamcobots` | [#18981](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18981) | Expand Buddy world knowledge, permissioned research, named avatars & speech | Open |
| `Dreamcobots` | [#18978](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18978) | Secure Media Studio consent API, browser console and CAP-11 gate | Open |
| `Dreamcobots` | [#18887](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18887) | Add GPU scheduling, QLoRA and distillation control plane | Open |
| `Dreamcobots` | [#18993](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18993) | Integrate Markdown capability compiler with current builder and audit | Draft |
| `Dreamcobots` | [#18917](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18917) | Add Buddy global programming language and execution intelligence bootcamp | Open |
| `Dreamcobots` | [#18943](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18943) | feat(ci): add PR Sentinel and controlled branch healer | Open |
| `Dreamcobots` | [#18938](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18938) | Add fail-closed universal model family router | Open |
| `Dreamcobots` | [#18948](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18948) | feat(divisions): establish Golden Division Blueprint audit gate | Open |
| `Dreamcobots` | [#18937](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18937) | DreamCo Frontier v2: curriculum contracts and specialist registry | Open |
| `Dreamcobots` | [#18908](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18908) | Keep proposed curriculum files out of Buddy resource inventory | Open |
| `Dreamcobots` | [#18919](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18919) | deps: bump the npm-patch-minor group with 8 updates | Open |
| `Dreamcobots` | [#18920](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18920) | actions: bump github/codeql-action from 4.39.3 to 4.39.4 in the github-actions group | Open |
| `Dreamcobots` | [#18916](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18916) | Register the separate C competition repository | Open |
| `Dreamcobots` | [#18211](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18211) | docs(audit): record 2026-11-24 DreamCo reconciliation | Open |
| `Dreamcobots` | [#12082](https://github.com/DreamCo-Technologies/Dreamcobots/pull/12082) | Add personal Buddy setup and learning evidence; fix full-fleet certification | Open |
| `Dreamcobots` | [#13901](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13901) | Add human-reviewed capability evaluation and approval console | Draft |
| `Dreamcobots` | [#469](https://github.com/DreamCo-Technologies/Dreamcobots/pull/469) | Add DreamCo intelligence, continuous expansion, and 100-update research gate | Open |
| `Dreamcobots` | [#682](https://github.com/DreamCo-Technologies/Dreamcobots/pull/682) | Add evidence-based model benchmark scorecard | Open |
| `Dreamcobots` | [#830](https://github.com/DreamCo-Technologies/Dreamcobots/pull/830) | Buddy frontier growth + universal navigation platform | Open |
| `Dreamcobots` | [#1961](https://github.com/DreamCo-Technologies/Dreamcobots/pull/1961) | feat: standardize Buddy repository scan update reporting | Open |
| `Dreamcobots` | [#14397](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14397) | pages: link eight orphaned product pages in nav and sitemap | Open |
| `Dreamcobots` | [#476](https://github.com/DreamCo-Technologies/Dreamcobots/pull/476) | Publish every user-facing page on GitHub Pages and attach backend | Open |
| `Dreamcobots` | [#3684](https://github.com/DreamCo-Technologies/Dreamcobots/pull/3684) | feat: safely add 20 MasterBots to homepage architecture | Open |
| `Dreamcobots` | [#467](https://github.com/DreamCo-Technologies/Dreamcobots/pull/467) | Expand Buddy universal benchmarks, revenue, workforce, government and sandbox systems | Open |
| `Dreamcobots` | [#5123](https://github.com/DreamCo-Technologies/Dreamcobots/pull/5123) | feat: publish DreamCo AI research portal and control-plane updates | Open |
| `Dreamcobots` | [#8847](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8847) | Build the DreamCo inventions hub, specialist intakes and live Actions | Open |
| `Dreamcobots` | [#8702](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8702) | Build readiness + self-build/self-fix for every repository part | Open |
| `Dreamcobots` | [#8701](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8701) | Recovery systems: eight lanes, one incident bus | Open |
| `Dreamcobots` | [#474](https://github.com/DreamCo-Technologies/Dreamcobots/pull/474) | Repair Actions control center behavior and status truth | Draft |
| `Dreamcobots` | [#7973](https://github.com/DreamCo-Technologies/Dreamcobots/pull/7973) | feat: Grok twin router + Build Updates Now pipeline | Open |
| `Dreamcobots` | [#8925](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8925) | Pages mirrors: Goals, desks, sources, learn, devices, OS | Open |
| `Dreamcobots` | [#730](https://github.com/DreamCo-Technologies/Dreamcobots/pull/730) | DreamPayments + Buddy: merchant-first processing, O*NET bootcamp and evidence-driven agents | Draft |
| `Dreamcobots` | [#13176](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13176) | Gate model routes on caller identity; make Buddy model selection allowlist-only (plan-model-access Path D) | Draft |
| `Dreamcobots` | [#13195](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13195) | security(api): require auth on /api with small public allowlist (DRAFT for owner review) | Draft |
| `Dreamcobots` | [#14014](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14014) | Consolidate Buddy runtime, training workbench and fail-closed evidence controls | Draft |
| `Dreamcobots` | [#13889](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13889) | Connect existing bots to the proposal registry and add bounded fleet verification | Draft |
| `Dreamcobots` | [#17173](https://github.com/DreamCo-Technologies/Dreamcobots/pull/17173) | docs: add independent DreamCo conversation checklists and master registry | Draft |
| `Dreamcobots` | [#14668](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14668) | fix(ci): Evidence gate runs the existing Buddy OS unittest | Draft |
| `Dreamcobots` | [#14849](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14849) | fix(ci): regenerate pages feature audit for 223 pages (was 205) | Draft |
| `Dreamcobots` | [#16913](https://github.com/DreamCo-Technologies/Dreamcobots/pull/16913) | Add five-minute read-only repository health audit | Open |
| `Dreamcobots` | [#13278](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13278) | Bundle safe unmerged work: bot slugs, control plane, F0, deps | Open |
| `Dreamcobots` | [#14603](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14603) | evidence(hf): SST-2 Day-1 dual runs (acc 0.91055, claimable false) | Open |
| `Dreamcobots` | [#928](https://github.com/DreamCo-Technologies/Dreamcobots/pull/928) | feat: add DreamCo Money OS revenue integration | Open |
| `Dreamcobots` | [#19143](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19143) | docs: audit all DreamCo repositories and production PR portfolio | Draft |

### Specialist repositories

| Repository | PR | Title | State |
|---|---:|---|---|
| `dreamco-language-labs` | [#1](https://github.com/DreamCo-Technologies/dreamco-language-labs/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-language-labs` | [#4](https://github.com/DreamCo-Technologies/dreamco-language-labs/pull/4) | feat(languages): add evidence-aware language and toolchain router | Open |
| `dreamco-language-labs` | [#2](https://github.com/DreamCo-Technologies/dreamco-language-labs/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-industrial-automation` | [#1](https://github.com/DreamCo-Technologies/dreamco-industrial-automation/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-industrial-automation` | [#4](https://github.com/DreamCo-Technologies/dreamco-industrial-automation/pull/4) | feat(automation): add interlock-gated process sequence simulator | Open |
| `dreamco-industrial-automation` | [#2](https://github.com/DreamCo-Technologies/dreamco-industrial-automation/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-security-engineering` | [#1](https://github.com/DreamCo-Technologies/dreamco-security-engineering/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-security-engineering` | [#4](https://github.com/DreamCo-Technologies/dreamco-security-engineering/pull/4) | feat(security): add redacted secret scanning and source inventory | Open |
| `dreamco-security-engineering` | [#2](https://github.com/DreamCo-Technologies/dreamco-security-engineering/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-devops-infrastructure` | [#1](https://github.com/DreamCo-Technologies/dreamco-devops-infrastructure/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-devops-infrastructure` | [#4](https://github.com/DreamCo-Technologies/dreamco-devops-infrastructure/pull/4) | feat(devops): add fail-closed infrastructure manifest policy | Open |
| `dreamco-devops-infrastructure` | [#2](https://github.com/DreamCo-Technologies/dreamco-devops-infrastructure/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-gpu-compute` | [#1](https://github.com/DreamCo-Technologies/dreamco-gpu-compute/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-gpu-compute` | [#4](https://github.com/DreamCo-Technologies/dreamco-gpu-compute/pull/4) | feat(compute): add verified device preflight and safe backend planning | Open |
| `dreamco-gpu-compute` | [#2](https://github.com/DreamCo-Technologies/dreamco-gpu-compute/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-robotics` | [#1](https://github.com/DreamCo-Technologies/dreamco-robotics/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-robotics` | [#4](https://github.com/DreamCo-Technologies/dreamco-robotics/pull/4) | feat(robotics): add safe A* planning core and Buddy envelope | Open |
| `dreamco-robotics` | [#2](https://github.com/DreamCo-Technologies/dreamco-robotics/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-data-science` | [#1](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-data-science` | [#4](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/4) | feat(data): add deterministic dataset profiler and schema checks | Open |
| `dreamco-data-science` | [#2](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-go-cloud` | [#4](https://github.com/DreamCo-Technologies/dreamco-go-cloud/pull/4) | feat(go): add authenticated Buddy task intake gateway | Open |
| `dreamco-go-cloud` | [#1](https://github.com/DreamCo-Technologies/dreamco-go-cloud/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-go-cloud` | [#2](https://github.com/DreamCo-Technologies/dreamco-go-cloud/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-kotlin-android` | [#1](https://github.com/DreamCo-Technologies/dreamco-kotlin-android/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-kotlin-android` | [#4](https://github.com/DreamCo-Technologies/dreamco-kotlin-android/pull/4) | feat(android): add signed Buddy client and model preflight core | Open |
| `dreamco-kotlin-android` | [#2](https://github.com/DreamCo-Technologies/dreamco-kotlin-android/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-swift-platform` | [#1](https://github.com/DreamCo-Technologies/dreamco-swift-platform/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-swift-platform` | [#4](https://github.com/DreamCo-Technologies/dreamco-swift-platform/pull/4) | feat(swift): add Buddy envelope and local model preflight | Open |
| `dreamco-swift-platform` | [#2](https://github.com/DreamCo-Technologies/dreamco-swift-platform/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-c-embedded` | [#1](https://github.com/DreamCo-Technologies/dreamco-c-embedded/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-c-embedded` | [#4](https://github.com/DreamCo-Technologies/dreamco-c-embedded/pull/4) | feat(embedded): add interlock safety core and HMAC verification | Open |
| `dreamco-c-embedded` | [#2](https://github.com/DreamCo-Technologies/dreamco-c-embedded/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-cpp-inference` | [#1](https://github.com/DreamCo-Technologies/dreamco-cpp-inference/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-cpp-inference` | [#4](https://github.com/DreamCo-Technologies/dreamco-cpp-inference/pull/4) | feat(inference): add immutable model manifest and HMAC validation | Open |
| `dreamco-cpp-inference` | [#2](https://github.com/DreamCo-Technologies/dreamco-cpp-inference/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-rust-runtime` | [#4](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/pull/4) | feat(runtime): add lease-based job queue and Buddy envelope verification | Open |
| `dreamco-rust-runtime` | [#1](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-rust-runtime` | [#3](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/pull/3) | Connect Buddy mission intake and repository evidence workflow | Open |
| `dreamco-rust-runtime` | [#2](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/pull/2) | feat(federation): add Buddy capability manifest | Draft |
| `dreamco-game-simulation` | [#1](https://github.com/DreamCo-Technologies/dreamco-game-simulation/pull/1) | feat: establish operational foundation, domain core and CI | Open |
| `dreamco-game-simulation` | [#4](https://github.com/DreamCo-Technologies/dreamco-game-simulation/pull/4) | feat(game): add deterministic replayable simulation core | Open |
| `dreamco-game-simulation` | [#2](https://github.com/DreamCo-Technologies/dreamco-game-simulation/pull/2) | feat(federation): add Buddy capability manifest | Draft |

### Specialist CI and dependency observations

- The 14 specialist foundation PRs (#1) report successful test checks on their inspected heads.
- The 14 federation manifest PRs (#2) are drafts with no check runs in the inspected snapshot. All 14 `.dreamco/capability.json` files parse as valid JSON, match their repository identity, use the shared `dreamco.specialist_capability_manifest.v1` schema, and truthfully remain `catalogued` / `not_verified`; all have empty entrypoint/operation/test/benchmark lists, `contract_status=pending`, and external side effects/paid execution disabled. They are inventory metadata only, not executable integrations, and are not merge-ready until schema tests and contract/entrypoint evidence are added.
- The 14 domain implementation PRs (#4) initially included three CI issues: Go Cloud #4 had invalid escaped struct tags; Rust Runtime #4 failed `cargo fmt --check`; Swift Platform #4's test job was cancelled. The Go Cloud #4 exact head now passes its test check after correcting escaped struct tags. Rust Runtime #4 now passes its test check after applying rustfmt. Swift Platform #4 was cancelled twice before any test steps started; its API naming was clarified from `remoteDownloadApproved` to `remoteDownloadRequested`, and a new exact-head run is queued. Do not mark Swift ready until a real `swift test` result is available.
- Rust Runtime #3 has no check runs on its inspected head. It needs a workflow-backed validation path before merge.
- All 43 specialist PRs inspected reported a non-dirty GitHub mergeability state. A clean/unstable mergeability result does not replace tests, review, or production verification.

### Post-merge verification snapshot

Five primary-repository PRs have since merged: #19138 (closure register), #19139 (secret-scan test fixtures), #19140 (training planner import), #19141 (capability tool recommendations), and #19142 (training holdout readiness). The current main SHA at the last inspection is `31d1e3a40a2766c8e47080fe91456a6e9ba9be75`.

At that exact main SHA, the latest poll reported 3 successful checks, 13 skipped checks, 2 in progress, and 4 queued checks, with no completed failing checks in the returned check-run set. Skipped checks are not test passes, and queued/in-progress checks are not passes. Recheck main after they complete and run integration tests across the merged changes.

### Merge and release rules

- Never bulk-merge the remaining PR portfolio. The refreshed primary-repository audit found 49 of 58 open PRs marked `dirty` (conflicting), 1 `clean`, and 8 `unstable`; the 14 specialist repositories had no dirty PRs in their inspected snapshot.
- The primary repository's old PRs must be rebased or ported individually. Resolve duplicate migrations, overlapping training/holdout changes, and stacked media dependencies before merge.
- Keep federation PRs draft until their manifests, schemas, signature contracts, test suites, and downstream integration checks are present.
- A passing CI run is repository evidence only. Production readiness additionally requires live integration, authorization, persistence, observability, backup/restore, rollback, and owner sign-off.
- The user retains merge control. No production deployment, training execution, model promotion, paid compute, or external side effects are authorized by this plan.


### Duplicate specialist manifest PRs — merge blocker

A full path-and-content comparison across all 14 specialist repositories confirmed that PR #1 and PR #2 both add `.dreamco/capability.json` using the same schema and capability ID. In every repository, PR #1's manifest already records `status=implemented`, `implementation_status=implemented_unverified`, at least one implementation entrypoint, and test evidence. PR #2 replaces that with `status=catalogued`, `implementation_status=not_verified`, empty entrypoints/operations, and empty test evidence. Thus PR #2 is not a complementary integration; it is a duplicate that would overwrite the stronger, evidence-backed manifest from PR #1 and create a same-path conflict after #1 merges. A review comment was posted on all 14 PR #2s instructing maintainers to keep them draft and not merge them as-is. PR #1 is the canonical foundation; PR #2 should be closed as superseded or reduced to genuinely unique metadata after review.


### Specialist foundation/implementation overlap — merge-order blocker

A second path-overlap audit compared PR #1 and PR #4 in all 14 specialist repositories. Every pair overlaps on `media_studio/.github/workflows/ci.yml`; all pairs also overlap on the language build configuration (`pyproject.toml`, `go.mod`, `build.gradle.kts`/`settings.gradle.kts`, `Package.swift`, `CMakeLists.txt`, or `Cargo.toml`). Several also overlap on package initialization, tests, or Rust source. Both branches may appear clean against the old `main` independently, but merging #1 first would create conflicts or overwrite shared workflow/build configuration in #4. All 14 PR #4s have therefore been moved to draft and received repository-specific comments listing the overlapping paths. The safe sequence is to preserve PR #1 as the foundation, port only the unique PR #4 implementation and tests, merge the workflow/build changes into one canonical file, and run the complete test suite on the consolidated branch. Do not merge any PR #4 as-is after its PR #1 foundation.


## Command Center backup and recovery

### Scope

The authenticated Command Center provides owner-scoped JSON export and merge-only restore for records in `command_center_records`. It is a portability and recovery aid; it is not a replacement for managed PostgreSQL backups, point-in-time recovery, or infrastructure disaster recovery.

### Create a backup

1. Open the authenticated DreamCo application deployment that serves the Command Center API. GitHub Pages is read-only and cannot perform private database export.
2. Sign in with the account that owns the records.
3. Select **Export backup**.
4. Confirm the downloaded JSON uses schema `dreamco.command_center.backup.v1` and its `recordCount` matches the records array.
5. Store the file in an access-controlled location. The file contains private workspace data.

The endpoint refuses exports above 5,000 records or 25 MiB. Larger workspaces require a managed database backup rather than a partial JSON export.

### Restore a backup

1. Sign in as the intended destination owner in the authenticated application.
2. Select **Restore backup** and choose a previously exported JSON file.
3. The browser validates the envelope and sends bounded batches.
4. The server validates each record and writes all records in each batch in a database transaction.

Restore is deliberately **merge-only**. It never deletes records. Existing matching records are updated by the owner/type/key unique identity; new records are created. Imported owner IDs and database IDs are not trusted or applied. A failed multi-batch restore can be safely retried because each batch uses an idempotent upsert. If a batch fails, the UI reports that the restore is incomplete rather than claiming success.

### Limits and operational requirements

- Maximum export: 5,000 records and 25 MiB.
- Maximum restore batch: 20 records and 80 KiB server-side; the browser targets 64 KiB. Restore is rate-limited to 600 requests per 15 minutes so a maximum-size backup can be replayed in bounded batches.
- Each record payload remains subject to the existing 64 KiB limit.
- Authentication, same-origin checks, per-route rate limits, owner scoping, and strict schema validation apply.
- This feature does not configure automated backups, retention, encryption-at-rest, PITR, or restore drills. Those must be provided and verified by the PostgreSQL hosting environment before production certification.
- Test the export and restore endpoints against a disposable PostgreSQL database for two distinct owners before enabling production writes.


### Data source boundaries

- The 12 generated repository catalogs are read-only snapshots from the repository generator; they are not represented as live GitHub state.
- Owner-scoped PostgreSQL records are available through authenticated search and stable ID-cursor pagination, including all private records, MasterBot lanes, mission contracts, domain crosswalks, task plans, benchmark contracts, activity, and prior snapshots.
- Live GitHub status, pull-request, workflow/run, and latest dashboard-run endpoints are shown separately from generated catalogs. GitHub Actions endpoints may require a configured GitHub token; the public pull-request/status fallback is explicitly indicated by the endpoint response.
- Live Buddy model progress, model encyclopedia, model connections, and model benchmark audit endpoints are shown separately and remain subject to their existing model-route authorization gates.
- The **Save live snapshot** action stores a bounded owner-scoped snapshot. The existing 64 KiB per-record payload limit applies; oversized snapshots are shown but not persisted.
- Endpoint errors or missing credentials are shown as unavailable. They are never converted into fabricated healthy/connected statuses.

- The PostgreSQL integration test verifies owner isolation, merge-only upserts, preservation of unrelated records, and idempotent replay at the storage layer. It does not yet drive HTTP requests through Express; an authenticated deployment smoke test of export/restore, CSRF handling, request limits, and file transfer remains required before production certification.

### Dream Brain memory boundary

- Buddy memory is now stored as owner-scoped PostgreSQL `buddy_memory` records through authenticated, same-origin save/delete routes and authenticated read routes. The Command Center Data Explorer exposes only the signed-in owner's memory records.
- Legacy process-local memory is not migrated automatically because it has no reliable owner attribution. No owner is guessed for legacy entries; they must be reviewed and re-entered by the appropriate owner if they need to be retained.
