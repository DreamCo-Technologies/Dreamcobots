# Markdown-to-Code Traceability Inventory

**Status:** Initial cross-repository inventory and implementation map; not a completed semantic review or production certification.  
**Date:** 2026-12-06  
**Primary integration repository:** `DreamCo-Technologies/Dreamcobots`

## Operating rule

Every actionable Markdown requirement must resolve to a stable requirement ID, an approval-register decision, one canonical implementation owner, task/issue, tests, workflow, and evidence. A document or path reference is not proof that the code works. Preserve original Markdown and historical PR context; supersede decisions explicitly rather than deleting history.

## Inventory scope

The authenticated GitHub integration currently exposes these 19 repositories under `DreamCo-Technologies`. The first pass confirms repository accessibility and default branch, not a complete recursive file-tree/Markdown count for each repository.

| Repository | Default branch | Initial stewardship boundary | Markdown inventory status |
|---|---|---|---|
| `Dreamcobots` | main | Primary Buddy integration, shared contracts, registries, Command Center data contracts, Bootcamp, CI and release evidence | Existing 1,816-file manifest is dated 2026-11-28; refresh required |
| `Ai-bots` | main | Bot catalog/runtime ownership to be validated against manifests | Pending recursive enumeration |
| `Dreamco` | main | Legacy/umbrella product source; ownership to be validated | Pending recursive enumeration |
| `demo-repository` | main | Private demo/sandbox scope; do not treat demo behavior as production | Pending recursive enumeration |
| `DreamCo-Command-Center` | main | Command Center application ownership and UI/data contract review | Pending recursive enumeration |
| `dreamco-game-simulation` | main | Simulation/game workloads and evidence | Pending recursive enumeration |
| `dreamco-rust-runtime` | main | Rust runtime implementation candidate | Pending recursive enumeration |
| `dreamco-cpp-inference` | main | C++ inference implementation candidate | Pending recursive enumeration |
| `dreamco-c-embedded` | main | Embedded C implementation candidate | Pending recursive enumeration |
| `dreamco-swift-platform` | main | Swift/Apple platform implementation candidate | Pending recursive enumeration |
| `dreamco-kotlin-android` | main | Android/Kotlin client implementation candidate | Pending recursive enumeration |
| `dreamco-go-cloud` | main | Go service/cloud implementation candidate | Pending recursive enumeration |
| `dreamco-data-science` | main | Data science/analytics and evaluation candidate | Pending recursive enumeration |
| `dreamco-robotics` | main | Robotics and physical execution candidate | Pending recursive enumeration |
| `dreamco-gpu-compute` | main | GPU/compute scheduling and execution candidate | Pending recursive enumeration |
| `dreamco-devops-infrastructure` | main | CI/CD and infrastructure automation candidate | Pending recursive enumeration |
| `dreamco-security-engineering` | main | Security, identity, policy and assurance candidate | Pending recursive enumeration |
| `dreamco-industrial-automation` | main | Industrial/automation execution candidate | Pending recursive enumeration |
| `dreamco-language-labs` | main | Language, speech and localization candidate | Pending recursive enumeration |

Stewardship boundaries above are provisional routing hypotheses based on repository identity. Confirm each against its README, capability manifest, package/build configuration, tests, workflows and open PRs before assigning production responsibility. The goal is one implementation owner per capability, shared contracts across repositories, and a single Buddy orchestrator.

## Existing canonical Markdown audit systems

| Component | Current path | Role | Gap / action |
|---|---|---|---|
| Per-file checklist | `config/markdown-requirements-audit.json` | Existing per-Markdown eight-point review checklist | 1,816 entries, generated 2026-11-28 from source tree SHA `9ca81cfa196098388ccf68d258ba7c0afd09cf30`; refresh on current main and expand to all accessible repos |
| Markdown checklist UI | `website/markdown-audit.html`, `website/markdown-audit.js` | Browser review interface | UI currently loads `data/markdown-requirements-audit.json`; validate generated mirror and source path alignment |
| Gap policy | `config/buddy/markdown-implementation-gap-policy.json` | All tracked `.md` and `.mdx` policy, path roots, status taxonomy | Preserve as policy source |
| Gap collector | `tools/audit_markdown_implementation_gaps.py` | Extracts actionable lines, referenced paths, missing paths, tests and workflows | Does not semantically prove requirement fulfillment; use as discovery only |
| Gap outputs | `config/generated/markdown-implementation-gap-audit.json`, `website/data/markdown-implementation-gap-audit.json`, `reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md` | Generated evidence/index | Regenerate only through canonical collector and verify deterministic CI |
| PR history | `docs/engineering/PR_RECONCILIATION_LEDGER.md` | All-state PR reconciliation history | Extend with exact-head review batches; metadata inventory is not forensic review |
| Chat/source corpus | `docs/engineering/DREAMCO_PROJECT_CHAT_CORPUS.md` | Prior conversation and Library artifact index | Explicitly partial; expand with exact transcript and artifact provenance |

