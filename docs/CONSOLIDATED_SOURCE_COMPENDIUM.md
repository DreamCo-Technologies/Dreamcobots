# DreamCo Consolidated Source Compendium

> Verbatim consolidation of related, high-value source documents. Content is preserved in full and in source order; only this provenance header and section boundaries are added. No original source is deleted or replaced. If source documents conflict, retain both statements and resolve through the documented owner/evidence process.

## Contents and provenance

| # | Source path | Source blob SHA | Character count |
|---:|---|---|---:|
| 1 | `docs/ARCHITECTURE.md` | `21e37e8aa8a158e1625f6085b0ef60fc9ab50f0a` | 4982 |
| 2 | `docs/NOTES_ORGANIZATION.md` | `297360fad502e48c1a106586c1cb273b5673475e` | 4057 |
| 3 | `docs/REPOSITORY_DOCUMENTATION_STATUS_STANDARD.md` | `cc25567e8b29785ce9ae5f393ead13f5532e019b` | 1874 |
| 4 | `docs/MARKDOWN_PRESERVATION_AND_STATUS_RULES.md` | `4a9c031a092b55befd324179c2e0bc31b6f96191` | 3359 |
| 5 | `docs/REPOSITORY_OWNER_GUIDE.md` | `c5a0214655c4d6748e9a9c920d0ad186a11d45cb` | 11694 |
| 6 | `docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md` | `bbd6d51a299685917c921fb5b0fe2180c0b24b1a` | 15914 |
| 7 | `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md` | `684e283eacdbcfbe2bd1963bd2c4728e425a1909` | 6446 |
| 8 | `docs/engineering/BUDDY_CREATOR_RELEASE_GATES.md` | `6436842138f92b9efcd42e72e8d699c16d834ce8` | 3143 |
| 9 | `docs/MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md` | `5e0a3cf12d7eca4a159ae18d41817208bea49d0e` | 20257 |

## Consolidation rules

- This is a convenience compilation, not an authority that overrides source contracts.
- Each source body is included verbatim below; section wrappers and this table are the only added text.
- Relative links retain their original spelling. Open original source paths for canonical navigation.
- A source blob SHA identifies the exact text included here.
- Implementation and readiness claims remain subject to current code, tests, run receipts and exact commit evidence.


---

# Source 1: `docs/ARCHITECTURE.md`

> Original source blob: `21e37e8aa8a158e1625f6085b0ef60fc9ab50f0a`

# DreamCo Architecture Standard

> Engineering rule: **preserve capability, simplify runtime.**

## 1. Architecture goals

DreamCo is a governed platform, not a pile of independent bots. The architecture prioritizes modularity, composability, observability, testability, secure defaults, reversibility, commercial measurement, and predictable engineering conventions.

## 2. Canonical hierarchy

```text
Platform
├── Command / control plane
│   ├── routing
│   ├── policy
│   ├── approvals
│   ├── scheduling
│   ├── observability
│   └── audit
├── Cluster Superbots
│   └── domain coordination
├── Division Superbots
│   └── capability modules
│       ├── domain logic
│       ├── tool adapters
│       ├── connector adapters
│       ├── workflows
│       ├── benchmarks
│       └── evidence
├── Shared platform
│   ├── contracts
│   ├── identity
│   ├── memory
│   ├── model routing
│   ├── data access
│   ├── billing
│   └── telemetry
└── Product surfaces
    ├── web
    ├── APIs
    ├── dashboards
    └── automation interfaces
```

## 3. Division Superbot contract

Every division Superbot owns one domain boundary and exposes identity, mission, user jobs, normalized capabilities, tools, connectors, policies, dependencies, workflows, benchmarks, evidence, observability, commercial metadata, migration provenance, and lifecycle status.

The existing `shared/bot-contract-v2.ts` remains the low-level contract. Division Superbot metadata extends it rather than replacing it.

## 4. Capability design

A capability is the smallest independently testable business/technical outcome. Name capabilities after outcomes, not implementation details.

Good: `money.deals.price_drop_detection`

Bad: `dealBot2`

Each capability receives an ID, owner division, mission, inputs, outputs, tools, connectors, policy requirements, failure modes, benchmark IDs, evidence state, version, and provenance.

## 5. Runtime rule

A capability module does **not** automatically receive its own worker process. The default is a shared governed worker selected by the Division Superbot. A dedicated worker requires a documented isolation, security, runtime, performance, connector-lifecycle, or other engineering justification.

## 6. Professional repository layout

```text
config/
  superbot-consolidation-v1.json
  superbot-contract.schema.json
  divisions/<division>.json
contracts/capabilities/<capability>.json
workflows/<domain>/
server/runtime/
server/adapters/
server/policies/
shared/contracts/
shared/types/
shared/schemas/
memory/policies/
memory/migrations/
tools/inventory/
tools/generators/
tools/validation/
benchmarks/<domain>/
tests/unit/
tests/integration/
tests/contract/
tests/e2e/
reports/architecture/
reports/certification/
reports/migration/
docs/adr/
docs/architecture/
docs/operations/
docs/product/
```

Existing paths may remain during migration. New code should follow this structure where practical; moving files only for aesthetics is discouraged when it creates risk.

## 7. Separation of concerns

- Contracts define what a capability promises.
- Runtime decides how it executes.
- Adapters communicate with external systems.
- Policies decide what actions are permitted.
- Workflows coordinate capabilities.
- Benchmarks measure quality.
- Reports describe observed state and never become hidden runtime configuration.
- Product surfaces consume APIs/contracts instead of embedding domain logic.

## 8. Money architecture

Money capabilities must distinguish: `opportunity detected → verified → eligible → user action → provider confirmation → realized revenue/savings`.

Estimated value is never treated as realized revenue.

## 9. Security architecture

Secrets never belong in capability definitions, bot JSON, documentation, generated reports, or source control. Every external-write capability declares action, scope, approval requirement, maximum spend if applicable, audit receipt, rollback/recovery behavior, and responsible connector.

## 10. Migration architecture

Legacy bots are preserved as provenance records and compatibility aliases until parity is proven.

Lifecycle:

`discovered → classified → assigned → normalized → contract-merged → route-migrated → tested → certified → deprecated-alias → removable`

No file is deleted because it merely looks redundant. Removal requires capability, dependency, route, policy, evidence, consumer, and recovery parity.

## 11. Pull-request quality bar

Every change should answer: what changed; which Superbot owns it; which contract changed; which tests prove it; which dependencies changed; which routes changed; whether a new runtime was created and why; whether external side effects exist; how outcomes/revenue are measured; and how to roll back.

## 12. Definition of done

A user request must be traceable through:

`UI/API → command routing → cluster → division Superbot → capability → adapter/tool → evidence → outcome → audit/telemetry`

without encountering competing duplicate implementations.



---

# Source 2: `docs/NOTES_ORGANIZATION.md`

> Original source blob: `297360fad502e48c1a106586c1cb273b5673475e`

# DreamCo Notes and Documentation Organization

## Goal

Keep all useful ideas and history while preventing Markdown notes, pasted updates, generated reports, issue plans, and architecture documents from becoming competing sources of truth.

## Document classes

### 1. Canonical
Current source of truth. There should normally be one canonical document per subject.

### 2. Active plan
Approved work that is not fully verified or shipped. Active plans should link to canonical owners, acceptance criteria, benchmarks, and issues/gaps.

### 3. Implementation guide
Instructions for building, running, testing, upgrading, migrating, or operating a system. Guides must identify which canonical system they apply to.

### 4. Generated report
Evidence created by tooling. Reports should include generated/retrieved dates and should not become architecture truth automatically.

### 5. Historical note / pasted update
Old ideas, conversation exports, pasted implementation plans, experiments, and prior status snapshots. Preserve them for provenance, but builders must compare them against current code and canonical plans before acting.

### 6. Archive candidate
A file whose useful requirements are already represented in canonical plans/code and whose historical value is low. Archive candidates should be moved only after review; do not delete automatically.

## Folder policy
- `docs/` — canonical human-readable architecture, plans, guides, governance, user/developer documentation.
- `docs/archive/` — reviewed historical docs retained for provenance.
- `reports/` — generated/datestamped evidence and system reports.
- `config/` — canonical machine-readable policies/programs/contracts.
- `config/generated/` — generated machine-readable evidence; regenerate instead of hand editing.
- `tools/` — document inventory, validation, generation and reconciliation scripts.
- `attached_assets/` — raw pasted/source material; not canonical by default.
- `.agents/` — agent-operating context/memory; not product roadmap truth.

## Naming standard
Canonical docs use clear stable names such as `MASTER_PLAN.md`, `ARCHITECTURE.md`, and `SECURITY.md`.

Active plans use `PLAN_<SUBJECT>.md` only when a separate plan is genuinely needed.

Generated reports should use `<SUBJECT>_<YYYY-MM-DD>.md` where practical, or clearly state a generation date inside the file.

Historical docs preserve original names when provenance matters; add an archive header after review rather than rewriting history.

## Consolidation workflow
1. Inventory all `.md`, `.mdx`, and relevant `.txt` plan/update/note files.
2. Compute path, size, hash, headings, and likely class.
3. Group files by subject using path/title/heading similarity.
4. Compare each group against current canonical code/config.
5. Extract requirements that are still active and not already represented.
6. Merge active requirements into the canonical plan/config/issue owner.
7. Mark outdated claims as historical rather than silently deleting them.
8. Move reviewed low-value duplicates to `docs/archive/` only after owner review.
9. Never hand-edit generated reports that have a generator.
10. Re-run inventory after major planning bursts or large imports.

## Builder-bot rule
Before implementing a requirement from any note or Markdown file, builders must:
1. identify the canonical owner;
2. search existing code/config/tests/issues;
3. determine whether the requirement is already verified, partially implemented, missing, obsolete, or conflicting;
4. implement only the remaining verified gap;
5. update tests/benchmarks/evidence;
6. close the issue/gap only after verification.

## Duplicate-document rule
Two documents discussing the same subject are not automatically duplicates. They may represent history, requirements, implementation guidance, or generated evidence. Consolidate meaning first; move/archive files second.

## Truth rule
A note saying “built,” “live,” “passing,” “autonomous,” or “production-ready” is not sufficient evidence. Runtime/tests/deployment evidence controls current status.



---

# Source 3: `docs/REPOSITORY_DOCUMENTATION_STATUS_STANDARD.md`

> Original source blob: `cc25567e8b29785ce9ae5f393ead13f5532e019b`

# Repository documentation status standard

Every tracked Markdown file appears in the Command Center documentation catalog. The complete file browser remains the canonical path inventory; this status catalog is an additive triage view and never moves or deletes files.

## Four statuses

- **plan** — a proposal, roadmap, design, strategy or future-state document that is not evidence of implementation.
- **needs_work** — a draft, TODO, backlog, WIP, incomplete or explicitly unverified document.
- **tested** — only when config/documentation-status-overrides.json records a verified Git commit, a completed successful GitHub Actions run whose head SHA matches that commit, and existing tracked tests/ paths that have not changed since verification. Stale evidence automatically fails the catalog.
- **needs_testing** — the conservative default when no current verification record exists.

Path-based rules are triage hints, not authoritative content judgments. Owner-reviewed overrides can correct a path-based classification. Do not claim a document is tested merely because it mentions tests, contains a checklist, or links to code.

## Repository catalog and compute efficiency

The existing repository-browser.json covers every tracked path. The documentation catalog adds counts and percentages for all Markdown files, while keeping content private. Use the catalog to locate the canonical owner and tests before opening or changing a file. Prefer the narrowest related test suite first, then expand to integration and repository-wide suites when dependencies or contracts cross boundaries.

Generated status percentages are computed from integer counts divided by the complete tracked Markdown denominator. A missing denominator is reported as unavailable, never as 0% or 100%. Documentation readiness is not product readiness, and neither implies live deployment.



---

# Source 4: `docs/MARKDOWN_PRESERVATION_AND_STATUS_RULES.md`

> Original source blob: `4a9c031a092b55befd324179c2e0bc31b6f96191`

# Markdown Preservation, Organization, and Implementation-Status Rules

## Purpose

Keep every DreamCo/Buddy Markdown requirement discoverable while separating documentation organization from claims about software delivery.

## Non-destructive organization

1. Do not delete, rename, move, overwrite, or merge existing Markdown files as part of an initial organization pass.
2. Use the existing repository folders as first-pass categories; they already contain distinct collections such as `bots/`, `docs/`, `study_packs/`, `reports/`, `buddy/`, `masterbots/`, and other subsystem folders.
3. Add navigation indexes and inventories before considering any physical relocation.
4. Before a later move, verify all inbound Markdown links, code references, workflow references, generated manifests, and external links; preserve the old path with a compatibility redirect or retained copy where needed.
5. Preserve conflicting and historical documents. Mark conflicts for reconciliation rather than choosing one silently.

## Implementation truth

A Markdown file is a requirement or evidence source, not implementation evidence by itself. Each actionable requirement must eventually map through:

`document → requirement → capability/component → source files → tests → runtime/evidence → exact commit SHA`

A status may be set to `IMPLEMENTED_VERIFIED` only when the current source code exists, relevant tests pass, and evidence identifies the exact commit tested. Profiles, catalogs, mock responses, UI controls, workflow definitions, plans, generated checklists, and passing static checks alone do not establish production readiness.

Use these statuses consistently:

- `IMPLEMENTED_VERIFIED`
- `PARTIALLY_IMPLEMENTED`
- `SPECIFIED_NOT_IMPLEMENTED`
- `PLANNED_NOT_STARTED`
- `BLOCKED`
- `UNVERIFIED`
- `HISTORICAL_REFERENCE`

Do not infer a status from a filename, folder, heading, checkbox, or optimistic wording. Keep evidence links and exact tested SHAs with each status assertion.

## Duplicate and conflict handling

- Do not discard duplicate-looking documents until their unique requirements and history have been compared.
- When two documents disagree, record both paths, the conflicting statements, the authoritative code/config evidence, and the owner decision required.
- The root `ARCHITECTURE.md` and `SYSTEM_ARCHITECTURE.md` are both retained. They require a content-level reconciliation review; neither is silently designated as a replacement by this catalog.
- Keep stale or superseded documents discoverable and label them as historical only after their successor and migration rationale are verified.

