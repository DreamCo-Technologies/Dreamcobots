# DreamCo / Buddy Engineering Index

**Purpose:** Canonical entry point for ChatGPT, Google, developers, reviewers, and future Buddy agents helping with DreamCo. Read this before proposing code changes. Repository source files and exact commit history remain authoritative.


## Documentation discovery and retrieval

- Human/category landing page: `docs/knowledge/README.md`.
- Data-science quality contract: `docs/DATA_SCIENCE_PRODUCTION_CONTRACT.md`.
- Deterministic observation-quality implementation: `buddy/world/data_quality.py` with offline tests in `tests/test_buddy_world_data_quality.py`.
- General Data Science specialist: [DreamCo-Technologies/dreamco-data-science](https://github.com/DreamCo-Technologies/dreamco-data-science); central agent profile `bots/data-scientist.md`; specialist adapter review [PR #9](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/9). Keep observation-level world quality and general dataset profiling as separate owners.
- Complete tracked Markdown category index: `docs/MARKDOWN_CATEGORY_INDEX.md`.
- Machine-readable path/title/category catalog: `docs/KNOWLEDGE_CATALOG.json`.
- Buddy/DreamSearch Markdown records: `config/generated/markdown_documentation_search.json`.
- Search UI: `website/search.html` (Documentation filter).
- Generator: `tools/generate_dreamco_search_index.ts`; run `npm run buddy:search` to verify generated search artifacts.
- Search records point to original source files and are explicitly documentation-only, not implementation evidence.

## Current source of truth

- Central repository: DreamCo-Technologies/Dreamcobots
- Organization: DreamCo-Technologies
- Canonical training population: 120 independent targets = 65 MasterBots + 55 separate domain models.
- Family-specific full-weight targets: 65 independent MasterBots target 54,342,144 formula parameters under APR-021; 55 independent Domain Models retain the separately registered 45,038,208 target pending separate topology approval. Both require independently measured tensor counts and per-target training approval.
- Daily Bootcamp output target: 120 packages, 10 new exercises per package, 1,200 exercises, G0–G6, 120 SVG learning maps.
- Daily workflow: .github/workflows/buddy-trusted-daily-distillation.yml
- [Daily run history and generated package/report artifacts](https://github.com/DreamCo-Technologies/Dreamcobots/actions/workflows/buddy-trusted-daily-distillation.yml)
- Existing continuous learning workflow: .github/workflows/continuous-learning-runner.yml (preserve it; daily pipeline extends it, never replaces it).

## Seven-volume knowledge map

Start with [the seven-volume knowledge hub](docs/volumes/README.md). Use the dedicated architecture, Buddy/runtime, training, data science, governance, product/revenue, and historical-evidence volumes for subject navigation. Each volume points back to original source paths and records unresolved duplicates/conflicts; source code, registries, tests, exact SHAs, and runtime receipts remain authoritative.

## Read these first

- Repository status, testing and sandbox lifecycle: [docs/REPOSITORY_STATUS_AND_TESTING_GUIDE.md](docs/REPOSITORY_STATUS_AND_TESTING_GUIDE.md)

1. Next-chat handoff and exact continuation order: BUDDY_NEXT_CHAT_HANDOFF.md
2. This engineering index: BUDDY_ENGINEERING_INDEX.md

| Area | Canonical files |
|---|---|
| Daily operating model | docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md |
| Daily distillation policy | buddy/learning/continuous_learning_policy.md |
| Four independent measurement contract | config/buddy-daily-distillation-measurement-contract.json |
| Signed event verifier and 120-target rollup | buddy/learning/daily_distillation_measurements.py |
| Event inbox | buddy/learning/daily_distillation_events.json |
| 65 + 55 model registries | config/model-fleet-120-registry.json, config/domain-55-training-registry.json |
| Legacy 45,038,208-parameter proposal (noncanonical fixture; training blocked) | docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md, config/model-architecture-decision.json |
| APR-021 approved MasterBot topology and separate Domain Model architecture boundary | docs/architecture/CANONICAL_120_MODEL_FLEET_FAMILY_ARCHITECTURES.md, config/model-architecture-decision.json, tests/test_masterbot_architecture_contract.py |
| Bootcamp task router | buddy/bootcamp/task_learning_router.py |
| Canonical MasterBot missions | config/masterbot-65-mission-contracts.json |
| Domain learning paths and crosswalk | config/buddy-division-masterbot-learning-paths.json, config/generated/masterbot-55-domain-crosswalk.json |
| Bootcamp training-unit schema | config/buddy-bootcamp-curriculum-v1.json |
| Bootcamp execution bridge | buddy/bootcamp/live_learning_bridge.py |
| Daily 120-package builder | buddy/bootcamp/daily_package_builder.py |
| Daily per-repository + 120-model lesson/coding/image/benchmark/grading queue | buddy/bootcamp/daily_learning_cycle.py |
| Daily cycle contract tests | tests/test_buddy_daily_learning_cycle.py |
| 120-target training readiness plan | tools/dreamco_division_mastery_orchestrator.py, tools/render_buddy_training_readiness.py |
| Mastery progress schema/state | buddy/bootcamp/mastery_progress.json |
| Complaint intake, private owner-scoped API, and deduplicated operations queue | server/buddy-complaints.ts, server/routes.ts, tools/buddy_complaint_intake.py, .github/workflows/buddy-complaint-intake.yml, .github/workflows/buddy-ci-safe-repair.yml, docs/BUDDY_COMPLAINT_SELF_HEALING.md |
| Portfolio scanner | tools/dreamco_portfolio_scan.py |
| Source-link scanner | tools/dreamco_portfolio_source_scan.py |
| Failure taxonomy | buddy_os/debugging/failure_taxonomy.yaml |
| Existing reconciliation | tools/buddy_hourly_reconciliation.py |
| Existing safe generated-artifact repair | tools/buddy_safe_repair.py |
| Portfolio Bootcamp intake | buddy/bootcamp/portfolio_repair_intake.py |
| Connector/data-portability audit | tools/buddy_connector_capability_audit.py, config/buddy-connector-registry.json |
| Private app workflow memory | buddy_os/learning/app_workflow_analyzer.py |
| Portable encrypted .buddyvault codec | buddy_os/data_sovereignty/buddyvault_bundle.py |
| Official provider export adapters | buddy_os/data_sovereignty/official_export_adapters.py |
| Buddy rights signing and identity | media_studio/rights/signing.py, media_studio/rights/identity_adapter.py, media_studio/rights/consent_ledger.py |
| Creator render router and provenance | media_studio/creator/router.py, media_studio/creator/provenance.py |
| Money OS escrow adapter | media_studio/commerce/commercial_ledger.py |
| Creator release gates | config/buddy-creator-release-gates.json, docs/engineering/BUDDY_CREATOR_RELEASE_GATES.md |
| Data Science specialist contract and adapter | `config/specialist-repository-registry.json`, `config/specialist-repository-catalog.json`, `buddy/integration/cross_repo_dispatcher.py`, `bots/data-scientist.md` |
| Data Science task/result contracts | specialist repo `contracts/specialist-task.v1.schema.json`, `contracts/specialist-result.v1.schema.json` |
| Production evidence ledger | config/generated/production-evidence-ledger.json |
| Runtime connection evidence | config/runtime-connection-evidence.json |

## Capital, human resources and multi-domain advisory

| Capability | Canonical source |
|---|---|
| Funding taxonomy, consent-aware matching, loan/factor/equity calculations | `buddy/finance/capital_funding_engine.py` |
| Human assistance/resource discovery | `buddy/resources/human_resource_navigator.py` |
| Official opportunity sources | `config/watchtower/civic-opportunity-sources.json`, `config/watchtower/civic-opportunity-policy.json` |
| 211 and government-service handoffs | `config/buddy-211-source-adapters.json`, `config/buddy-211-government-service-navigator.json` |
| Legal, consulting, deal, mentor and teacher guardrails | `buddy/advisory/multi_domain_advisory_engine.py` |
| Grant, loan and B2B/GovCon proposal drafts | `buddy/finance/proposal_generator.py` |
| NDA/MSA/SOW/SOP/deal/lesson Markdown and DOCX drafts | `buddy/advisory/document_builder.py` |
| Funding and advisory API factories | `buddy/api/funding_router.py`, `buddy/api/advisory_router.py` |
| Combined local and global funding discovery | `POST /api/buddy/funding/resources/funding-discovery` (requires injected Global Intelligence Hub) |
| Candidate Q&A exporter | `scripts/export_funding_advisory_lessons.py` |
| Candidate dataset status and rights boundary | `docs/training/FUNDING_ADVISORY_CANDIDATE_DATASET.md` |
| Architecture, source maps and duplicate/conflict register | `docs/architecture/BUDDY_CAPITAL_HUMAN_RESOURCE_ADVISORY_INTEGRATION.md`, `docs/volumes/01-ARCHITECTURE.md`, `02-BUDDY-RUNTIME.md`, `03-TRAINING-MODEL-FOUNDRY.md`, `05-GOVERNANCE-SECURITY.md`, `06-PRODUCT-REVENUE.md` |

**Readiness boundary:** API routers are factories requiring an injected trusted per-user `AuthenticatedPrincipal`; do not mount them with a platform-wide admin token or caller-supplied identity. The resource registry is US-first with selected multi-country grant/procurement directories and 83 curated records; non-US country-specific local coverage, local 211 provider availability and current program eligibility require live verification. Non-US searches are filtered to explicit multi-country or exact-country sources to prevent US-only program leakage. Funding scores are not approval probabilities. Proposals/documents are drafts only. Exported Q&A is pending review, rights unverified, training-ineligible and `SPECIFIED_NOT_TRAINED`; no weights or mastery evidence are created.

Focused tests: `tests/test_capital_funding_engine.py`, `tests/test_human_resource_navigator.py`, `tests/test_multi_domain_advisory_engine.py`, `tests/test_buddy_advisory_api_factories.py`, `tests/test_funding_proposal_generator.py`, `tests/test_advisory_document_builder.py`, `tests/test_funding_advisory_exporter.py` (including candidate-compiler rejection and country-scope leak tests).

## What the daily run reports

- Repository inventory and coverage: accessible, inaccessible, incomplete, archived, and discovered.
- Open issues, PRs, exact base/head SHAs, recently merged PRs as review-only lesson candidates, Actions outcomes, source trees, missing foundations, and source-linked findings.
- Status categories: working, failing, missing, needs testing, sandboxed, integration-tested, live-verified, production-ready.
- 120 independent model identities, artifact path presence, training receipt path presence, production ledger and runtime connection evidence.
- A 120-target training-readiness report that shows each target's data, rights, compute, runtime, ticket, test, benchmark, checkpoint, and holdout blockers. This is a plan, not execution.
- Per-model and fleet-level study, coding exercise, actual full-weight update, and image-distillation measurements. These are four separate categories.
- 120 category-specific daily Bootcamp packages, 1,200 new exercises (one image-distillation task per target), G0–G6 progression, 120 learning-map images, SHA-256 package/image fingerprints, and package run controls.
- A daily learning-cycle queue with six tasks per model target and five tasks per accessible repository: study/teach-back, coding, full-weight training request, image exercise, benchmark/transfer, and independent grading/remediation. The queue is a work plan, not proof of execution.
- Evidence completeness, blocked stages, denominators, and truth boundaries.

## Current implementation boundaries — do not overclaim

- The portfolio and source scanners are read-only. Static markers are triage candidates, not confirmed defects; no untrusted source code is executed during inventory.
- The daily package builder generates exercises and images; generation does not mean an exercise ran.
- The daily learning-cycle builder prepares five auditable task requests per target/repository. Until an authorized isolated FleetExecutor returns signed receipts, task attempts, grades, and mastery awards remain zero.
- Package run controls open the trusted workflow and can prepare a selected-package request. Until the authorized sandbox/FleetExecutor binding is connected, selected requests remain blocked and no execution is claimed.
- The mastery ledger is empty unless verified runtime receipts update it. No mastery is fabricated.
- The daily distillation event inbox is empty until study, sandbox coding, full-weight training, and vision-capable image-distillation services emit trusted signed receipts.
- A model registry row or an artifact path does not prove actual weights, training, checkpoint reload, or evaluation.
- A complete GitHub inventory depends on a read-only token with access to all intended private repositories. Missing access is a blocker.
- The new scanner grants no additional write authority. Existing allowlisted safe generated-artifact repairs remain governed by their existing workflow; arbitrary source fixes still require sandbox, review, and evidence. No automatic merge, deployment, paid compute, credential change, or training is authorized by this scanner.

## Complaint-to-repair operations

- Every open issue in Dreamcobots is inventoried on issue changes and every four hours by the Buddy Complaint Intake workflow.
- The intake register is privacy-minimized, deduplicated, and retained as a 90-day Actions artifact. It is triage evidence, not proof of diagnosis or repair.
- Existing safe generated-artifact repair and human approval gates remain authoritative. No arbitrary source-code rewrite, automatic merge, issue closure, or training eligibility is granted by intake.
- Customer-app and external support channels are not connected by this GitHub issue adapter.

## How to help efficiently

1. Inspect the current default branch, organization repository inventory, open PRs, and exact commit SHAs before editing.
2. Search this index and the existing runtime before adding new systems. Reuse existing contracts, taxonomies, evidence ledgers, and FleetExecutor paths.
3. Every finding must include repository, file/line or issue/run/PR link, exact SHA where applicable, severity, category, evidence, and owner/next action.
4. Separate confirmed defect, test gap, missing capability, external dependency/credential blocker, rights blocker, and unknown.
5. Make the smallest durable change; add focused and regression tests; run checks on the exact final head.
6. Keep sandbox, integration, live, and production states separate. Attach immutable receipts.
7. Track every metric with unit, numerator, denominator, window, source, and missing-data policy.
8. Do not train on private data, secrets, holdouts, or unapproved source material. training_eligible=false until rights and privacy gates pass.

## Tracking and review links

- Portfolio closure ledger: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19454
- Original daily distillation evidence PR: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19470
- Daily workflow integration remains on the original distillation workflow; the connector capability audit reads checked-in metadata only and never inspects private user content.
- Buddy App & Data Center / Creator Studio issue #19472: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19472
- Draft implementation PR #19473: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19473
- Copy-ready next-chat handoff: BUDDY_NEXT_CHAT_HANDOFF.md
- Creator release flags remain false until exact-head CI, authenticated host mounting, provider/KMS/payment integrations, and legal/security evidence are verified.


## Global Intelligence Hub

- [Buddy Global Intelligence Hub](docs/BUDDY_GLOBAL_INTELLIGENCE_HUB.md) — worldwide place and country data, living-standard indicators, local public facilities, funding discovery, cultural/historical research safeguards, travel planning, and consent-based family/friend circles. This document distinguishes implemented code from pending authenticated-host integration and unverified external capabilities.