Do not introduce another independent Markdown checklist, gap collector, or generated source of truth. Converge existing audit outputs on a single canonical requirement ID/coverage registry.

## First-pass implementation traceability

| Requirement ID | Requirement | Canonical implementation candidates | Tests | Workflows | Current evidence/status |
|---|---|---|---|---|---|
| TRACE-001 | Compile Markdown capability declarations safely | `tools/markdown_capability_compiler.py`; `docs/MARKDOWN_TO_CAPABILITY_COMPILER.md` | Compiler tests to be located/verified | Compiler validation workflow to be mapped | Compiler exists; generated bundles are candidates only; isolated execution/release gate not proven |
| TRACE-002 | Map every Markdown requirement to implementation, tests and workflow | `tools/audit_markdown_implementation_gaps.py`; policy JSON; generated audit outputs | `tests/test_markdown_implementation_gaps.py`; `tests/test_markdown_gap_audit_workflow_safety.py` | `buddy-ci-safe-repair.yml` and Markdown gap validation workflow | Collector and tests exist; refresh and exact-head test evidence required |
| TRACE-003 | Reconcile historical and active PR work without duplicate implementations | `docs/engineering/PR_RECONCILIATION_LEDGER.md`; `docs/engineering/pr-inventory-snapshots/` | Ledger validators and PR-specific tests to be mapped | PR checks for each exact head | Existing ledger explicitly says metadata-only inventories are not complete forensic reviews |
| TRACE-004 | Natural-language brief to validated media storyboard | `media_studio/services/storyboard_planner.py`; `media_studio/docs/STORYBOARD_PLANNER.md` | `media_studio/tests/test_storyboard_planner.py` | `.github/workflows/media-creator-pipeline.yml`; `.github/workflows/media-studio-tests.yml` | Typed provider-injected planner and contract tests exist; docs say customer API is not yet mounted and no production LLM provider is wired |
| TRACE-005 | Creator production jobs, CAP-11 checks and durable artifact manifests | `media_studio/services/creator_pipeline.py`; `buddy/server/creator_studio_api.py`; `stages/10_media_studio/rights_gate.py`; `stages/10_media_studio/director.py` | Creator pipeline, rights gate, API and render tests to be enumerated | `media-creator-pipeline.yml` | Creator pipeline docs describe SQLite job persistence, owner-scoped API factory and CAP-11 rechecks; host wiring, real renderer and secure download still required |
| TRACE-006 | Persona preference UI and safe identity authorization | `client/src/components/PersonaStudioPanel.tsx`; `buddy/persona/custom_persona_studio.py`; `buddy/server/persona_studio_api.py`; `docs/PERSONA_STUDIO_CAP11_INTEGRATION.md` | `npm run test:persona-studio` plus API/CAP-11 tests | Main app CI/check workflow to be confirmed | Built-in voice preferences exist; custom voice/avatar bindings are explicitly not active in customer Express panel |
| TRACE-007 | Media Studio UI for approved voices/avatars, styles/genres and real MP4/certificate ZIP download | Existing `website/studio.js` and media studio UI are candidate surfaces; exact maintained Command Center entrypoint remains to be confirmed | UI, auth, export, CAP-11, tenant-isolation and download tests required | Media creator pipeline + frontend build/test workflow | User explicitly requested this integration; do not claim implemented. `client/mesh_control_center.html` was not found by indexed search |
| TRACE-008 | Command Center persisted repository/task/evidence state | Existing Command Center app and data contracts; exact owner files/DB migrations to be mapped | Persistence, migration, backup/restore, access-control and E2E tests | Command Center CI/deploy workflows | Existing PR #19183 is a draft and its description excludes managed DB backup/PITR/encryption/retention/restore drills; reconcile before relying on it |
| TRACE-009 | Shared specialist repositories improve Buddy efficiency without duplicated orchestrators | Shared BuddyEnvelope/capability contracts, repo manifests and adapter registries (paths to be inventoried per repo) | Contract compatibility, conformance, integration and failure-isolation tests | Each specialist repo CI plus central integration workflow | Repo-level ownership and actual interfaces are not yet verified across all 19 repositories |
| TRACE-010 | Training and model promotion are evidence-backed | Canonical training manifests, dataset rights gates, checkpoint receipts, holdout evaluation and model registry (exact current owners to be mapped) | Dataset leakage, reproducibility, benchmark, regression and promotion-gate tests | Training workflow(s) and release gate to be exact-head verified | Scheduled jobs/catalogs do not prove training; no training completion is asserted by this inventory |