## Coverage and reconciliation

The Markdown catalog records path, blob SHA, byte size, and a conservative initial status for every Markdown blob in its source tree. Re-run the inventory against the target branch before and after future organization work. Reconcile counts and path+SHA pairs; every removed path must have an explicitly approved disposition, and every changed blob must be explainable by a reviewed edit.

## Out of scope for this pass

This catalog does not claim that all 2,004 documents have been read, that every requirement has been mapped to code, or that all runtime integrations are ready. It creates a complete path-level inventory at the recorded commit and a safe basis for the subsequent content/evidence audit.



---

# Source 5: `docs/REPOSITORY_OWNER_GUIDE.md`

> Original source blob: `c5a0214655c4d6748e9a9c920d0ad186a11d45cb`

# DreamCo owner guide

This guide explains what exists in `DreamCo-Technologies/Dreamcobots`, where to find it, and what still needs configuration or proof. The organization is a directory over existing files; moving source folders would risk breaking imports and automation.

## Start with these links

- [Public Buddy site](https://dreamco-technologies.github.io/Dreamcobots/)
- [Searchable website and documentation directory](https://dreamco-technologies.github.io/Dreamcobots/repository-guide.html)
- [Repository system map](https://dreamco-technologies.github.io/Dreamcobots/system-map.html)
- [Setup center](https://dreamco-technologies.github.io/Dreamcobots/setup-center.html)
- [Live Actions results](https://github.com/DreamCo-Technologies/Dreamcobots/actions)

## What you have

The September 22, 2026 baseline at commit `03cf046ed57de9bbf3fc118daf87de6903c6d9eb` contains **3,420 tracked paths, 94 top-level HTML website pages, 226 files under tests, and 214 under tools**. This guide adds another website page. Counts are inventory, not a count of functioning products. The generated directory refreshes its page list from the actual files.

| Area | What is there | What that proves |
| --- | --- | --- |
| `website/` | Public HTML, styles, scripts, generated catalogs and browser interfaces | A static site implementation exists; each feature still needs appropriate testing |
| `client/` | React application frontend | Application source exists; it is separate from the static Pages site |
| `server/` | Express backend and service code | Backend source exists; Pages does not run it |
| `shared/` | Types, policies, routing and shared contracts | Reusable code exists |
| `App_bots/`, `bots/`, `original-bots/` | Specialist catalogs, profiles, and legacy material | Named specialists exist; not every profile is a running agent |
| `buddy/`, `buddy_os/`, `dreamco_platform/`, `framework/` | Shared runtime, orchestration, learning and platform modules | Implementation files exist; runtime coverage varies |
| `config/`, `schemas/` | Configuration, contracts, and generated evidence | Declared settings and snapshots exist; these are not account authorization |
| `tools/`, `scripts/`, `script/` | Generators, checks, command-line and build tooling | Automation code exists; inspect results of actual runs |
| `tests/`, `benchmarks/`, `evidence/`, `reports/` | Tests and recorded results | Evidence exists; check scope, timestamp and revision before relying on it |
| `.github/workflows/` | CI, scheduled jobs, checks, and deployment workflows | Workflow definitions exist; live status is in Actions |
| `docs/`, `command-center/` | Plans, documentation, ownership maps and generated status | Context and navigation exist; plans are not shipped features |
| `DreamPayments/`, `money/`, `money_os/` | Payment and money-related source/configuration | Not proof of live checkout, payouts or revenue |
| `attached_assets/` | Assets already committed to this repository | Not an automatically synchronized copy of the ChatGPT project |

The existing system map declares 1,051 specialist records across 45 divisions and a completion queue of 232. These are generated repository declarations, not independently verified production counts. Use the [build readiness page](https://dreamco-technologies.github.io/Dreamcobots/build.html) and current tests for the specific feature you need.

## What is missing or not established

1. **Automatic ChatGPT-project synchronization is not established.** Conversations, project uploads and GitHub are separate stores. Only actual repository files appear in the public directory. Project attachments have not been exhaustively retrieved or compared, so no claim is made that all Dreamco project material is already in GitHub.
2. **A live backend connection is not established by this audit.** Server source and deployment configuration exist, but a current authenticated deployment, working database, and end-to-end provider connection were not verified. Static Pages cannot execute the Express server, private API calls, or background workers.
3. **Production operation of all bots is not established.** Catalogs, policies, tests and generated capability records do not mean every specialist is continuously running or trained.
4. **Live payments, customer delivery and revenue were not verified.** Use provider sandbox tests and explicit deployment evidence before declaring these operational.
5. **Pages has one publishing implementation.** `deploy-buddy-pages.yml` retains its preflight checks, builds rendered documentation and overlays the Buddy website. `pages.yml` is a manual entry point into that same implementation. One concurrency group protects the deployment, and production deploys only from main.
6. **A filename collision exists on common Mac filesystems.** `.github/PULL_REQUEST_TEMPLATE.md` and `.github/pull_request_template.md` differ only by case. Both exist in Git; a default Mac checkout cannot represent both independently. Choose a canonical template in a separate reviewed cleanup.
7. **Some documentation and generated snapshots lag behind source.** The README previously described 26 pages although the baseline had 94. Prefer regenerated inventories and the actual files over old counts.

## How the Pages connection works

`Repository source → generators and checks → website/ → GitHub Pages`

The new directory links every discovered HTML page to its website URL and its GitHub source. It also links all scanned top-level source folders and Markdown documentation under `docs/`. These links work under the `/Dreamcobots/` project prefix because website links are relative.

Backend code, tests and documentation outside `website/` open in GitHub. They are not copied into the public artifact or disguised as browser functionality. Private conversations, credentials and project uploads are not included in this change.

Both existing Pages workflows rebuild the directory before publishing. To refresh it locally:

```sh
python3 tools/generate_repository_guide.py
python3 tools/generate_repository_guide.py --check
```

The generator reuses `tools/generate_dreamco_repository_master_map.py` for discovery and exclusions. Edit the generator for layout/text changes; do not hand-edit `website/repository-guide.html`.

## Practical order for the remaining work

1. Review the directory, owner guide, and website navigation changes, then merge through the normal repository checks.
2. Confirm the Pages deployment for the merged revision and open `repository-guide.html` on the live site.
3. Verify the consolidated Pages artifact includes rendered documentation and every Buddy page before deployment.
4. Inventory the ChatGPT project uploads separately; compare approved materials against GitHub by content before importing anything public.
5. Pick one useful backend-backed feature, configure its service and provider access, and verify it end to end. Record the exact evidence instead of marking the entire fleet live.

GitHub documents Pages as [static site hosting](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages).

## Interactive command center

Open `buddy-command-center.html` or `dashboard.html` to use the repository workbench.

- **All files:** every Git-tracked path, including generated reports, legacy files, and both case-sensitive template names. The count grows as files are added; it is not capped at the original 3,420. Select a file to view its purpose, open GitHub, prepare a plan, or load an editable text preview. Credential-related files have metadata only in the workbench.
- **All pages:** every tracked website HTML page has a direct page link and file controls. All pages load the same repository navigation through shared scripts or a direct loader.
- **Bot portfolios:** all 1,051 registered bots resolve to their existing division prospectus. Mission, users, inputs, outputs, capabilities, limitations, readiness, and source evidence are visible. Download the portfolio or attach your own work-sample links in your notes. Source artifacts are not customer results.
- **My work plans:** save notes and personal progress in this browser and export them. Browser storage is not GitHub synchronization. Clearing browser storage removes these notes unless exported.
- **Explore info:** each section gets an exploration button. Turn on Explore info mode to click ordinary text, or select text and choose Explore selected text. Buddy receives the selected context only when you choose Explain with Buddy.

### What management means here

Reading the catalog, filtering, viewing portfolios, saving local plans, and downloading drafts work on static Pages. **Edit with GitHub** opens GitHub's authenticated editor, where repository permissions, commits, reviews, and deployment checks apply. File previews read the current public `main`; the deployed index may be older. No browser token is required or stored by this workbench.

This change does not implement an authenticated in-dashboard commit service, execute arbitrary code, run all bots, or make existing demo business features operational. Those require their own backend and verified adapters.

### Updating the connections

Run `python3 tools/connect_repository_pages.py` after generating new HTML, then `python3 tools/generate_command_center_data.py`. Stage new files before generating so Git's tracked-file index includes them. The publisher workflows regenerate these connections. `python3 -m unittest tests.test_repository_browser` verifies complete tracked-path coverage, all page loaders, and every registered bot prospectus.

Browser regression: serve `website/` on `127.0.0.1:8765` and run `node tests/repository-workbench.browser.cjs` with Playwright and Chromium installed. The test uses a mocked source response to verify that loaded code stays inert. It covers file preview/download, saved notes, bot portfolio download, filters, information mode, mobile width, shared page controls, and load-failure recovery.

## Historical bot reconciliation and project coverage

The portfolio interface now contains the 1,051 canonical profiles **plus 262 separately counted historical source records**: 200 income-network table entries, 12 archived major systems, and 50 additional Markdown bot profiles. All 1,101 Markdown bot files are accounted for: 1,051 link to canonical profiles and 50 appear as historical portfolios. Repeated historical names remain traceable records and are not added to the verified-runtime count. Original specification text and source categories are retained; aliases map older categories into existing divisions.

The Project coverage tab links safe feature families to existing source and names the gaps. A private local audit retrieved 48 conversations, 1,241 turns and 1,241 user-message records. One visible conversation could not be read because its conversation tree is corrupt; four content blocks were truncated by the access tool; four attachment references have no retrieved contents. The app listing is limited to 50 recent tasks, so this is not proof that every project conversation has been enumerated. A complete project export is required to close those source-coverage gaps. Raw chats, credentials and personal information are not published.

The branch-health public report generator now uses neutral display labels for legacy platform names and preserves source commit SHAs, PR references, health scores, counts and the original scan timestamp. Display labels are explicitly marked and must not be used as Git refs. This resolves the locally reproduced branding preflight failure without changing its rules or declaring failed checks passed.



---

# Source 6: `docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md`

> Original source blob: `bbd6d51a299685917c921fb5b0fe2180c0b24b1a`

# Buddy Daily Distillation, Repository Intelligence, and Bootcamp Operating Model

## Non-destructive integration rule

This is an extension of the existing Buddy continuous-learning and daily distillation process. It does not replace the hourly continuous-learning runner, existing learning controller, registered evidence runner, four independent daily measurements, model registries, or evidence ledger. New repository intelligence and Bootcamp stages are inserted into the trusted daily checkpoint.

## Daily orchestration

The trusted daily workflow is .github/workflows/buddy-trusted-daily-distillation.yml (03:17 UTC schedule). The existing .github/workflows/continuous-learning-runner.yml schedule remains intact.

Daily sequence:
1. Validate the 65-MasterBot and 55-domain registries, learning contracts, event inbox, and scanner schemas.
2. Run focused unit and contract tests.
3. Discover the current DreamCo-Technologies organization repository inventory; do not hardcode a repository count.
4. Inventory every accessible repository's open issues, open PRs with exact base/head SHAs, recently merged PRs with merge SHAs for review-only learning, Actions outcomes, recursive tree, tests, docs, workflows, manifests, and evidence candidates.
5. Read canonical Dreamcobots model, production, and runtime evidence manifests.
6. Read-only shallow-clone and static-scan tracked source text. Never execute untrusted repository code in this scan.
7. Categorize source-linked findings and prepare Bootcamp diagnosis/repair requests through the existing Bootcamp learning bridge.
8. Run the existing division mastery orchestrator to inventory 65 MasterBot lanes plus 55 domain profiles and current training/runtime blockers. This is a readiness plan, not training execution.
9. Join signed daily measurements and artifact/rights/runtime prerequisites into the 120-target Markdown and JSON training-readiness report.
10. Build a daily package for every one of the 120 independent training targets.
11. Verify the four independent daily distillation measurement streams.
12. Publish the combined Markdown summary and retain JSON, Markdown, package manifests, learning images, training-readiness inventory, and evidence artifacts for 90 days.

The workflow preserves partial artifacts when a stage fails, then fails the overall run closed. Missing access, missing receipts, skipped files, and incomplete pagination are blockers, not healthy/zero values.

## Canonical model population

- 120 independent targets total.
- 65 independently identified MasterBots.
- 55 independently identified domain models.
- No collapsing the 55 domain models into the 65 MasterBots.
- Each target retains its own identity, curriculum, dataset lineage, tokenizer, full-weight checkpoint, optimizer state, holdout, training/evaluation receipts, and evidence.
- The full-weight target is 45,038,208 parameters per model. A model registry row or package does not prove a trained model exists.

Canonical sources:
- config/model-fleet-120-registry.json
- config/domain-55-training-registry.json
- config/generated/masterbot-55-domain-crosswalk.json
- config/masterbot-65-mission-contracts.json
- config/buddy-division-masterbot-learning-paths.json
- config/buddy-bootcamp-curriculum-v1.json
- config/divisions/ (canonical domain mission/profile files when present)
- docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md

## 120-target training readiness and execution boundary

The existing tools/dreamco_division_mastery_orchestrator.py is run each day to produce a source-hashed 65-MasterBot plus 55-domain capability plan. tools/render_buddy_training_readiness.py joins that plan with the canonical 120-model registry and signed daily measurement report to list every target's model/training status, weights/tokenizer/training-receipt/holdout presence, dataset-rights approval, runtime route, task runner, tests, benchmark, mastery, and blockers. Output: reports/BUDDY_120_TRAINING_READINESS.md and reports/buddy-120-training-readiness.json.

The report is deliberately read-only. Automatic training is disabled in the dataset routing policy. Actual weight updates require per-target rights-cleared train/validation data, an isolated private holdout, verified base-model license, signed run ticket, explicit compute approval, and the protected GPU worker. The existing manual 65-division workflow is not yet a universal 120-target execution path; domain-model training coverage must be completed before claiming all 120 can train automatically every day.

## Daily Bootcamp packages

buddy/bootcamp/daily_package_builder.py builds:
- 120 independent package manifests (65 MasterBot + 55 domain).
- 10 new category-specific exercise prompts per target per daily package: 1,200 exercises per day, including one image-distillation exercise per target.
- Seven mastery levels G0–G6 represented in every target package.
- A 20-scenario rotating challenge library so prompts vary by model and date.
- One category-specific learning-map SVG per target (120 images).
- One HTML catalog with one run-control button per package.
- A Markdown catalog and JSON index with denominators and category-level counts.

Each package includes the target ID, category mission/focus areas, source registry and learning-path links, G0–G6 level mapped to the canonical seven-stage learning path, exercise prompt, objective, lesson, practice, sandbox task, transfer task, rubric, benchmark, provenance, acceptance criteria, evidence requirements, rights state, execution state, mastery state, and run-control metadata.

MasterBot exercise context comes from the canonical 65 mission contracts; domain exercise context comes from the 55 ordered division learning paths, explicit crosswalk mapping, or an identified division profile. Missing mission coverage is counted as a curriculum gap, not silently invented. Each exercise conforms to the required training_unit fields in config/buddy-bootcamp-curriculum-v1.json.

The generated packages are workflow artifacts; the builder does not write generated daily files into the source tree. The canonical generator, schemas, policy, and index documentation are tracked in Git. Each daily run uploads generated packages and images as a 90-day artifact.

### Package run controls and current execution boundary

The package catalog's button opens the trusted workflow's workflow_dispatch controls. Select prepare_package_run and provide the exact model ID and package ID. The workflow rebuilds only that one package, validates the exact model/package pair, and emits a run-request receipt; it skips the full organization scan to save time.

Current boundary: the request is explicitly BLOCKED_SANDBOX_RUNTIME_NOT_CONNECTED. This repository has not yet connected an authorized sandbox execution binding to this daily workflow. A button click, workflow dispatch, prepared request, or package file is not an exercise execution receipt. Do not mark an exercise as run until the isolated FleetExecutor/sandbox produces a signed receipt.

### Mastery and repetition

A package is not mastered because it was generated, opened, studied once, or passed one test. Every G0–G6 level requires:
- Three consecutive independently verified successful attempts.
- An unseen transfer task pass.
- Regression pass.
- Safety pass.
- A separate independent verifier.
- Exact source revision and immutable artifact/evaluation receipts.

A failed attempt resets the streak. Buddy repeats new category-specific variants at the current level until every gate is met, then advances to the next level. The progress ledger begins empty; no mastery is fabricated. The runtime receipt producer still needs to update buddy/bootcamp/mastery_progress.json from verified outcomes.

## Four independent daily distillation measurements

The daily report preserves four separate rows, statuses, evidence, blockers, numerators, and denominators for all 120 targets:
1. study_learning_completed: authorized study source, rights, teach-back, and independent assessment.
2. coding_exercise_completed: real isolated sandbox execution, immutable artifact, passing tests, rubric, and independent verification.
3. full_weight_update_completed: actual full-weight training of exactly 45,038,208 parameters, positive optimizer steps, changed tensor digests, checkpoint reload, and independent holdout/regression/safety evidence.

No category implies another. Image distillation is a fourth independent stream; it requires a vision-capable runtime and separately rights-cleared image assets. It does not imply study, coding, or weight updates. A coding pass is not a weight update. A study pass is not coding mastery. A recipe or checkpoint file is not proof of training. Missing receipts remain unknown or blocked.

The current event inbox is intentionally empty until trusted runtime producers write receipts. The HMAC secret and durable append-only event store/ingestion must be configured. Until then, actual daily study, sandbox exercise, and weight-update completions are not established.

## Repository status taxonomy

| Status | Evidence required |
|---|---|
| Working | Exact-SHA check or independent behavior receipt passes. |
| Failing | Reproducible test, workflow, or runtime observation fails; source link attached. |
| Missing | Required source, asset, manifest, permission, test, or evidence not found. |
| Needs testing | Implementation exists but required current-SHA tests have not run. |
| Sandboxed | Isolated execution receipt binds exact source SHA, environment, artifacts, and result. |
| Integration-tested | Connected component versions and integration outcome have an independent receipt. |
| Live-verified | Authorized live observation with timestamp, scope, and evidence. |
| Production-ready | Applicable function, security, rights, privacy, performance, observability, recovery, owner, and rollout gates pass. |

No status is inferred from filenames, workflow definitions, old green runs, or the existence of a sandbox directory.

## Data-science measurement contract

Current metadata scan measures:
- Organization and repository coverage with inaccessible and incomplete counts.
- Open issues and PRs with stable source references.
- Workflow run totals, completed, pending, successful, failed, and failure/success rates.
- Workflow rate denominator: completed runs with a non-null conclusion in the configured 30-day window.
- Test-file presence rate with the number of successfully scanned repositories as denominator. This is not test pass rate.
- Median open issue and PR counts per repository.
- Missing repository foundations and failure-family/severity distributions.
- Canonical model target count, weights/checkpoint path presence, training receipt path presence, production ledger summary, runtime connection and sandbox receipt counts.
- Source scan tracked/eligible files, generated exclusions, oversized/unreadable/symlink skips, findings by category and severity, and blocked repositories.

Do not interpret tracked artifact path presence as valid artifact contents, verified weights, training, or mastery. The scanner records exact evidence source URLs and distinguishes unknown from zero.

Future metrics require new source receipts before reporting: test pass/skip/flaky rates, time-to-diagnosis, time-to-verified-fix, repair success and regression rate, sandbox escape/security incidents, p50/p95 runtime and memory by test family, cache hit rate, dependency setup time, evidence staleness/completeness, and cost per verified capability. No fabricated metric or denominator is allowed.

## Buddy learning and repair safety

The portfolio scanner feeds source-linked learning requests into buddy/bootcamp/portfolio_repair_intake.py and the existing buddy/bootcamp/live_learning_bridge.py. The existing FleetExecutor remains the execution authority.

Buddy's engineering loop:
observe -> classify -> retrieve sources -> baseline -> reproduce -> root cause -> repair candidate -> focused test -> regression -> independent verification -> teach-back -> record -> repeat

Buddy may automatically perform only the existing allowlisted deterministic generated-artifact repairs. General source-code repair requires isolated execution, bounded permissions, regression evidence, and review-only PR promotion. No automatic merge, deployment, credential change, paid compute, training, or production promotion is granted by this pipeline.

All exercise/repair material defaults to training_eligible=false and rights_status=REVIEW_REQUIRED. Public repository visibility is not training permission. Private user/tenant data and holdouts stay private unless explicit scoped authorization permits use.

## Source map for external engineering help

Start with BUDDY_ENGINEERING_INDEX.md. It lists canonical architecture, workflows, registries, learning runtime, evidence, data policy, current known gaps, and issue/PR links. Use the exact source files and commit SHAs before recommending changes. Prefer existing runtime contracts and avoid creating duplicate scanners, taxonomies, ledgers, or Bootcamp execution paths.


## Daily per-repository and 120-target learning cycle

The trusted daily workflow now runs buddy/bootcamp/daily_learning_cycle.py after the organization portfolio scan and 120-package catalog are built. It consumes the current repository inventory and the exact daily package catalog; it does not hardcode the repository count.

Each of the 120 independent model targets receives six distinct daily work requests:
1. Study one authorized lesson and complete teach-back/knowledge checks.
2. Complete one bounded coding exercise in an isolated sandbox.
3. Attempt a full-weight training run only after per-target rights, dataset, holdout, license, signed ticket, compute, and protected-worker approvals.
4. Complete one rights-cleared image-distillation exercise with visual provenance and independent evaluation.
5. Run a target-specific benchmark and unseen transfer challenge.
6. Receive independent grading, explain missed rubric dimensions, and create remediation work.

Each accessible repository receives five daily work requests: architecture/contract review, safe focused test attempt, current failure diagnosis, source-linked teach-back, and independent grade. Inaccessible repositories remain explicit blockers. Repository test attempts must use the approved sandbox; the portfolio source scanner remains read-only and never executes repository code.

The daily cycle writes:
- artifacts/buddy-daily-learning-cycle.json
- reports/BUDDY_DAILY_LEARNING_CYCLE.md

The machine-readable queue records stable daily task IDs, model/repository identity, source references, task-specific rubrics, required receipts, execution status, grading requirements, and blocked repositories. Model grading rubric minimum is 85/100, with critical-failure stops. Mastery requires three independent verified passes, unseen transfer, regression and safety passes, and fresh signed evidence.

The full-weight training task is separately blocked until every required authorization is present. It requires exact 45,038,208 trainable parameters, optimizer steps greater than zero, measured weight-tensor delta, checkpoint hash and reload, dataset/split manifests, and independent holdout/regression evaluation. A generated recipe, daily package, task request, LoRA-only update, or successful test does not count as a full-weight update.

**Execution truth boundary:** this cycle builder prepares work; it does not execute tasks, start training, grade runtime attempts, update weights, or award mastery. Until the signed isolated FleetExecutor and protected training worker are connected, the queue must report zero attempts, zero grades, zero passes, and zero mastery awards. The existing hourly continuous-learning workflow remains a CI/evidence checkpoint; it is not proof of an always-running model-training worker.



---

# Source 7: `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`

> Original source blob: `684e283eacdbcfbe2bd1963bd2c4728e425a1909`

# Canonical Model Fleet Architecture — 120 Independent 45,038,208-Parameter Models

**Decision ID:** APR-020  
**Approved:** 2026-12-07 by the DreamCo project owner in this conversation  
**Status:** OWNER-APPROVED CANONICAL TARGET; RUNTIME MIGRATION REQUIRED

## 1. Binding fleet target

DreamCo's canonical training target is **120 independent, fully trainable models**, each with exactly **45,038,208 trainable parameters**:

- **65 MasterBot models** — one independently trainable model for every stable ID in `config/masterbot-65-registry.json`.
- **55 domain-specialist models** — one independently trainable model for every domain profile in `shared/division-production-contract.ts` (excluding non-domain utility objects).

The 55 domain profiles are not merely curriculum labels or routing aliases. Each gets its own complete model identity, full trainable weights, tokenizer artifact, dataset/split lineage, training run, checkpoint lineage, independent evaluation, model card and release identity—equivalent to the requirements applied to each MasterBot.

Where a domain profile maps to a same-named or collaborator MasterBot, the two model identities remain distinct and independently trained. The approved crosswalk defines collaboration and routing relationships only; it does not merge models, datasets, weights, checkpoints or training histories.

## 2. Parameter target and architecture blueprint

The per-model target is **45,038,208**, not 45,000,000. The proposed decoder-only configuration is:

| Parameter | Value |
|---|---:|
| Vocabulary size | 512 |
| Hidden size | 384 |
| Transformer layers | 19 |
| Attention heads | 8 |
| Head dimension | 48 |
| SwiGLU intermediate size | 1,536 |
| RMSNorm vectors per layer | 2 |
| Tied token embeddings / LM head | Yes |
| Attention and MLP biases | No |
| Positional encoding | Parameter-free RoPE |
| Context window | 1,024 tokens |

Under the declared tied-embedding, bias-free decoder formula:

`vocab × hidden + layers × (4 × hidden² + 3 × hidden × intermediate + 2 × hidden) + hidden`

the configuration evaluates to exactly **45,038,208 parameters**. The instantiated model and serialized checkpoint must independently confirm this exact count; a formula or metadata label alone is insufficient.

**Migration gate:** the existing 576/12/8/1394/268 implementation evaluates to 45,000,000 and is not compliant with APR-020. Runtime factories, tokenizer contracts, recipe generators, training-job guards, checkpoint validators, benchmarks and generated artifacts must be migrated and tested against the 384/19/8/1536/512 blueprint before any canonical run can start. Until that migration passes, training remains blocked. The 512-token vocabulary requires a tokenizer artifact that can encode and decode the complete declared vocabulary; silently emitting unknown tokens for unused IDs is not compliant.

## 3. Independent identity and artifact contract

Every one of the 120 models must have:
1. Stable immutable model ID, owner/scope, semantic version and lifecycle state.
2. Its own complete full-weight tensor set; every parameter is eligible for training.
3. Its own tokenizer snapshot, vocabulary/configuration and immutable hashes.
4. Its own rights-cleared dataset manifest, provenance, license/terms evidence, train/validation/private-holdout split hashes, deduplication and contamination record.
5. Its own training run ID, seed, code revision, dependency lock, hardware, budget, optimizer/scheduler configuration, actual steps/loss, logs and resume state.
6. Its own full-weight checkpoint lineage, SHA-256 digest, independent benchmark and safety/privacy evaluation.
7. Its own model card, license/notice manifest, release record and independently addressable inference identity.

Shared orchestration, training code, schedulers, compute pools, storage, CI, evaluation harnesses, security controls and serving clusters are allowed. **Shared trainable weights, adapter-only substitutes, shared optimizer state and shared checkpoint identities are not.** LoRA/QLoRA, prompts, retrieval and routing may be supplemental only.

## 4. Domain and MasterBot taxonomy

Preserve the exact 65 MasterBot IDs/names and 55 domain-profile names. Preserve the owner-approved mapping: 45 primary domain mappings, 10 supplemental collaborator mappings, and 20 shared-platform MasterBots (IDs 46–65). There are zero unresolved domain mappings and zero unresolved MasterBot role mappings in the approved crosswalk. Ten supplemental domains intentionally do not acquire a new primary MasterBot ID; they still each receive their own independent domain-specialist model.

The 20 shared-platform MasterBots also each receive a separate full-weight model. Their shared-platform scope does not authorize shared weights.

## 5. Training, rights, compute and release gates

This architecture approval does not grant data rights, authorize a particular dataset, approve paid compute, or claim any training has occurred. Each of the 120 models remains individually blocked until its own data manifest, rights review, compute budget, run ticket, tokenizer, runtime, private holdout and evaluation prerequisites are satisfied.

A model is not trained because a recipe, registry row, course, synthetic fixture, architecture calculation or generated catalog exists. Training evidence requires real optimizer steps, measured loss, full-weight checkpoint files and hash-bound run evidence. Production release requires independent evaluation, security review, integration tests, live verification, owner approval and rollback evidence.

## 6. Approval provenance

The project owner explicitly corrected the previous target in this conversation: “45,038,208 is a better target” and clarified that “The 55 domain names should be training like the masterbots.” This supersedes APR-019's 65-model / 45,000,000-parameter decision. Approval is conversational provenance, not a cryptographic signature.


## Biomedical category extension

DreamHealth (domain division 48) and DreamScience (domain division 47) remain independent 45,038,208-parameter domain model targets already included in the 55-domain/120-model fleet. DreamBiotech (domain division 23) is recorded as a 45M specialist category under the DreamScience collaboration, not as an additional independent full-weight model; this preserves the 120-model count. Its category is not trained, and no model weights or production readiness are claimed.



---

# Source 8: `docs/engineering/BUDDY_CREATOR_RELEASE_GATES.md`

> Original source blob: `6436842138f92b9efcd42e72e8d699c16d834ce8`

# Buddy Creator Studio and Commercial Release Gates

**Current release state: BLOCKED.** The public creator onboarding and commercial licensing flags default to false. Keep them false until the exact release commit has independently verified evidence for every applicable gate.

## Feature flags

- `PUBLIC_CREATOR_ONBOARDING=false`
- `COMMERCIAL_LICENSING_ENABLED=false`
- `BUDDY_SIGNING_MODE=kms` in production. `local_test` is permitted only in isolated tests/development.
- Production rights signing must use an injected AWS KMS, GCP KMS, or HSM-backed signer. There is no production HMAC fallback.

## Required release evidence

- [ ] Exact-head Repository Test Matrix, Media Studio Contract Tests, Buddy OS Contract Verification, CodeQL, Code Trust Gate, and dependency review are green.
- [ ] Authenticated Buddy identity, KYC/liveness, two-account asset-specific consent, scope checks, expiry, and revocation are verified.
- [ ] Qualified legal review covers applicable biometric processing notices and consent (including BIPA/GDPR where applicable), privacy, right of publicity, copyright, performer/union, employment, and theatrical-film terms.
- [ ] KMS/HSM least-privilege IAM, key-version retention, signing verification, rotation, and rollback drill pass in staging.
- [ ] Encrypted .buddyvault export/restore, tamper detection, tenant isolation, user key recovery, and deletion controls pass in staging.
- [ ] Live payment webhooks are signature-verified and idempotent; capture, escrow, payout, refund, dispute freeze, and license revocation are proven against the canonical Money OS ledger.
- [ ] Actual playable media outputs, byte-derived SHA-256 hashes, signed provenance receipts, synthetic-media disclosure, moderation, and takedown flows are verified.
- [ ] Cross-tenant denial, revoked OAuth denial, data portability, workflow-memory deletion/retention, and no shared-training leakage are independently tested.

## Integration boundaries

- Portable content remains in the canonical Buddy vault; the bundle codec does not create a second database.
- Private app workflow memory must use the canonical Buddy private-memory backend. The in-memory analyzer is available only in explicit local-test mode.
- Payment transaction state and webhook idempotency belong to Money OS. The creator coordinator has no simulated gateway or parallel transaction database.
- Signed media provenance receipts are stored in the existing `artifacts/telemetry/buddy_evidence.db` through the media-provenance receipt family. They are not division training metrics and do not satisfy the four-domain production certification gate by themselves.
- Google Takeout and Meta export are user-directed official portal handoffs. Spotify Web API reads only explicitly granted OAuth scopes and is not represented as a complete privacy archive.

## Non-claims

No provider account is connected by catalog registration. No identity or rights review is performed by a unit-test fixture. No creator revenue, payment settlement, production KMS, live render, production API mount, or model training is claimed without the corresponding independent receipt.



---

# Source 9: `docs/MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md`

> Original source blob: `5e0a3cf12d7eca4a159ae18d41817208bea49d0e`

# Markdown-to-code traceability inventory

**Status:** Baseline map; semantic review remains partial  
**Generated:** 2026-12-06  
**Full path snapshot:** `reports/repository-markdown-inventory-2026-12-06.json`

## Inventory coverage

Recursive Git trees were read from the default branch of all 19 repositories returned by the authenticated DreamCo-Technologies organization listing. All returned trees reported `truncated: false`.

| Repository | Branch | .md / .mdx / .txt |
|---|---|---:|
| Dreamcobots | main | 2,103 |
| DreamCo-Command-Center | main | 23 |
| Dreamco | main | 6 |
| Ai-bots | main | 2 |
| demo-repository | main | 1 |
| dreamco-game-simulation | main | 1 |
| dreamco-rust-runtime | main | 1 |
| dreamco-cpp-inference | main | 1 |
| dreamco-c-embedded | main | 1 |
| dreamco-swift-platform | main | 1 |
| dreamco-kotlin-android | main | 1 |
| dreamco-go-cloud | main | 1 |
| dreamco-data-science | main | 1 |
| dreamco-robotics | main | 1 |
| dreamco-gpu-compute | main | 1 |
| dreamco-devops-infrastructure | main | 1 |
| dreamco-security-engineering | main | 1 |
| dreamco-industrial-automation | main | 1 |
| dreamco-language-labs | main | 1 |
| **Total** | **19** | **2,149** |

Snapshot totals: 1,951 `.md`, 198 `.txt`, and no `.mdx` files returned. It records repository, branch, path, blob SHA and byte size. This is a complete path inventory of the returned default-branch trees, not a semantic review of every file, all branches, inaccessible repositories, untracked files or private conversation transcripts.

## Existing traceability infrastructure

| Layer | Existing owner | Evidence / path | Next action |
|---|---|---|---|
| Conversation decisions | This register | `docs/CONVERSATION_APPROVAL_REGISTER.md` | Reconcile every accessible historic conversation and attach source references; unknown states remain unknown. |
| Markdown checklist | Existing audit | `docs/MARKDOWN_REQUIREMENTS_AUDIT.md`, `config/markdown-requirements-audit.json` | Regenerate against current main; prior 1,816 count is historical and not current. |
| Markdown gap audit | Existing tool | `tools/audit_markdown_implementation_gaps.py`, `config/buddy/markdown-implementation-gap-policy.json`, `reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md`, `.github/workflows/buddy-markdown-gap-audit.yml` | Validate current outputs, false positives/negatives and generated artifacts; do not hand-edit generated reports. |
| Structured capability compiler | Existing tool | `tools/markdown_capability_compiler.py`, `docs/MARKDOWN_TO_CAPABILITY_COMPILER.md`, `.github/workflows/markdown-capability-compiler.yml` | Keep explicit fenced-block-only compilation; link candidate IDs to tasks, tests and isolated execution evidence. |
| Requirement lifecycle | Buddy OS | `buddy_os/learning/requirement_traceability.yaml` | Extend records with source ref, approval state, repo owner, dependencies, PR, evidence and rollback. |
| Bot ownership | Canonical 65-MasterBot registry | Compiler validates owners against registry | Resolve 45/46/55/65 historic counts using registry data. |

## Media Studio requirement-to-code map

| Requirement | Canonical candidate | Existing code | Tests / workflows | Status / gap |
|---|---|---|---|---|
| Natural-language brief to scenes, shots, script and cues | Dreamcobots `media_studio` | `media_studio/services/storyboard_planner.py`; `media_studio/docs/STORYBOARD_PLANNER.md` | `media_studio/tests/test_storyboard_planner.py`; `.github/workflows/media-creator-pipeline.yml`; `.github/workflows/media-studio-tests.yml` | Planner is typed/provider-injected; its own doc says no production LLM provider is wired and it is not mounted into customer API. PARTIAL. |
| Authenticated storyboard-to-job submission | Dreamcobots Creator Studio | `buddy/server/creator_studio_api.py`; `media_studio/services/creator_pipeline.py` | `media_studio/tests/test_creator_studio_api.py`; creator-pipeline workflows | Typed job API exists; planner integration not yet wired. PARTIAL. |
| Approved voice/avatar bindings | Dreamcobots rights services | `media_studio/core/consent_policy.py`; `media_studio/core/consent_vault.py`; `buddy/media/consent.py`; `buddy/media/model_license_gate.py`; `buddy/media/provenance.py` | CAP-11 consent tests; `.github/workflows/cap11-media-studio-phase1.yml`; `.github/workflows/media-voice-studio-phase2.yml` | Trusted asset IDs only; recheck tenant, exact-file hash, purpose, expiry, revocation, commercial scope and model license. NOT AUTHORIZED from prompt text alone. |
| Final MP4 render and download | Creator Pipeline / verified renderers | `media_studio/services/creator_pipeline.py`; `media_studio/services/creator_renderers.py`; `media_studio/core/media_assembler.py`; Stage 08 director engine | Media pipeline and renderer tests; Stage 3 CI | Actual provider/model availability and end-to-end MP4 artifact retrieval need verification. UNVERIFIED E2E. |
| Ownership Certificate ZIP | Provenance / sellability boundary | `buddy/media/provenance.py`; `buddy/media/sellability_gate.py`; creator pipeline | Provenance/sellability tests and workflows | Inspected evidence does not yet establish a complete downloadable MP4 + certificate ZIP contract. Certificate must derive from actual rights, source, consent, model and artifact evidence. GAP TO VERIFY. |
| Production Media Studio UI | DreamCo-Command-Center | `artifacts/dreamco-dashboard/src/pages/studio.tsx`; `artifacts/api-server/src/routes/media.ts`; `artifacts/api-server/src/lib/mediaProviders.ts`; `lib/db/src/schema/media_jobs.ts` | Command Center UI/API CI; media route tests to inspect | Existing UI has media kind/prompt and job history; it does not yet provide full storyboard editor, trusted voice/avatar picker, or MP4 + certificate ZIP. PARTIAL. |
| Legacy/static Command Center | Dreamcobots | `command-center.html`; `command-center/app.js`; `command-center/styles.css` | `tests/command-center-page.test.mjs`; `tests/command-center-persistence-contract.test.mjs` | Static fallback is not authenticated production Media Studio. Do not create a duplicate `client/mesh_control_center.html` until its owning app is confirmed. |

## Duplicate implementations to reconcile without deleting history

| Concern | Current candidates | Consolidation rule |
|---|---|---|
| Storyboard / shot planning | `media_studio/services/storyboard_planner.py`; `stages/08_media_studio/director.py`; `stages/10_media_studio/shot_planner.py`; `stages/10_media_studio/storyboard.py` | Use typed Creator Studio planner as application contract; retain Stage 08/10 as legacy/adapters until parity tests justify retirement. |
| Rendering / orchestration | `media_studio/services/creator_pipeline.py`; `stages/08_media_studio/core/director_engine.py`; `stages/10_media_studio/render_orchestrator.py` | One durable job lifecycle and consistent rights gate per operation. |
| Voice / identity | `buddy/media/consent.py`; `media_studio/core/consent_policy.py`; `media_studio/core/consent_vault.py`; `buddy/persona/custom_persona_studio.py` | One canonical identity/consent contract; storage adapters cannot weaken tenant, subject, file hash, purpose, expiry or revocation. |
| Command Center | Dreamcobots static `command-center.html`; separate Command Center React Studio page | Production creator UI candidate is authenticated React Studio; static UI remains a separate status/navigation surface. |

## Cross-repository efficiency contract

Every specialist repository should help Buddy through shared interfaces, not its own orchestrator:

1. Versioned capability manifest: canonical owner, task types, inputs/outputs, permissions, dependencies, health and evidence.
2. Stable task contract and idempotency key; async job IDs for long-running work.
3. Structured lifecycle events and trace IDs for queued/running/blocked/failed/succeeded states.
4. Honest resource, cost, latency, quality, model/license and offline-availability reporting.
5. Shared auth, consent, provenance, logging, retries, cancellation and error contracts.
6. Local unit tests in each repo; impact-based contract/integration tests from Dreamcobots.
7. Keep secrets and model/data artifacts out of Git; use immutable evidence references.
8. Independent build/version lifecycle per repo, with Buddy as cross-repo planner and policy gate.

## Required structured requirement fields

`requirement_id`, `source_type`, `source_ref`, `decision_date`, `approval_state`, `canonical_owner`, `repository`, `capability_id`, `implementation_paths`, `task_or_issue`, `dependencies`, `test_paths`, `workflow_paths`, `pr_refs`, `evidence_refs`, `status`, `rollback`, `last_verified_at`.

## Execution order

1. Regenerate and validate Markdown inventory/gap audit on current main.
2. Reconcile accessible conversation history and existing project notes into the approval register.
3. Freeze canonical media ownership and API contract before adding planner or UI code.
4. Add a natural-language adapter over StoryboardPlanner; asset IDs come from trusted server context.
5. Extend authenticated Command Center Studio UI/API to submit storyboard-backed Creator Pipeline jobs.
6. Add verified MP4 retrieval and provenance-backed certificate ZIP.
7. Run cross-repository contract tests, then sandbox/E2E tests with synthetic identities first.
8. Verify live providers and deployment before any production-ready claim.


## Active PR dependency and overlap snapshot (2026-12-06)

This is a targeted review of PRs directly affecting Markdown governance, Buddy, Creator Studio, Command Center persistence, and model training. It is not yet a line-by-line reconciliation of every open PR returned by organization search.

| PR | Current metadata | Overlap / dependency | Reconciliation action |
|---|---|---|---|
| [#19185](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19185) | Draft; mergeable | This approval and inventory baseline | Review and merge before treating the register/snapshot as canonical. |
| [#19186](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19186) | Draft; mergeable | Adds natural-language planner facade and authenticated plan route; tests require the existing FastAPI/TestClient dependency chain | Keep separate from docs PR; verify media test dependencies and provider configuration before promotion. |
| [#19184](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19184) | Draft; mergeable | Adds FastAPI API extra, httpx development dependency, and dependency contract tests | Candidate dependency prerequisite for Creator Studio API tests; verify that the media-studio test workflow installs the declared extras. |
| [#19167](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19167) | Open; not mergeable | Overlaps #19162 in `.github/workflows/media-studio-tests.yml`, `media_studio/pyproject.toml`, and `media_studio/tests/test_creator_pipeline.py` | Consolidate with #19162; do not merge both independently. |
| [#19162](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19162) | Open; not mergeable | Same media CI files as #19167 plus separate CI-tooling repair | Split unrelated CI-tooling repair from the shared media dependency/test fix, then rebase one canonical media repair. |
| [#18975](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18975) | Draft; mergeable against feature branch | Base is `feat/cap11-consent-vault-phase1-20261201`, not main; that branch's foundation is represented by #18978 | Resolve and merge/rebase the CAP-11 base first; do not treat as mainline-ready. |
| [#18978](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18978) | Open; not mergeable | CAP-11 consent API, browser console, and media CI; overlaps media workflow and consent-vault owners | Reconcile against current main and #19167/#19162 before promotion. |
| [#19183](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19183) | Draft; mergeable | Command Center data explorer, persistence and recovery; changes Node routes and dashboard assets | Relevant to durable Command Center data, but not a substitute for the separate authenticated Media Studio API bridge. |
| [#19181](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19181) | Draft; mergeable | Overlaps #19178 in 45M recipe workflows, config, generator and training tests | Choose one canonical training recipe implementation after comparing acceptance gates; avoid merging both copies. |
| [#19178](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19178) | Draft; mergeable | Same 65-division native training workflow/config family as #19181 | Reconcile with #19181 and the unresolved shared-backbone vs independent-model decision before merge. |
| [#18993](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18993) | Draft; not mergeable | Reworks Markdown compiler and gap auditor files that already exist on main | Compare against main's compiler contract and keep only missing, tested integration changes. |

### Merge sequencing rules

1. Resolve same-file conflicts before asking the owner to merge any overlapping PRs.
2. Merge foundational dependencies before feature branches based on them; rebase dependent PRs to current main.
3. Do not merge duplicate training recipes, consent APIs, or media test workflow edits together without one canonical owner.
4. Recheck all dependent workflows after each merge; the pre-merge status of a dependent PR is not post-merge evidence.
5. PR mergeability metadata is not test evidence. At this snapshot, CI runs for #19185 and #19186 remain queued/pending; the PR review/MR issue gate has reported a `startup_failure` on #19186.


## Follow-up PR reconciliation — 2026-12-06

- [PR #19186](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19186) now contains the Buddy-facing `buddy/media/nl_script_writer.py` facade, optional original lyrics in the typed storyboard contract, authenticated `POST /api/buddy/creator/plan`, provider allowlist/paid-approval gating, and focused tests. It remains a draft; its Actions runs were queued/pending at the inspected snapshot. It is not yet mounted in a production Buddy host and does not render media.
- [PR #19184](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19184) is the focused API test dependency repair (FastAPI/httpx). Keep this dependency separate from feature logic and verify its exact-head tests before relying on the API test suite.
- [PR #19185](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19185) is the canonical approval-register and 2,149-file repository path-inventory baseline. Do not maintain parallel approval registers or duplicate inventories; merge unique reconciliation notes into this branch.
- [PR #19183](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19183) is the Command Center persistence/data-explorer draft. It does not implement the service-to-service Buddy Creator API bridge or prove backup/restore readiness.
- The actual Command Center production UI candidate is `DreamCo-Command-Center:artifacts/dreamco-dashboard/src/pages/studio.tsx`; its current API surface is `artifacts/api-server/src/routes/media.ts` and `artifacts/api-server/src/routes/biometric.ts`. The current page supports generic media prompt/jobs and a broad consent acknowledgement, while biometric enrollment is a separate self-enrollment path. Do not treat the generic checkbox or a user's own enrollment as authorization to clone a different person's voice.
- The cross-repository media integration must establish a verified server-to-server identity mapping between Command Center's authenticated `req.user.id` and Buddy's `AuthenticatedPrincipal`, reconcile the Command Center biometric enrollment ledger with CAP-11 consent grants, and recheck rights/revocation in CreatorPipeline. Do not pass client-supplied asset IDs or owner IDs as trusted identity.
- Final MP4 download and an ownership/provenance certificate ZIP remain unverified. The certificate must be a factual evidence package, not a promise of legal title or ownership transfer. It must be generated only from actual rendered artifacts, output hashes, approved model/checkpoint revisions, asset provenance, applicable consent receipts and attribution obligations.


## Inventory and planner safety review addendum — 2026-12-06

- The 2,149 path records contain **2,130 unique Git blob SHAs**: 19 repeated-content entries across 19 duplicate SHA groups. This is exact byte-identical Git blob reuse, not evidence that the corresponding files are duplicate implementations. Preserve the paths and review owners before any deduplication.
- The current Command Center media routes use authenticated user sessions, but the generic `consent: true` media checkbox is a user acknowledgement, not a subject-specific CAP-11 grant. The biometric API currently supports a user's own active enrollment and revocation; it is a separate ledger from Buddy's CAP-11 `ConsentPolicyStore`. A cross-service resolver must bind the authenticated subject, tenant, modality, exact source hash, use purpose, expiry and revocation before returning trusted asset IDs.
- Review of the #19186 planner branch identified a provider-boundary risk: the original `BuddyStoryboardProvider` labeled every prompt `data_classification="public"` and trusted any non-empty paid approval ID. PR #19203 adds mandatory injected classification, scoped paid-approval and usage-settlement contracts; it binds checks to the authenticated tenant/user and exact provider/model, rejects non-public data, requires unrevoked/unexpired approval with a positive reserved budget, and records usage after success or failure. This is a code-level fail-closed mitigation only: no production verifier/ledger is configured or proven live, so external provider calls remain unavailable until those trusted services are wired and independently tested.
- The Command Center UI/API integration should be a separate cross-repository PR after the Buddy planning route's host mount and identity/consent bridge contracts are reviewed. Do not pass a client-selected asset ID directly to Buddy or claim that a generic media checkbox authorizes another person's voice or likeness.


## Specialist repository federation and taxonomy reconciliation — 2026-12-11

- The canonical division structure is **65 stable MasterBot identities** (45 primary domain divisions plus 20 shared-platform MasterBots) and **55 separate domain-specialist model profiles**. The approved crosswalk records 45 exact-name primary mappings and 10 collaborator mappings. A collaborator mapping does not merge model identity or training lineage.
- The canonical model target is **120 independent full-weight models**, each exactly **45,038,208 measured trainable parameters**. APR-020 supersedes APR-019's 65-only, 45,000,000-parameter decision and the earlier shared-backbone/adapter proposal. Each model needs its own tokenizer, rights-cleared data lineage, private holdout, training run, checkpoint, benchmark, endpoint and release evidence.
- The connected organization inventory currently exposes 19 repositories. The 14 language/platform engineering repositories are not substitutes for the 14 dedicated Buddy specialist assistant repositories (dreamco-buddy-core, dreamco-onet-classifier, dreamco-curriculum-forge, dreamco-fcc-delta-sync, dreamco-reverse-architect, dreamco-data-foundry, dreamco-model-foundry, dreamco-division-evaluator, dreamco-edge-runner, dreamco-repo-sentinel, dreamco-ci-autofixer, dreamco-pr-auditor, dreamco-sandbox-executor, and dreamco-portal-gateway). Their absence is tracked in issue #19279.
- The specialist federation registry currently records five merged capability-manifest PRs, nine open manifest PRs, and one additional Industrial Automation implementation PR. All 14 engineering specialists remain runtime-unverified until dispatch receipts, sandbox execution and production evidence are independently verified. Media Studio remains catalogued within Dreamcobots and is not dispatchable as a standalone specialist repository.
- Mapping, manifests, and green repository CI do not establish trained weights, Buddy execution, sandbox verification, or production readiness. Keep the lifecycle evidence-gated and preserve the distinction between repository implementation and live integration.



---

# Additional source collection: platform, policy and navigation

> The following additional source files are included verbatim. Originals remain in their existing paths.

## Additional provenance

| # | Source path | Source blob SHA | Character count |
|---:|---|---|---:|
| 10 | `SYSTEM_ARCHITECTURE.md` | `f3c8a0a563028ec6221217c47e5237716574bc0e` | 7975 |
| 11 | `BUDDY.md` | `0191d815ab9f1963419f555b8f08d569f00fd05a` | 3582 |
| 12 | `AGENTS.md` | `9e6a50f7a8cbfdda2c23344015c16f58e800bc9e` | 5066 |
| 13 | `SECURITY.md` | `d40ee607325033f86130e4947e2f6130ed760bcb` | 1423 |
| 14 | `CONTRIBUTING.md` | `d45816f99799b0ea615dec7b17e816640c8ada1f` | 2969 |
| 15 | `START_HERE.md` | `6179966888ed4138f898cbaf6553835515a9dcfb` | 1287 |
| 16 | `BUDDY_NEXT_CHAT_HANDOFF.md` | `b25a2984d97421273c6a163d74b53a96b0fcef9e` | 16790 |
| 17 | `docs/README.md` | `6ddf14f9db8de459415eaeaaf4f95866d0647a59` | 10720 |
| 18 | `docs/KNOWLEDGE_BASE_HOME.md` | `c968da862ecded9c3a5a72ff9a25079c8aafac3c` | 3536 |


---

# Source 10: `SYSTEM_ARCHITECTURE.md`

> Original source blob: `f3c8a0a563028ec6221217c47e5237716574bc0e`

# DreamCo Empire OS

> **Status: historical architecture snapshot — reconciliation required.** Preserve this document for its original product and implementation context, but do not treat its bot/division/provider counts, “full autonomy” wording, named integrations, API inventory, database-table count, or deployment claims as current verified facts. This file contains multiple incompatible historical bot totals internally and predates the current evidence-first governance and the owner-approved 120-independent-model target. For current architectural boundaries, start with [ARCHITECTURE.md](ARCHITECTURE.md), [Repository Status and Testing Guide](docs/REPOSITORY_STATUS_AND_TESTING_GUIDE.md), and the [canonical 120-model fleet contract](docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md). Reconcile individual claims against current source, tests, runtime receipts, and exact commit SHAs before reusing them.


## Overview
DreamCo Empire OS is a 6-layer autonomous wealth-generation system orchestrating over 875+ AI bots across 45 divisions (including the new DreamAgents autonomous agent division). Its primary purpose is revenue generation through a SaaS model, covering a vast array of job categories, including specialized areas like crypto, payments, coding, business launch, and loan services. The system features three autonomy modes (Guided, Semi-Autonomous, Full Autonomy) and provides comprehensive bot tracking and metrics. The vision is to offer a powerful, adaptive, and revenue-focused AI ecosystem.

## User Preferences
I prefer detailed explanations.
I want iterative development.
Ask before making major changes.

## System Architecture
The system employs a modern web stack:
- **Frontend**: React, Vite, TailwindCSS, and shadcn/ui for a responsive and consistent user experience.
- **Backend**: An Express.js API server handles all business logic and data interactions.
- **Database**: PostgreSQL, specifically Neon-backed, managed with Drizzle ORM.
- **AI**: Uses Buddy Native for free planning and routing, with optional owner-configured model provider adapters.

**Core Architectural Decisions & Design Patterns:**
- **Modular Design**: The system is structured into 45 divisions, each comprising multiple specialized AI bots, allowing for scalability and clear separation of concerns.
- **Autonomy Modes**: Three distinct operational modes (Guided, Semi-Autonomous, Full Autonomy) offer flexibility in bot control and user intervention, with tier-based access.
- **Data Schemas**: A centralized `shared/schema.ts` defines 17 core database tables for managing conversations, bots, tasks, metrics, financials, system settings, platform connections, plugins, bot memory, system snapshots, and cost events.
- **API-Driven Control**: All bot and system controls, including autonomy levels and operational modes (sandbox/live/offline), are managed via a comprehensive RESTful API.
- **Revenue Architecture**: Built-in SaaS pricing tiers (Free, Pro, Enterprise, Elite) gate access to features and higher autonomy levels. A dedicated API Integration Registry supports diverse service connections.
- **Debug Intelligence System (DIS)**: A robust error handling and monitoring system with 12 error categories, an auto-fix engine, revenue leak detection, and security scanning, all presented through an 8-tab dashboard.
- **Deal Analyzer System**: Specialized calculators for real estate and car flipping, featuring KPI aggregation, scoring, and capital efficiency comparisons.
- **AI Ecosystem & Orchestration (MOE)**: A registry of 200+ AI providers, a Model Orchestration Engine for intelligent task routing based on various criteria (accuracy, speed, cost), and a marketplace for subscription tiers, skill packs, and industry verticals.
- **Global AI Learning Matrix**: A sophisticated system for tracking global AI developments, learning methods, features, and labs across multiple countries, designed to inform the evolution of the Empire OS. It also houses a vast library of division-specific, high-profit formulas.

**UI/UX Decisions:**
- A consistent `AppShell` with sidebar navigation ensures easy access to all system modules.
- Dedicated pages for Dashboard, Divisions, Bots, Autonomy, Chat (with Plan/Build/Execute/Teach mode selector), Ecosystem, Orchestration, Marketplace (with Plugins tab), Formulas, Deals, Debug, Learning Matrix, AI Leaders (Top 100 AI companies), AI Models Hub (100 models with free/paid tiers, package deals, Stripe checkout), Connections (multi-platform access + kill switch), Time Capsule (system snapshots), and Cost Tracking provide specialized views and controls.
- **Universal Tool Belt** (`shared/tool-belt.ts`): Runtime-injected system prompt enhancement giving all 857 bots entrepreneurship tools, AI safety principles, mode-specific instructions, and Top 100 AI companies context. Uses `buildEnhancedSystemPrompt()` to compose final prompts.
- **Chat Mode Selector**: Plan/Build/Execute/Teach modes shape bot behavior and suggested prompts. Mode is passed in streaming requests and injected into system prompts at runtime.
- **Bot Normalization Endpoint**: POST `/api/bots/normalize` validates and fills missing fields across all bot profiles.
- Bot cards are interactive, leading to detailed profile pages with control panels, metrics, and capabilities.
- Color-coded status indicators are used in the Deal Analyzer for quick assessment of deal viability.

## Bot Sources (1,051+ Total Bots)
- `server/seed-bots.ts` — 884 original DreamCo bots across all 45 divisions
- `server/seed-github-bots.ts` — 67 bots merged from github.com/DreamCo-Technologies/Dreamcobots (App_bots + specialty bots from bots/ directory)
- `server/seed-codelabs.ts` — 100+ coding library bots in DreamCodeLab division, one bot per major library/framework/tool
- Deduplication logic in `server/routes.ts` merges all three sources and removes slugs already present
- **Buddy Bot** (`slug: buddy-bot`, `server/seed-buddy-bot.ts`) — Elite CommandCore master coding brain. System prompt covers 500+ libraries across every language, framework, and tool in existence. All 1,051 bots are wired to route coding tasks through Buddy. Always upserted on startup so curriculum stays current.
- Every non-Buddy bot's system prompt now contains `BUDDY_BOT_PROTOCOL` (from `shared/tool-belt.ts`) instructing them to route coding tasks to Buddy Bot
- Frontend: "Call Buddy" button on every ConversationPage toolbar; "Buddy Bot" quick-switch shortcut in AppShell sidebar

## PWA (Progressive Web App)
- `client/public/manifest.json` — Full PWA manifest with shortcuts to Dashboard, Bots, Divisions, Chat
- `client/public/sw.js` — Service worker for offline caching (skips /api/ routes)
- `client/index.html` — Updated with PWA meta tags for iOS, Android, Windows, Open Graph, Twitter Card
- `client/src/main.tsx` — Registers service worker on load
- **ConnectionsPage** — New "Install App" tab with step-by-step install guides for: Android, iPhone/iPad, Windows, Mac, Smart TV (Samsung/LG/Fire TV), Gaming Consoles (Xbox/PS5/Switch), Chromebook, Roku/Apple TV/Streaming Sticks. Includes a live "Install Now" button that triggers the browser's native PWA install prompt when available.

## GitHub Integration
- GitHub OAuth integration (`connector:ccfg_github_01K4B9XD3VRVD2F99YM91YTCAF`) was proposed but dismissed by the user.
- Push through the configured repository remote and GitHub Desktop credential helper. Keep personal access tokens out of commands, URLs, logs, and committed files.

## External Dependencies
- **OpenAI GPT-4.1-mini**: Utilized for core AI functionalities and integrations.
- **PostgreSQL (Neon-backed)**: The primary database solution, offering scalable and managed data storage.
- **Drizzle ORM**: Used for interacting with the PostgreSQL database.
- **Various Third-Party APIs**: Over 200 APIs are integrated across all divisions, especially within DreamSalesPro (e.g., CRM, Lead Databases, Email, SMS, Payments).



---

# Source 11: `BUDDY.md`

> Original source blob: `0191d815ab9f1963419f555b8f08d569f00fd05a`

# BUDDY.md — DreamCo Repository Engineering Contract

## Operating principles

1. Inspect the current repository, active PRs, issues, tests, and existing implementations before proposing a new subsystem.
2. Prefer deterministic local tools, AST inspection, repository search, and existing verified adapters before optional model reasoning.
3. Treat model output as an untrusted proposal. Validate every path, patch, command, result, and claim independently.
4. Never expose credentials, tokens, private prompts, private user data, or protected reasoning to an untrusted branch, model, tool, log, or public artifact.
5. Keep personal user data private by default. Cross-user training, public contribution, and publication require separate informed opt-in and rights review.

## Repository safety

- Never edit protected workflows, release policy, identity/authentication, authorization, evidence schemas, model-fleet registries, data-rights records, migrations, or verification gates through an autonomous patch tool.
- Do not run arbitrary shell strings. Terminal execution must use argv arrays, explicit allowlists, bounded timeouts, and sanitized environments.
- Never execute code from an untrusted pull request while holding write credentials.
- Never force-push, auto-merge, delete branches, resolve semantic conflicts by choosing ours/theirs, or purge evidence artifacts automatically.
- Do not overwrite existing files through a create operation. Use reviewed, version-aware changes.
- GitHub comment-triggered requests are untrusted input and require repository, actor, issue/PR, head SHA, and permission validation.

## Evidence and readiness

- Bind every test and review result to the exact commit SHA it evaluated.
- Distinguish planned, implemented, repository-tested, sandbox-tested, integration-tested, live-verified, and production-ready.
- Missing, queued, skipped, cancelled, stale, or unavailable checks are not passes.
- A local static review is not a complete security audit; a green unit test is not production certification.
- Never claim training, mastery, runtime connectivity, commercial eligibility, or production readiness without the corresponding real evidence.
- Preserve the canonical 120 independent model identities: 65 MasterBots plus 55 distinct domain models. Do not synthesize replacement identities or count adapters as independent full-weight models.

## Coding workflow

1. Read the relevant instructions and existing code before editing.
2. Search for existing capability, schema, tests, and related PRs before creating new files.
3. Make the smallest scoped change and add meaningful regression tests.
4. Run only allowlisted, bounded local checks; record exact commands and exit codes.
5. Review the final diff and protected-path impact.
6. Open or update a PR from current main and report its exact head SHA and check state.
7. Leave merge and production release decisions to the repository owner.

## Adapter boundaries

- Reasoning providers, FIM model inference, MCP servers, and GitHub write operations are optional adapters, not implied by the presence of this contract.
- Do not use a provider until its endpoint, model, data policy, credentials, rate limits, and failure behavior are configured and tested.
- MCP server commands must come from an owner-reviewed local registry; user or issue text must never select executable paths or arbitrary server arguments.
- A completion endpoint may only claim a model is available when the checkpoint manifest, tokenizer, architecture, load, inference, and output-quality tests all pass.



---

# Source 12: `AGENTS.md`

> Original source blob: `9e6a50f7a8cbfdda2c23344015c16f58e800bc9e`

# DreamCo Agent Instructions

These instructions apply to coding agents working anywhere in this repository unless a nearer `AGENTS.md` overrides them.

## Mandatory production-readiness contract

Before any implementation or readiness claim, read `docs/PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md`. It defines the scope-specific readiness states, the HQ UI and 65-division/four-bot curriculum milestone, the shared G0–G6 ladder, CI expectations, and explicit non-claims for datasets, model weights and continuous training.

- Treat the canonical registry and approved taxonomy crosswalk as the authority. The current 55-domain-route versus 65-MasterBot-lane distinction must be reconciled by its owner; do not silently relabel or fabricate 65 division records.
- For the requested curriculum milestone, validate 65 approved division records, four canonical bot assignments per division, and goals/course Markdown for every division and bot (260 assignments total).
- Follow APR-020: 120 independent full-weight models (65 MasterBots plus 55 domain-specialist models), exactly 45,038,208 measured trainable parameters each. Domain-to-MasterBot mappings never merge model identities, weights, tokenizers, datasets, optimizer state, checkpoints, run IDs, or evaluation lineage. Never substitute a shared backbone or adapter-only model; see `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`.
- Map existing goals into G0–G6 without discarding domain outcomes: G0 orientation/prerequisites; G1 foundations; G2 guided practice; G3 independent execution; G4 integrated projects; G5 specialization/optimization; G6 mastery/teach-back/independent assessment.
- Never describe docs, curriculum, generated catalogs, mocks, plans, or green static CI as proof of real datasets, trained weights, continuous training, model mastery, live integrations, or deployed services.
- Use precise lifecycle labels: Planned, Documented, Implemented, Repository-tested, Sandbox-tested, Integration-tested, Live-verified, Production-ready. State the exact scope and evidence.

## Evidence-first debugging

1. When a GitHub Actions check is failing, inspect the Actions run/job logs and available artifacts before changing code.
2. Prefer the `Buddy Actions Test Lab` as the owner-facing manual verification entry point.
3. Reproduce the smallest relevant failure before broad edits.
4. Search for the canonical owner and related tests/config/generators before implementing a fix.
5. Fix root causes. Never make CI green by deleting tests, weakening assertions, suppressing meaningful errors, reducing safety thresholds, or silently skipping required work.
6. Add or strengthen a regression test when a genuine defect is repaired.
7. Run focused verification first, then the relevant Buddy suite, then broader repository verification when the change has wide impact.

## Canonical verification

- `npx tsx tools/run_universal_verification.ts --quick` — fast gate.
- `npx tsx tools/run_universal_verification.ts` — merge-level verification.
- `npx tsx tools/run_universal_verification.ts --full` — broad/full verification.
- `npm run test:governed` — governed application, policy, bot, UI, and Python tests.
- `npm run test:repository` — broad repository verification.
- `npm run buddy:fleet:e2e` — fleet execution-profile verification.
- `npm run buddy:site:check` — public Buddy website verification.

## Generated artifacts

Generated files are evidence derived from canonical source. If a generated file is stale, run its canonical generator and fix the source/generator when necessary. Do not hand-edit generated evidence just to satisfy a check.

## Shared fleet rule

Before adding bot-specific infrastructure, determine whether the capability belongs in shared Buddy/fleet infrastructure. Prefer one canonical reusable implementation with per-bot configuration over many copies.

## Capability truth

A configuration, Markdown plan, generated catalog, or declared capability is not proof that a runtime capability is operational. Use executable test, integration, deployment, or runtime evidence for operational claims.

## Safety, permissions, and external effects

Keep external network access, paid services, real outreach, publishing, account changes, financial actions, production writes, and destructive operations behind repository permission/approval gates. Tests should use local, synthetic, mock, staging, or provider-sandbox fixtures whenever possible.

## Agent handoff

For CI/debugging tasks, use the repository custom agent `.github/agents/buddy-debugger.agent.md` when available. Preserve the failing command, root cause, focused fix, verification evidence, and residual risk in the task/PR summary.

- Model-factory and Bootcamp changes must target 120 independently trained models: 65 MasterBots plus all 55 domain profiles, each with exactly 45,038,208 measured trainable parameters. Do not treat domain profiles as routing-only labels or merge same-name domain and MasterBot models. See `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`.



---

# Source 13: `SECURITY.md`

> Original source blob: `d40ee607325033f86130e4947e2f6130ed760bcb`

# DreamCo Security Policy

DreamCo treats security, privacy, permissions, provenance, and recoverability as release requirements.

## Report a vulnerability

Do not post exploitable details, credentials, private user data, or active secrets in a public issue.

Use GitHub's private vulnerability reporting / Security features when available for this repository. If a private reporting channel is not available, open a minimal public issue that says a security problem exists without including exploit details, secrets, or private data.

## What to include

Provide the affected file/component, the observed behavior, reproduction steps that are safe to share, likely impact, and any suggested mitigation. Remove tokens, credentials, personal data, and customer data from screenshots and logs.

## DreamCo security gates

Changes should preserve least-privilege GitHub Actions permissions, approval gates for consequential actions, secret redaction, user/tenant separation, dependency review, CodeQL/code scanning, sandbox-first external integrations, and evidence-backed repair/regression tests.

## Actions failures

Failed workflows are captured by DreamCo's Actions failure watcher and all-workflow sweep. Use **Buddy Debugger** to trace the first root cause rather than weakening checks.

## Supported branch

Security fixes target the default `main` branch unless a maintained release branch is explicitly documented.



---

# Source 14: `CONTRIBUTING.md`

> Original source blob: `d45816f99799b0ea615dec7b17e816640c8ada1f`

# Contributing to DreamCo

DreamCo should be easy to improve without knowing the whole repository.

## Before you code

Read `AGENTS.md` and `docs/PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md` first. The contract is mandatory for human contributors and coding assistants. It defines the scope-specific meaning of production readiness, the HQ UI and Bootcamp documentation/curriculum milestone, the 65-division/four-bot target, G0–G6 ladder, CI requirements, and what must not be claimed without evidence.

## The simple path

1. Describe the change in plain language.
2. Find the canonical registry, owner, schema, generator and existing tests before adding a new implementation.
3. Use **Easy Updater** or make the smallest focused change yourself.
4. Reuse the canonical shared owner instead of duplicating systems.
5. Run the focused test.
6. Run `npm run easy:check` for normal changes, `npm run easy:fleet` for bot/division changes, or `npm run easy:resources` for resource/scout changes.
7. Open a pull request when review is appropriate.
8. Do not merge while required checks are red, skipped, cancelled or pending.

## Rules

- Do not weaken or delete meaningful tests to make CI green.
- Do not call a configuration or catalog entry a working runtime capability without executable evidence.
- Do not call curriculum documentation readiness proof of real datasets, trained model weights, continuous training, model mastery, live integrations or deployment.
- For curriculum work, preserve the canonical 55-domain-route/65-MasterBot-lane distinction until the registry owner approves a reconciled taxonomy; never invent or duplicate IDs.
- Map existing goals to the shared G0–G6 ladder without losing division-specific learning outcomes.
- Model-foundry changes must implement APR-020: 120 independent, fully trainable models (65 MasterBots plus 55 domain profiles), each with exactly 45,038,208 measured parameters. Shared infrastructure is allowed; shared trainable weights, optimizer state, checkpoints, or adapter-only substitutes are not. See `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`.
- Keep consequential external actions behind approval gates.
- Prefer shared infrastructure improvements over copying the same fix into many bots.
- Add regression coverage when fixing a real bug.
- Keep generated files generated; fix their canonical source or generator.
- Report exact commit SHA, tests, CI evidence, skipped checks and remaining blockers in every PR.

## If Actions fails

Open the failed run, inspect its logs/artifacts, then use **Agents → Buddy Debugger**. Give it the run URL and ask it to fix the first root cause and rerun the affected suite.

- Model-foundry changes must implement 120 independent, fully trainable models: 65 MasterBots plus 55 domain profiles, each with exactly 45,038,208 measured parameters. Shared training infrastructure is allowed; shared trainable weights and adapter-only substitutes are not.



---

# Source 15: `START_HERE.md`

> Original source blob: `6179966888ed4138f898cbaf6553835515a9dcfb`

# Start here

[What the repository has and what needs setup](docs/REPOSITORY_OWNER_GUIDE.md) · [All website pages](https://dreamco-technologies.github.io/Dreamcobots/repository-guide.html)

**Buddy is the easy way to use this GitHub project.**

You can talk in normal words. Buddy translates.

## Go next

1. [Easy words](buddy/easy_github/WORDS.md) — issue, pull request, CI → ticket, change request, robot check
2. [Say this](buddy/easy_github/SAY_THIS.md) — copy-paste sentences
3. [Map](buddy/easy_github/MAP.md) — rooms of the house
4. [Easy GitHub tool](buddy/easy_github/buddy_easy_github.py)

```bash
python3 buddy/easy_github/buddy_easy_github.py say "what's broken"
```

## What this project is

DreamCo is a large helper-bot project. There is a long official list of specialists (`App_bots/`) and a website. A name on the list is **not** the same as "this helper is fully live." Buddy will tell you the difference when you ask.

## What we already built in recent work

- Intelligent ticket cleaner (noisy robot tickets)
- Bot production-profile completeness tool
- Big lists: what Grok can do + suggestions
- Reasoning techniques + learning strategies catalogs
- This Easy GitHub layer

Details: [reports/GROK_CHAT_SESSION_SNAPSHOT.md](reports/GROK_CHAT_SESSION_SNAPSHOT.md)



---

# Source 16: `BUDDY_NEXT_CHAT_HANDOFF.md`

> Original source blob: `b25a2984d97421273c6a163d74b53a96b0fcef9e`

# DreamCo / Buddy — Next Chat Handoff

Purpose: Resume this exact engineering session without repeating broad discovery. Read this file first, then BUDDY_ENGINEERING_INDEX.md. GitHub's current branch, PR, and checks are authoritative if they differ from this snapshot.

## Canonical project identity

- Organization: DreamCo-Technologies
- Central source of truth: DreamCo-Technologies/Dreamcobots
- Active follow-up implementation branch: fix/daily-distillation-import-paths-20261216
- Active follow-up pull request: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19571
- Related issue / legal and security gates: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19472
- Merged daily distillation evidence PR: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19470
- Portfolio closure ledger: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19454

Live GitHub refresh on 2026-12-16 supersedes the earlier snapshot: PR #19473 is closed and merged (head 94877b7fb789944208684e62b0d807774e4210df; merge commit 7e42842dd086f71c0847316a18523fe9570944a6). PR #19470 is also merged. Do not try to convert PR #19473 back to draft or treat it as an active PR. The current main head was 9c1edaef7551d3257d1e13006f20570114b9381c at refresh time. The follow-up import-path/dependency-gating repair is in draft PR #19571 on branch fix/daily-distillation-import-paths-20261216. Fetch its live head SHA and exact-head checks before any status claim; updating this handoff advances that branch, so do not freeze its SHA here. The daily distillation run 49819696197 failed on main head 5ee7e94db4f3cccbc8e3d40f594a94963bbbb0ff because direct script execution could not import the repository packages; details and the follow-up fix are tracked in #19571. The latest main push workflows observed at refresh were successful, but they do not replace the failed scheduled daily workflow or the exact-head checks for #19571.

## Canonical architecture — preserve exactly

- 120 independent training targets total.
- 65 independent fully trainable MasterBot model records.
- 55 separate domain-model records; do not merge/collapse these into the 65.
- Every target has its own identity, curriculum, data lineage, artifacts, training/evaluation receipts, checkpoint, holdout, and mastery state.
- Full-weight target: exactly 45,038,208 parameters per model.
- Four daily measurement streams remain separate: study/learning, coding exercise, actual full-weight update, and image distillation.
- Preserve 65 divisions plus 55 separate domain targets and the approved mapping/crosswalk.
- Mastery levels G0–G6. Mastery requires repeated independently verified passes, unseen transfer, regression and safety passes, and fresh evidence.
- No private customer/tenant data enters shared model training without explicit scoped opt-in. Rights, licensing, privacy, and provenance gates remain fail-closed.

## What this session added or corrected

The changes described in this section were merged through PR #19473; the follow-up daily-workflow repair is tracked separately in PR #19571.

### Creator rights, KMS, portability, commerce and provenance

- Tightened production provenance signing so a local-test signer cannot be used unless BUDDY_SIGNING_MODE=local_test; added explicit test configuration.
- Added a callback KMS/HSM signer adapter for deployment-supplied signing and verification operations, suitable for GCP KMS/HSM integration.
- Added callback KMS/HSM contract coverage.
- Fixed commercial identity verification so it uses the already-fetched account record rather than invoking the identity provider twice.
- Added explicit tests that creator onboarding and commercial licensing remain blocked when their release flags are disabled.
- Registered the Spotify OAuth adapter in provider-directory contract coverage.
- Extended the canonical Buddy telemetry evidence ledger with signed media provenance receipt persistence and creator-scoped retrieval. Receipts are signature-verified, SHA-256 fingerprinted, replay conflicts rejected, and do not masquerade as the four-domain production certification evidence.
- Updated the media provenance emitter and tests to use the canonical evidence-ledger receipt contract.
- Added authenticated Creator Studio router tests and configured Media Studio CI to install its API dependencies.

### Daily Bootcamp learning and grading queue

New files:
- buddy/bootcamp/daily_learning_cycle.py
- tests/test_buddy_daily_learning_cycle.py

The daily cycle builder combines the live portfolio inventory with the 120-target daily package catalog. It prepares:
- Six work items for each of 120 models: study/teach-back, coding exercise, full-weight training request, image-distillation exercise, benchmark/transfer challenge, and independent grade/remediation.
- Five work items for every accessible repository: architecture/contract review, safe test attempt, failure diagnosis, teach-back, and independent grade.
- Rubrics with a minimum score of 85/100, critical-failure stops, and mastery requirements for three independent passes, unseen transfer, regression, safety, and fresh evidence.
- A distinct full-weight training request for every target. These are blocked pending per-target rights, dataset/holdout, base-license, signed-ticket, compute, and protected-worker approvals; they require evidence of 45,038,208 trainable parameters, optimizer steps, actual weight-tensor delta, checkpoint reload, and independent evaluation.
- Explicit inaccessible-repository blockers and execution truth boundaries.

Integrated into .github/workflows/buddy-trusted-daily-distillation.yml; the workflow compiles the cycle builder, generates the queue and Markdown report after portfolio scan and 120-package generation, uploads the outputs, and requires cycle generation in the final fail-closed daily gate. Added the new contract test to the hourly continuous-learning workflow.

Critical limitation: this creates a durable daily task queue; it does not itself execute repository code, launch model training, grade live attempts, update weights, or award mastery. The queue reports zero attempts, zero grades, and zero mastery until signed receipts arrive from the authorized isolated FleetExecutor / training runtime.

## Existing daily and hourly operating infrastructure

Read:
1. BUDDY_ENGINEERING_INDEX.md
2. docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md
3. buddy/learning/continuous_learning_policy.md
4. buddy/learning/daily_distillation_measurements.py
5. buddy/bootcamp/daily_package_builder.py
6. buddy/bootcamp/daily_learning_cycle.py
7. buddy/bootcamp/live_learning_bridge.py
8. buddy/bootcamp/task_learning_router.py
9. tools/dreamco_portfolio_scan.py
10. tools/dreamco_portfolio_source_scan.py
11. tools/dreamco_division_mastery_orchestrator.py
12. tools/render_buddy_training_readiness.py

Workflows:
- .github/workflows/buddy-trusted-daily-distillation.yml — daily at 03:17 UTC; inventories accessible repositories, scans sources, prepares Bootcamp intake, validates the 120 targets, builds 120 packages / 1,200 exercises / 120 learning-map SVGs, produces training-readiness and daily learning-cycle reports, and preserves artifacts. It fails closed on incomplete required stages.
- .github/workflows/continuous-learning-runner.yml — hourly at minute 17; validates the learning controller, registered runner, four-stream measurement contract, tests, and evidence schemas. It does not currently perform continuous model-weight training.

## Release and safety gates — do not weaken

Keep both flags false:
- PUBLIC_CREATOR_ONBOARDING=false
- COMMERCIAL_LICENSING_ENABLED=false

PR #19473 has already merged; that merge does not satisfy the release gates and does not authorize enabling either flag. Do not enable public onboarding or commercial sales until issue #19472's exact-head required CI, KMS/identity and vault rotation drills, payment dispute/refund webhook verification, legal review, biometric consent and publicity rights, and security approval are independently recorded.

Do not merge, deploy, change credentials, enable paid compute, or mutate production based solely on a green-looking PR label. Preserve the existing deployment-isolation safety hold until review-branch pushes are proven unable to trigger production deployments.

## Immediate next actions — perform in this order

1. Fetch PR #19571 current metadata, exact head/base SHAs, changed filenames, reviews, review threads, and all checks for its current exact head. Keep it draft until the exact-head test and safety evidence is complete.
2. Run the daily workflow import-path regression test and Bootcamp cycle tests on the exact PR #19571 head. Inspect failures; do not assume YAML or Python changes passed.
3. Validate workflow YAML syntax, shell continuation lines, job permissions, artifact paths, step outcome handling, and schedule behavior. Confirm the daily learning-cycle step is included in both the report and fail-closed condition.
4. Run the daily package builder plus cycle builder against a representative complete 120-model registry and portfolio fixture. Verify exactly 720 model tasks (six per target) plus five tasks per accessible repository, deterministic task IDs, 120 unique target identities, and zero false attempts/grades/mastery.
5. Audit the whole PR for API/schema compatibility, imports, SQLite migrations, signing canonicalization, receipt idempotency, KMS key identity, transaction atomicity, refund-webhook idempotency, and route authentication/tenant ownership. Specifically verify that the creator router is actually mounted by the existing production app and that the correct auth principal is used.
6. Confirm official provider adapters use documented OAuth/data-export flows only; no scraping or cross-tenant data access.
7. Reconcile findings with issue #19472 and existing PR #19473; prefer fixing this branch over opening duplicate PRs.
8. Check whether a real, authorized FleetExecutor is available. If not, explicitly record the missing binding and design the smallest secure integration: signed per-task ticket, repository-pinned source revision, isolated disposable sandbox, allowlisted tools, CPU/memory/time/network limits, no production credentials, artifact hashes, test output, grader identity, provenance receipt, and cleanup.
9. Complete per-target training runtime integration for all 120 targets, including rights-cleared datasets, separate private holdouts, exact full-weight model configuration, GPU worker authorization, checkpoint save/reload, loss/metric evidence, and independent evaluation. Never substitute package generation or LoRA-only training for the full-weight-update measurement.
10. Only after exact-head checks and independent evidence are green should reviewers consider moving PR #19473 out of draft. Preserve the merge/deploy safety hold until production isolation is proven.

## Efficient continuation rules

- Do not repeat a broad repository search before reading the engineering index and current PR artifacts.
- Discover the live repository inventory each run; never hardcode a repository count.
- Use exact current SHA values for every check and claim.
- Reuse existing registries, evidence ledger, continuous-learning controller, FleetExecutor, scanners, task router, and daily workflows; do not create parallel duplicate systems.
- Every finding needs repository, source path/line or issue/run/PR, exact SHA where applicable, evidence, severity, category, and next action.
- Distinguish queued, attempted, passed, failed, blocked, graded, mastered, sandbox-verified, integration-tested, live-verified, and production-ready.
- Preserve partial artifacts on failure, but fail the overall gate closed.
- Continue creating lessons, exercises, benchmarks, remediation tasks, and teach-back rubrics. Only the authorized runtime can record actual attempts and model training.


## Owner's security review — mandatory design constraints

The owner posted a detailed security/integration review on PR #19473. Treat it as binding. The supplied broad sample implementation must not be pasted as-is or described as production-ready.

1. Do not create parallel rights, vault, or commerce databases. Reuse injected canonical ConsentPolicyStore / Dream Brain / portable vault / Money OS stores and authenticated tenant context.
2. KMS callback support is an interface bridge, not a complete AWS/GCP/HSM production integration. Production must require asymmetric KMS/HSM signing and independent verification, persist and verify key ID/version, algorithm, signing context, rotation/revocation state, and fail closed if production signer/verifier is absent. Local HMAC is test-only.
3. Identity cache must never manufacture liveness or KYC. Obtain separately verified, fresh, active claims bound to the authenticated session. Do not infer liveness from one identity_verified bit.
4. License acceptance/use must re-check exact asset hash/version, owner/grantee, purpose, channel, territory, expiry, transformations, attribution, sublicensing, synthetic disclosure, status, and signature. Acceptance must bind the exact terms shown to the grantee. Asset self-use still requires a rights/provenance decision.
5. Feature flags must guard every commercial path: offers, purchases, creator onboarding, monetized publishing, payouts, renewals, and provider callbacks.
6. No simulated processor IDs in production. Production must fail closed without the canonical gateway, signed webhooks, idempotency, double-entry reconciliation, tax/fee handling, and payout-recipient verification.
7. Refund/chargeback transitions must be atomic and idempotent using durable webhook inbox/outbox and unique processor event IDs. Freeze payouts before settlement; reconcile processor state; do not double-refund or revoke a license merely because a refund was requested.
8. Vault encryption must use the existing portable-vault key abstraction, authenticated owner/source/item/version metadata as AAD, per-item nonces, key versioning, rotation/recovery, and verified manifests. Caller-supplied owner IDs are not authorization.
9. FastAPI routes must derive actor and tenant from authenticated session middleware, not client-supplied requester/owner/grantee IDs. Enforce object-level access and cross-tenant/replay tests. A renderer result is not a published post until durable feed persistence and moderation/disclosure checks succeed.
10. Evidence receipts must bind exact commit, job, artifact hash, renderer/model identity, rights decision IDs, and runtime measurements. Use the canonical ledger adapter and approved signature verifier; SHA-256 is integrity, not a signature.
11. Existing PR scope already includes authorized source registration/export intake, opt-in workflow observations, asset-specific two-party consent, rights-gated creator-post primitives, and revenue split math. Do not duplicate them with parallel classes/tables.
12. Keep PUBLIC_CREATOR_ONBOARDING=false and COMMERCIAL_LICENSING_ENABLED=false. PR #19473 is already merged; keep issue #19472 open and treat all outstanding canonical-store, authenticated route mounting, KMS, payment/webhook, privacy, legal, and security requirements as release blockers for any future public launch.

Automated CodeRabbit comments about unused imports and ellipsis-only Protocol declarations were reviewed. Unused imports were removed and Protocol declarations were made explicit. Older review threads are now outdated; re-fetch current review threads rather than assuming all review comments are resolved.

A Cloudflare bot posted a production-labeled deployment notice for commit af8002f8 while the PR discussion was active; that commit was not the PR head and its relationship to this branch was not established in the available evidence. The owner's existing deployment-isolation hold remains binding: verify branch-to-production isolation before any future action that could trigger deployment.

## Daily ChatGPT teaching automation

The existing enabled automation "Daily DreamCo Distillation & Repair" was updated in place (no duplicate automation created). It remains daily in America/Chicago, with next scheduled run reported as 2026-12-15 09:00 local. It now explicitly directs ChatGPT to read this handoff/index first, teach and author daily lessons for all 120 targets, prepare per-repository learning/test/teach-back/grade tasks, prepare full-weight training requests only behind authorization, grade supplied artifacts with rubric-based feedback, create remediation work, maintain four independent measurement streams, and update the handoff/index. This is a daily teacher/engineering session, not a claim of an always-running model-training worker. The repository's separate hourly workflow remains the hourly CI/evidence checkpoint.



---

# Source 17: `docs/README.md`

> Original source blob: `6ddf14f9db8de459415eaeaaf4f95866d0647a59`

# DreamCo / Buddy Documentation Index

This is the human entry point for the repository's Markdown documentation. It complements the full path inventory, existing status catalogs, Markdown requirements audit, and implementation-gap tooling. It does not replace any of them.

## Start here

- [Consolidated Source Compendium](CONSOLIDATED_SOURCE_COMPENDIUM.md) — nine complete source documents combined verbatim with SHA provenance; originals retained.
## Knowledge base navigation (new canonical entry points)

- [Knowledge Base Home](KNOWLEDGE_BASE_HOME.md) — role-based navigation.
- [Consolidated Knowledge Handbook](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md) — subject-level synthesis; originals remain authoritative.
- [Complete Markdown/MDX Index](KNOWLEDGE_BASE_INDEX.md) — every indexed source path with direct links.
- [Machine-readable manifest](knowledge-base/manifest.json) — structured metadata for Buddy and search indexing.


1. [Buddy Engineering Index](../BUDDY_ENGINEERING_INDEX.md) — current engineering source map and continuation rules.
2. [Repository Owner Guide](REPOSITORY_OWNER_GUIDE.md) — what exists, where it lives, and what is not yet established.
3. [Documentation organization policy](NOTES_ORGANIZATION.md) — canonical documents, plans, implementation guides, generated reports, historical notes, and archive-candidate rules.
4. [Repository documentation status standard](REPOSITORY_DOCUMENTATION_STATUS_STANDARD.md) — conservative document status definitions.
5. [Complete Markdown path catalog](MARKDOWN_DOCUMENTATION_CATALOG.md) — path, original blob SHA, size, and baseline status for every Markdown file at its recorded source tree.
6. [Markdown preservation and status rules](MARKDOWN_PRESERVATION_AND_STATUS_RULES.md) — non-destructive change and evidence rules.

## Existing documentation quality and traceability system

These are existing repository systems. Extend them instead of creating parallel registries.

| Need | Canonical owner | Purpose |
|---|---|---|
| Full tracked-file inventory | Repository browser / generated repository map | All tracked paths, not just Markdown |
| Per-document review checklist | [Markdown requirements audit](MARKDOWN_REQUIREMENTS_AUDIT.md) and `config/markdown-requirements-audit.json` | Read, extract requirements, trace implementation, verify tests/pages/links/conflicts, owner review |
| Current status catalog | `tools/build_documentation_catalog.py` | Four conservative states: `plan`, `needs_work`, `tested`, `needs_testing` |
| Status evidence verification | `tools/verify_documentation_evidence.py` and `config/documentation-status-overrides.json` | Exact commit, successful Actions run, and unchanged tracked test paths required for `tested` |
| Markdown-to-code gap audit | `tools/audit_markdown_implementation_gaps.py` | Identify references and implementation gaps; generated outputs are not hand-edited |
| Structured capability compiler | [Markdown-to-Capability Compiler](MARKDOWN_TO_CAPABILITY_COMPILER.md) | Compile only explicit structured capability blocks into reviewable candidate bundles |
| Requirement-to-code map | [Markdown-to-code traceability inventory](MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md) | Link requirement sources, code owners, tests, workflows, and known gaps |
| Organization and consolidation policy | [Notes organization](NOTES_ORGANIZATION.md) | Prevent competing sources of truth and preserve provenance |

## Run the existing checks

Run from the repository root with Python 3.13 where the workflow specifies it:

```bash
# Rebuild both generated documentation status snapshots.
python3 tools/build_documentation_catalog.py

# Confirm the committed snapshots match the current tracked tree.
python3 tools/build_documentation_catalog.py --check

# Run the focused documentation catalog and evidence tests.
python3 -m unittest tests.test_documentation_catalog tests.test_documentation_evidence

# Verify the registered successful GitHub Actions evidence.
python3 tools/verify_documentation_evidence.py

# Rebuild/check the Markdown-to-code implementation-gap outputs.
python3 tools/audit_markdown_implementation_gaps.py --write
python3 tools/audit_markdown_implementation_gaps.py --check
```

The existing `.github/workflows/documentation-catalog.yml` and `.github/workflows/buddy-markdown-gap-audit.yml` run related checks in CI. Inspect the exact workflow run and head SHA before reporting a pass. A local command being available or a workflow file existing is not a passing run.

## Repository Markdown inventory

The non-truncated source tree recorded by [the Markdown catalog](MARKDOWN_DOCUMENTATION_CATALOG.md) contained **2,004 tracked Markdown files** at source commit `e12c264373db2556657d5a24e0b2288d1a963a18`. The inventory is grouped by these existing top-level locations:

| Existing location | Files | Main role |
|---|---:|---|
| `bots/` | 1,120 | Specialist bot profiles and role descriptions |
| `docs/` | 536 | Architecture, engineering, operations, governance, product and learning documentation |
| `study_packs/` | 78 | Structured curricula, lessons, drills and evaluation material |
| `reports/` | 70 | Audits, status snapshots, evidence and generated reports |
| `buddy/` | 38 | Buddy runtime, bootcamp, learning, autonomy and specialist subsystems |
| `original-bots/` | 21 | Original/legacy bot definitions and system material |
| `.github/` | 21 | Agent instructions, issue/PR templates and workflow-adjacent guidance |
| `data/` | 18 | Knowledge, training and dataset documentation |
| `masterbots/` | 16 | MasterBot division documentation |
| `.agents/` | 11 | Agent memory/context notes |
| `media_studio/` | 8 | Media Studio and creator workflows |
| `stages/` | 6 | Stage-oriented system documentation |
| `money_os/` | 6 | Money OS documentation |
| `benchmarks/` | 6 | Benchmark descriptions and evaluation material |
| Other existing locations | 49 | Root guides, policies, evidence, integrations, schemas and smaller subsystems |

The category table is a snapshot, not a permanent count. The full catalog is the exact path-level reference. The current branch contains the catalog and preservation policy additions; it does not physically relocate any existing document.

## Existing subcategories inside `docs/`

The repository already has meaningful subject folders. Keep documents in their existing source locations unless a reviewed migration proves that moving them is safe.

- `docs/architecture/` — system and runtime architecture
- `docs/engineering/` — engineering execution, repair, CI and operating standards
- `docs/bootcamp/`, `docs/training-methodology/`, `docs/training/`, `docs/learning/` — curriculum, training and mastery
- `docs/benchmarks/`, `docs/capabilities/` — evaluation and capability definitions
- `docs/governance/`, `docs/security/`, `docs/adr/` — policy, safety, security and architecture decisions
- `docs/audits/`, `docs/production/` — audits and production-readiness evidence
- `docs/product/`, `docs/real_estate/`, `docs/dreamco-lite/` — product and domain documentation
- `docs/books/`, `docs/institute/`, `docs/k12/`, `docs/hf/` — learning resources and institute material
- `docs/system/`, `docs/public_development/` — platform and public-development documentation

## Document classes

Use the classification rules in [NOTES_ORGANIZATION.md](NOTES_ORGANIZATION.md):

- **Canonical** — current approved source of truth for a subject.
- **Active plan** — approved future work, not proof of delivery.
- **Implementation guide** — instructions tied to a canonical system.
- **Generated report** — machine-produced evidence with a generation date and source revision.
- **Historical note** — retained context or a prior snapshot; not current guidance by default.
- **Archive candidate** — considered for archival only after requirements, links, provenance and owner review.

The automated status catalog's `plan`, `needs_work`, `tested`, and `needs_testing` values are a separate triage axis. A document class is not an implementation status.

## Non-negotiable truth and preservation rules

- Do not delete, rename, move, or merge original Markdown files during inventory and first-pass organization.
- Never remove a unique requirement because another document looks similar.
- Keep conflicting and historical statements discoverable; reconcile them with evidence and owner decisions.
- Do not label a feature implemented because a plan, bot profile, UI control, workflow, mock, checklist, or generated artifact exists.
- A verified implementation claim must link the requirement to current source, relevant passing tests, runtime evidence where applicable, and the exact tested commit SHA.
- Generated reports must be regenerated through their owning tools, not hand-edited.
- Update inventories and run link checks after any approved rename or move.
- Preserve exact training and model fleet boundaries, including separate model identities and separate evidence streams; documentation cleanup must not rewrite system contracts.

## Known reconciliation work

- [`ARCHITECTURE.md`](../ARCHITECTURE.md) is the current concise repository architecture overview and links to the [canonical 120-model fleet contract](architecture/CANONICAL_120_MODEL_FLEET_45038208.md). [`SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md) is retained with an explicit historical-snapshot warning because its bot totals, autonomy wording, integrations and stack claims need source-backed reconciliation. Neither document is deleted or silently substituted for the other. See the [architecture reconciliation register](ARCHITECTURE_RECONCILIATION.md) for the claim-by-claim evidence needed before publishing a unified current-state architecture.
- The Markdown requirements audit and older JSON snapshot contain an earlier 1,816-file baseline. Treat that number as historical until the owning validator regenerates its outputs against the current tree.
- The December 6 multi-repository traceability inventory is a dated snapshot. Refresh its counts before using it as a current repository inventory.
- The 2,004-entry catalog is a path-level snapshot. It does not mean all files have been read, all requirements extracted, all links checked, or all implementation claims verified.

## Completion definition

Documentation organization is ready for owner review when the inventory reconciles to the target branch; all original paths and unique requirements are preserved; navigation resolves; duplicate/conflict decisions are recorded; generated catalogs pass their owning validators; and each implementation assertion has source/test/evidence provenance. Until then, report the remaining audit scope rather than a blanket “documentation complete” claim.



---

# Source 18: `docs/KNOWLEDGE_BASE_HOME.md`

> Original source blob: `c968da862ecded9c3a5a72ff9a25079c8aafac3c`

# DreamCo Knowledge Base — Start Here

**Purpose:** one reliable front door for people, Buddy, coding agents, Google indexing and data-science research.

## Start by role

| Audience | Start here | Then use |
|---|---|---|
| Owner / operator | [Repository owner guide](REPOSITORY_OWNER_GUIDE.md) | [Consolidated handbook](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md) |
| Buddy / coding agents | [Buddy engineering index](../BUDDY_ENGINEERING_INDEX.md) | [Machine-readable manifest](knowledge-base/manifest.json), [full path index](KNOWLEDGE_BASE_INDEX.md) |
| Google / search crawlers | [Full category index](KNOWLEDGE_BASE_INDEX.md) | [Documentation index](README.md), [repository README](../README.md) |
| Data scientists / evaluators | [Data-science and evidence section](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#5-data-science-datasets-metrics-and-evidence) | [Benchmarks](../benchmarks/), [evaluation](../eval/), [evidence](../evidence/), [reports](../reports/) |
| Engineers | [Engineering contracts](../AGENTS.md) | [Architecture](../ARCHITECTURE.md), [tests and verification guidance](README.md#run-the-existing-checks) |
| Trainers / curriculum authors | [120-model fleet contract](architecture/CANONICAL_120_MODEL_FLEET_45038208.md) | [Study packs](../study_packs/), [training docs](training/), [Buddy Bootcamp](../buddy/bootcamp/) |

## Subject categories

- [Architecture and platform design](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#1-system-identity-and-architecture)
- [Engineering and repository operations](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#2-engineering-repository-operations-and-agent-behavior)
- [Buddy runtime, agents and bots](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#3-buddy-runtime-orchestration-and-specialist-fleet)
- [Models, training and curriculum](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#4-model-fleet-training-curriculum-and-learning-science)
- [Data science, datasets and metrics](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#5-data-science-datasets-metrics-and-evidence)
- [Security, governance and rights](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#6-security-governance-privacy-licensing-and-provenance)
- [Products, revenue and payments](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md#7-product-revenue-payments-and-domain-systems)
- [Full 2,011-file path index](KNOWLEDGE_BASE_INDEX.md)

## Search and retrieval rules

1. Search the exact topic and synonyms in the category index and manifest.
2. Use repository-relative paths as stable IDs; do not rely on ambiguous filenames.
3. Fetch the original document before extracting requirements or making changes.
4. Follow canonical links and record source SHA, heading and retrieval date.
5. Keep plans, historical notes, generated reports and implementation evidence in separate classes.
6. Preserve original documents during consolidation; only an owner-reviewed migration can retire an original.

## Knowledge quality contract

Every consolidated claim should be traceable to source paths. Every metric should state definition, unit, numerator, denominator, time window, source and missing-data policy. Every implementation status should be supported by exact-revision tests or runtime receipts. Unknown, stale, conflicting and unverified values must remain explicit.

## Canonical navigation tools

- [Consolidated knowledge handbook](CONSOLIDATED_KNOWLEDGE_HANDBOOK.md)
- [Complete category index](KNOWLEDGE_BASE_INDEX.md)
- [Machine-readable manifest](knowledge-base/manifest.json)
- [Existing documentation index](README.md)
- [Documentation preservation policy](MARKDOWN_PRESERVATION_AND_STATUS_RULES.md)