## Media planner/UI integration contract

1. Buddy's natural-language intent router classifies a creator request and calls the existing typed `StoryboardPlanner`; do not create a second planner implementation under `buddy/media/` unless the existing service cannot be adapted.
2. Parse user brief, target duration, production type, platform, visual style, genre, script/lyrics request and cast roles into a bounded validated request object. Treat prompt content as untrusted.
3. The planner returns a typed storyboard only. Persist it against an authenticated owner/job; expose plan status distinctly from rendering status.
4. Cast bindings are asset IDs resolved by the trusted server from the canonical rights/consent registry. Never accept a client-supplied `approved=true` or raw voice/face asset ID as proof.
5. A named person (including a brother/family member) requires active CAP-11 consent scoped to the intended voice/likeness use, subject/requester/tenant binding, receipt, source hash, expiry and revocation checks immediately before render.
6. Model/checkpoint rights must be verified for the selected use and commercial context. A model's repository license alone is insufficient.
7. UI must show readiness honestly: available, consent required, rights review required, adapter unavailable, queued, rendering, failed, rendered, export-ready. Do not offer unusable controls.
8. MP4 and ownership-certificate ZIP are downloadable only after a real renderer returns files, output hashes are verified, provenance/rights manifest is generated, and authenticated owner-scoped download authorization passes.
9. The certificate must describe source assets, creator inputs, model/checkpoint revisions, licenses, attribution, consent receipts/IDs (not raw private recordings), output hashes, timestamps and review status. It is a provenance record, not a legal guarantee or ownership transfer.
10. Add prompt-injection, unauthorized identity use, revoked consent during render, cross-owner access, path traversal, zip-slip, artifact tampering, missing renderer, provider outage, cancellation and retry/idempotency tests.

## Conflict and duplicate resolution rules

- One canonical orchestrator in Buddy OS; specialist repositories expose bounded adapters and capability manifests.
- One canonical division registry; generated dashboards and reports read from it. Resolve 45/46/55/65 discrepancies against the live registry before altering counts.
- One Markdown gap collector and one canonical coverage registry; merge the useful work from older audit/checklist PRs instead of maintaining parallel checklists.
- One typed storyboard planner. Prefer extending `media_studio/services/storyboard_planner.py` and its tests over adding a duplicate `buddy/media/nl_script_writer.py`.
- Keep Persona Studio preference controls separate from actual voice/likeness asset binding until CAP-11 principal mapping and media transport are production-verified.
- Do not merge overlapping PR alternatives together. Compare exact diffs and head SHAs, preserve unique tests/docs, and select or consolidate one implementation.
- Distinguish catalogued/configured/connected/authorized/healthy/sandbox-verified/production-verified states.

## Required next execution batches

1. Refresh the tracked Markdown and MDX inventory from current main; preserve the 2026-11-28 manifest as history.
2. Enumerate Markdown files in all 19 accessible repositories; attach path, blob SHA, size, repo, branch, and duplicate-hash group. If a repo tree cannot be enumerated with available GitHub permissions, mark it blocked rather than assuming zero files.
3. Expand conversation corpus with source IDs and exact message-level approval evidence; classify each suggestion approved, rejected, undecided, or superseded.
4. Reconcile all open, merged and closed PRs by exact head/base SHA, changed files, commits, review threads, linked issues, current checks and dependencies.
5. Build a normalized requirement-to-code/test/workflow/PR/evidence graph and detect duplicate owners/symbols.
6. Implement the missing approved media planner host integration and Media Studio UI only after target app surface and auth/consent contracts are verified.
7. Run focused tests, repository CI, isolated sandbox tests, integration/E2E, security/rights tests, and production smoke tests with real environment evidence.
8. Prepare focused PRs; owner merges; after each merge, refresh base, rerun impacted tests, and update evidence.

## Completion criteria

A requirement is not complete until it has: approved source and decision ID; one canonical owner; code/config path; task/issue; focused tests; workflow; exact commit and run ID; sandbox/integration evidence; production evidence where applicable; rollback path; and owner review. Unknowns remain explicitly open.
