# DreamCo / Buddy Core Operating Handbook

> Consolidated reading copy of the core owner, contributor, agent, Buddy, security, engineering-index, and scoring guidance. Original source files remain unchanged and authoritative. This bundle is a convenience compilation, not a replacement for the individual documents. Source snapshot: `0fd272d6ee9d08bebc2bc3f05945186566f76a31`.

## Source manifest

- [`README.md`](../../README.md) · source blob `b49cd21e70ec8de5975030824130423c79edff4c`
- [`START_HERE.md`](../../START_HERE.md) · source blob `6179966888ed4138f898cbaf6553835515a9dcfb`
- [`AGENTS.md`](../../AGENTS.md) · source blob `9e6a50f7a8cbfdda2c23344015c16f58e800bc9e`
- [`BUDDY.md`](../../BUDDY.md) · source blob `0191d815ab9f1963419f555b8f08d569f00fd05a`
- [`BUDDY_ENGINEERING_INDEX.md`](../../BUDDY_ENGINEERING_INDEX.md) · source blob `c97af6b00a4e76b15036945649201009a6eb1eeb`
- [`CONSOLIDATION.md`](../../CONSOLIDATION.md) · source blob `518d9cca17e89e9b2dd7b8f27ba880465e43167b`
- [`CONTRIBUTING.md`](../../CONTRIBUTING.md) · source blob `d45816f99799b0ea615dec7b17e816640c8ada1f`
- [`SECURITY.md`](../../SECURITY.md) · source blob `d40ee607325033f86130e4947e2f6130ed760bcb`
- [`EASY_UPDATE.md`](../../EASY_UPDATE.md) · source blob `e08efaee274c6cff19cbd7738b05d45265579dfe`
- [`scoring-criteria.md`](../../scoring-criteria.md) · source blob `b376d3a35b7472a0e47b58bb4280d01fc1dd9d4b`

---


# Source document: README.md

> Original: [README.md](../../README.md) · blob `b49cd21e70ec8de5975030824130423c79edff4c`.

# DreamCo Empire OS - Bot Registry

**Start here:** [Buddy Engineering Index for ChatGPT, Google, and developers](../../BUDDY_ENGINEERING_INDEX.md) · [Documentation index](../README.md) · [Daily distillation and Bootcamp operating model](../BUDDY_DAILY_RUN_OPERATING_MODEL.md) · [Owner guide: what exists and what needs setup](../REPOSITORY_OWNER_GUIDE.md) · [Public issue catalog](../ISSUE_CATALOG.md) · [Repository map](../REPOSITORY_OWNER_GUIDE.md)

[![Bots](https://img.shields.io/badge/bots-live%20registry-blue)](../../App_bots/)
[![Divisions](https://img.shields.io/badge/divisions-dynamic-purple)](../../App_bots/)
[![Autonomy](https://img.shields.io/badge/autonomy-governed-green)](../README.md)

DreamCo is a governed AI workbench with a changing specialist and division inventory. Current totals are derived from the canonical registries and audits; no badge, list, or historical count is a permanent ceiling. Buddy routes requests, prepares testable task packets, and pauses before external writes, publishing, outreach, account changes, or spending.

## Documentation Library — all files by category

- [Open the searchable Documentation Library](../../website/documentation-library.html) — every tracked Markdown file, grouped by repository category, with direct links to the original files.
- [Complete Markdown Category Index](../MARKDOWN_CATEGORY_INDEX.md) — repository-side index of all document paths.
- [Documentation index](../README.md) — canonical start-here guide, governance rules, and documentation tooling.

## Capability Workbench and verified boundaries

- [Capability workbench](../../website/capability-workbench.html) — browse repository evidence, bot routes, guided build tools, and permission-gated capabilities. This is a static public interface, not proof of universal live execution.
- [Model benchmark lab](../../website/models.html) — model comparisons require reproducible benchmark evidence; provider catalogs do not establish trained model weights.
- [App connections](../../website/connections.html) — signup and documentation links are not authenticated live adapters; external writes require scoped authorization and exact-action approval.
- [Bot prospectus](../../website/bots.html) — profile and sandbox contracts are distinct from production integrations.
- [Buddy training](../../website/professional-bootcamp.html) — curriculum and generated evidence are distinct from actual weight-training jobs.

## Capability Workbench and Evidence Status

[Capability workbench](../../website/capability-workbench.html) shows repository-backed navigation and capability controls. GitHub Pages is a static interface; a visible control or bot profile is not evidence of external execution. Check runtime adapters, explicit permissions, benchmark evidence, and backend availability before describing an action as live. Training and personal fine-tuning require consent, reviewed datasets, provider credentials, cost limits, and independent evaluation. Unsupported tasks must use a guided handoff rather than silently executing.\n\n## Buddy on GitHub Pages

Original Buddy chrome plus the desks from the latest Grok chat. Static HTML. No API keys. Hugging Face public cards work. Grok teacher stays on the hosted app.

- [Original Buddy chat](../../website/buddy.html)
- [Buddy Bootcamp](../../website/own-bootcamp.html) — our curriculum; [FreeCodeCamp complete learning path, owner setup steps and video-summary standard](../FREECODECAMP_COMPLETE_BUDDY_LEARNING_PATH.md); [HF packages](../../website/hf-bootcamp.html), [step wrappers](../../website/bootcamp-wrappers.html); [DreamCo Model Foundry roadmap](../../buddy/bootcamp/sources/DREAMCO_MODEL_FOUNDRY_ROADMAP.md); [first-party training data license template](../../licenses/DREAMCO-FIRST-PARTY-TRAINING-DATA-LICENSE-TEMPLATE.md)
- [Model picker](../../website/models.html) — plus [Open Model Lab](../../website/open-model-lab.html) and [Pretrained Model Store](../../website/pretrained-model-store.html) — catalog foundation, hardware estimator, and rights/evaluation gates
- [Living AI & Technology Radar](../../website/technology-radar.html) — current discoveries across AI models, vibe coding, coding agents, remote work, and home-business tools
- [Markdown → Code Gap Audit](../../website/markdown-gap-audit.html) — maps all tracked Markdown requirements to code, tests, workflows, and missing paths
- [Category Systems](../../website/category-systems.html) — source-derived taxonomy systems and evidence states
- [Packages](../../website/hf-bootcamp.html) — plus [Marketplace](../../website/marketplace.html)
- [Bot fleet](../../website/bots.html) — plus [Divisions](../../website/divisions.html)
- [Gates](../../website/autonomy.html) — plus [Test Center](../../website/test-center.html)
- [This chat → Pages](../../website/chat-sync.html)
- [Hub OS](../../website/hub.html) — study datasets, license first
- [7-day Hugging Face week](../../website/learn-hf.html)
- [Learn methods](../../website/learn.html)
- [Tasks](../../website/work.html) — watch or screen-off; a closed laptop is not a worker
- [Buddy OS](../../website/os.html)
- [Complete a goal](../../website/goals.html)
- [Sources](../../website/sources.html)
- [Devices](../../website/devices.html) — pairing only
- [Recovery](../../website/recover.html)
- [Build readiness](../../website/build.html)
- [Actions health](../../website/actions.html)


## 🗂️ Directory Structure

```
Dreamcobots/
├── App_bots/          # Current bot profiles organized by division (JSON)
├── bots/              # Specialty & elite bot profiles (Markdown)
├── website/           # Static website (see generated page directory)
│   ├── index.html     # Landing page
│   ├── dashboard.html
│   ├── bots.html
│   ├── buddy.html
│   ├── chat.html
│   ├── divisions.html
│   ├── autonomy.html
│   ├── deals.html     # Real estate & car flip calculators
│   ├── settings.html
│   ├── marketplace.html
│   ├── connections.html
│   ├── ecosystem.html
│   ├── debug.html
│   ├── formulas.html
│   ├── orchestration.html
│   ├── models.html
│   ├── leaders.html
│   ├── revenue.html
│   ├── costs.html
│   ├── timecapsule.html
│   ├── learning.html
│   ├── pricing.html
│   ├── loans.html
│   ├── codelab.html
│   ├── crypto.html
│   ├── payments.html
│   ├── nav.js         # Shared navigation
│   └── styles.css     # Full dark-mode design system
├── shared/            # TypeScript shared types & schemas
├── server/            # Express.js backend
├── client/            # React + Vite frontend
├── docs/              # Architecture & API documentation
├── app.yaml           # Google App Engine config
├── cloudbuild.yaml    # 5-step CI/CD pipeline
└── firebase.json      # Firebase Hosting config
```

## 🧠 Buddy Bot - Governed Task Router

Buddy Bot ([profile](../../bots/buddy-bot.md)) provides one interface for the repository fleet:
- Routes requests across all currently cataloged specialist profiles
- Shows repository-controlled capability certification evidence
- Defaults to free local planning and supports optional approved provider routing
- Creates previews and approval gates before external side effects
- Connects to this computer through a loopback-only, short-lived local session

### Probabilistic Workflow Learning

Buddy now includes an explainable first-order **Markov-chain learner** at `buddy_os/learning/markov_engine.py`. It learns transition probabilities from observed workflow traces and can predict likely next states, score trace likelihood, rank candidate routes, and flag unusually surprising transitions. The policy is deliberately advisory: governance, safety controls, approvals, and deterministic rules remain authoritative.

This addition is informed by Russian research covering coupled Markov chains for machine-learning knowledge extraction, Markov Decision Processes and convex optimization, hierarchical multi-agent reinforcement learning in MDPs, and synthetic-data generation with binary Markov models. citeturn0search0turn0search6turn0search8turn0search5

The implementation and tests are dependency-free and can be used as a compact feature layer for Buddy's existing learning, routing, and evaluation systems. Configuration lives in `buddy_os/learning/markov_learning_policy.yaml`.

## Local Owner Workspace

Run Buddy from this computer with a private local bridge:

```bash
python3 tools/buddy_cli.py local-start
```

The bridge binds to `127.0.0.1`, creates an ephemeral session token, keeps a memory-only 50-event action log, and supports approved browser searches, HTTPS opens, safe app launches, and action planning. It does not provide arbitrary background clicking, typing, credential access, or device takeover.

Creative Studio can record adult owner voice samples, capture owner camera images, preview them locally, export the source files, and create a portable consent receipt with SHA-256 media fingerprints. Raw media is not embedded in project packets.

The Model Benchmark Lab audits 200 targets across 12 capability suites: 100 curated catalog records plus 100 task-specific discovery lanes that refresh exact model IDs from official provider catalogs. Catalog checks run locally. Live quality, latency, and cost scores remain empty until authenticated adapters return evidence under a per-run budget and approval.

The Buddy Success Center stores a non-sensitive profile in the user's browser, shares only an opted-in summary with specialist routes, and keeps opportunity estimates separate from user-confirmed revenue. Its generated production program derives divisions, capability contracts, must-have records, upgrade records, and production gates from the current registries, with a deterministic robot identity and an evidence-first competitor benchmark process. A local daily harness checks the current division capability contracts with bounded parallelism; external comparisons still require a scheduler, configured adapters, current terms, and run-specific approval.

The AI Organization Intelligence registry combines 94 normalized providers from the existing 200-target program with a dated 196-entry snapshot of the official AI Alliance directory. It maps declared strengths and common user jobs to 20 user-need categories and 15 benchmark dimensions while keeping membership, connectivity, and live evidence separate. Refresh with `python3 tools/generate_ai_organization_intelligence.py --refresh`; normal repository checks use the committed snapshot so builds do not depend on the network.

App Connections includes an Access Center for connection profiles, public-safe backend records, browser-local setup plans, authentication methods, and governed secret-store metadata. It shows whether a secret reference exists but never reads, lists, or renders credential values. Raw secret intake remains limited to the approved loopback bridge and macOS Keychain workflow.

The open AI watch claims no membership or endorsement and records zero live member benchmarks until evidence exists. Buddy's defensive security reviews require written owner authority and prohibit credential attacks, destructive payloads, denial of service, persistence, third-party targets, and access to real customer data. Public pages accept references only. The local Buddy bridge can place a user-approved key directly into macOS Keychain and returns only an `os_keychain:` reference; it never persists the raw value in browser storage, generated files, URLs, or audit logs. The Sales Academy uses synthetic role-play before any permissioned outreach workflow.

## 🌐 Live Website

The `website/` directory contains the standalone DreamCo HTML/CSS experience. Open `website/index.html` directly for static features, or serve the directory locally to test service workers and HTTP-only behavior.

## ☁️ Cloud Deployment

Cloud Build auto-deploys on every push to `main`:
1. **Docker** → build & push to Container Registry
2. **Cloud Run** → live API server (us-central1)
3. **App Engine** → static website hosting
4. **Firebase Hosting** → CDN-accelerated website

## 📡 API

All bots are accessible via the Empire OS REST API:
- `GET /api/bots` — list all bots
- `POST /api/chat` — chat with any bot
- `GET /api/bots/:slug` — bot profile
- `GET /api/divisions` — current division registry
- `POST /api/bots/normalize` — validate all bot profiles

---

*Built by DreamCo Technologies.*

---


# Source document: START_HERE.md

> Original: [START_HERE.md](../../START_HERE.md) · blob `6179966888ed4138f898cbaf6553835515a9dcfb`.

# Start here

[What the repository has and what needs setup](../REPOSITORY_OWNER_GUIDE.md) · [All website pages](https://dreamco-technologies.github.io/Dreamcobots/repository-guide.html)

**Buddy is the easy way to use this GitHub project.**

You can talk in normal words. Buddy translates.

## Go next

1. [Easy words](../../buddy/easy_github/WORDS.md) — issue, pull request, CI → ticket, change request, robot check
2. [Say this](../../buddy/easy_github/SAY_THIS.md) — copy-paste sentences
3. [Map](../../buddy/easy_github/MAP.md) — rooms of the house
4. [Easy GitHub tool](../../buddy/easy_github/buddy_easy_github.py)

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

Details: [reports/GROK_CHAT_SESSION_SNAPSHOT.md](../../reports/GROK_CHAT_SESSION_SNAPSHOT.md)

---


# Source document: AGENTS.md

> Original: [AGENTS.md](../../AGENTS.md) · blob `9e6a50f7a8cbfdda2c23344015c16f58e800bc9e`.

# DreamCo Agent Instructions

These instructions apply to coding agents working anywhere in this repository unless a nearer `AGENTS.md` overrides them.

## Mandatory production-readiness contract

Before any implementation or readiness claim, read `docs/PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md`. It defines the scope-specific readiness states, the HQ UI and 65-division/four-bot curriculum milestone, the shared G0–G6 ladder, CI expectations, and explicit non-claims for datasets, model weights and continuous training.

- Treat the canonical registry and approved taxonomy crosswalk as the authority. The current 55-domain-route versus 65-MasterBot-lane distinction must be reconciled by its owner; do not silently relabel or fabricate 65 division records.
- For the requested curriculum milestone, validate 65 approved division records, four canonical bot assignments per division, and goals/course Markdown for every division and bot (260 assignments total).
- Follow APR-020: 120 independent full-weight models (65 MasterBots plus 55 domain-specialist models), exactly 54,342,144 measured trainable parameters each. Domain-to-MasterBot mappings never merge model identities, weights, tokenizers, datasets, optimizer state, checkpoints, run IDs, or evaluation lineage. Never substitute a shared backbone or adapter-only model; see `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`.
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

- Model-factory and Bootcamp changes must target 120 independently trained models: 65 MasterBots plus all 55 domain profiles, each with exactly 54,342,144 measured trainable parameters. Do not treat domain profiles as routing-only labels or merge same-name domain and MasterBot models. See `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`.

---


# Source document: BUDDY.md

> Original: [BUDDY.md](../../BUDDY.md) · blob `0191d815ab9f1963419f555b8f08d569f00fd05a`.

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


# Source document: BUDDY_ENGINEERING_INDEX.md

> Original: [BUDDY_ENGINEERING_INDEX.md](../../BUDDY_ENGINEERING_INDEX.md) · blob `c97af6b00a4e76b15036945649201009a6eb1eeb`.

# DreamCo / Buddy Engineering Index

**Purpose:** Canonical entry point for ChatGPT, Google, developers, reviewers, and future Buddy agents helping with DreamCo. Read this before proposing code changes. Repository source files and exact commit history remain authoritative.

## Current source of truth

- Central repository: DreamCo-Technologies/Dreamcobots
- Organization: DreamCo-Technologies
- Canonical training population: 120 independent targets = 65 MasterBots + 55 separate domain models.
- Per-model full-weight target: 54,342,144 parameters.
- Daily Bootcamp output target: 120 packages, 10 new exercises per package, 1,200 exercises, G0–G6, 120 SVG learning maps.
- Daily workflow: .github/workflows/buddy-trusted-daily-distillation.yml
- [Daily run history and generated package/report artifacts](https://github.com/DreamCo-Technologies/Dreamcobots/actions/workflows/buddy-trusted-daily-distillation.yml)
- Existing continuous learning workflow: .github/workflows/continuous-learning-runner.yml (preserve it; daily pipeline extends it, never replaces it).

## Read these first

- Repository status, testing and sandbox lifecycle: [docs/REPOSITORY_STATUS_AND_TESTING_GUIDE.md](../REPOSITORY_STATUS_AND_TESTING_GUIDE.md)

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
| Legacy 54M proposal (noncanonical fixture; training blocked) | docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md, config/model-architecture-decision.json |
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
| Production evidence ledger | config/generated/production-evidence-ledger.json |
| Runtime connection evidence | config/runtime-connection-evidence.json |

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

---


# Source document: CONSOLIDATION.md

> Original: [CONSOLIDATION.md](../../CONSOLIDATION.md) · blob `518d9cca17e89e9b2dd7b8f27ba880465e43167b`.

# DreamCo Automation Consolidation

## Goal

Reduce overlapping GitHub Actions schedules and keep DreamCo's many logical bots behind shared orchestration. The target is approximately 8–12 durable workflows rather than dozens of overlapping scheduled jobs.

## Target workflow groups

1. **DreamCo Core Health** — typecheck, focused regression tests, build, fleet contracts, dependency audit, and basic repository health.
2. **Actions Health & Failure Sweep** — static/live workflow health and failure reporting.
3. **Repository System Watch** — generated contracts, inventory, and repository map validation.
4. **Full System Certification** — manual + nightly end-to-end certification.
5. **Buddy Verification Suite** — Buddy contracts, routing, fleet, and success-program validation.
6. **Security** — CodeQL and dependency review.
7. **Deploy Buddy Pages** — website/pages deployment.
8. **Problem Registry** — lightweight evidence and issue tracking.
9. **Benchmarks** — scheduled benchmark/model evidence generation.
10. **Revenue & Entitlements** — pricing, checkout configuration, plan access, and webhook smoke tests.

## Consolidation rules

- Prefer one canonical generator or validator per artifact.
- Generated files must not be hand-maintained when a source generator exists.
- Scheduled workflows should be consolidated before adding another scheduled workflow for the same concern.
- Heavy benchmark/certification work must not run on every pull request.
- Logical bots are configuration/specialization; shared execution belongs in Buddy/fleet services.
- External side effects require explicit approval and must be represented as governed tasks.
- A failed generator should report the failure without causing unrelated generators to race or cascade.

## Current first step

`dreamco-core-health.yml` provides a single CI contract for the most important source changes. It runs on pull requests, pushes to `main`, manual dispatch, and a daily health schedule.

Existing workflows should be retired or converted to manual-only execution **after** their functionality is verified as covered by a consolidated workflow. Do not delete workflow definitions merely to make the count smaller; preserve historical behavior until replacement coverage is proven.

## Fleet model

DreamCo can maintain hundreds or thousands of logical specialist profiles without launching one heavyweight process per profile. Buddy should select the required specialists, place work into a queue, and activate a bounded worker pool. The initial production target is approximately 20–50 active services/processes, with horizontal/vertical scaling available later.

## Production inference

Large-model inference remains API-based through OpenRouter and existing DreamCo model providers. The VPS is an orchestration and application-compute layer, not a large-model inference host.

---


# Source document: CONTRIBUTING.md

> Original: [CONTRIBUTING.md](../../CONTRIBUTING.md) · blob `d45816f99799b0ea615dec7b17e816640c8ada1f`.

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
- Model-foundry changes must implement APR-020: 120 independent, fully trainable models (65 MasterBots plus 55 domain profiles), each with exactly 54,342,144 measured parameters. Shared infrastructure is allowed; shared trainable weights, optimizer state, checkpoints, or adapter-only substitutes are not. See `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`.
- Keep consequential external actions behind approval gates.
- Prefer shared infrastructure improvements over copying the same fix into many bots.
- Add regression coverage when fixing a real bug.
- Keep generated files generated; fix their canonical source or generator.
- Report exact commit SHA, tests, CI evidence, skipped checks and remaining blockers in every PR.

## If Actions fails

Open the failed run, inspect its logs/artifacts, then use **Agents → Buddy Debugger**. Give it the run URL and ask it to fix the first root cause and rerun the affected suite.

- Model-foundry changes must implement 120 independent, fully trainable models: 65 MasterBots plus 55 domain profiles, each with exactly 54,342,144 measured parameters. Shared training infrastructure is allowed; shared trainable weights and adapter-only substitutes are not.

---


# Source document: SECURITY.md

> Original: [SECURITY.md](../../SECURITY.md) · blob `d40ee607325033f86130e4947e2f6130ed760bcb`.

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


# Source document: EASY_UPDATE.md

> Original: [EASY_UPDATE.md](../../EASY_UPDATE.md) · blob `e08efaee274c6cff19cbd7738b05d45265579dfe`.

# DreamCo Easy Update

You should not need to know coding to keep this repository working.

## The easy way

1. Open **GitHub**.
2. Open your DreamCo repository.
3. Tap **Actions**.
4. Tap **DreamCo Control Center**.
5. Tap **Run workflow**.
6. Pick what you want to check.
7. Tap the green **Run workflow** button.

Start with **check-everything**.

A green check means the selected checks passed. A red X means something needs fixing.

## If you see a red X

1. Open **Agents**.
2. Pick **Buddy Debugger**.
3. Say: **Fix the failed DreamCo Actions run.**

For a normal update, pick **Easy Updater** and say what you want in plain language, for example:

- Add a new bot for plumbers.
- Make Buddy better at finding grants.
- Add a music button.
- Check if my sales bots are in the right division.
- Fix whatever is broken.

The agent should find the right files, make the change, run the right tests, and explain the result.

## The seven simple checks

- **check-everything** — best first choice.
- **check-actions** — checks whether GitHub Actions files point to real scripts and supported action versions.
- **test-buddy** — checks Buddy's main systems.
- **test-resources** — checks the resource library and sandbox coverage.
- **test-fleet** — checks bots, divisions, placement, and fleet quality.
- **test-website** — checks the Buddy website build.
- **full-test** — runs the broad repository test suite.

## Rules for every DreamCo copy

A DreamCo-based repository should keep the same basic structure:

- `.github/workflows/` — buttons and automatic checks.
- `.github/agents/` — coding/debug helpers.
- `App_bots/` — canonical bot definitions.
- `config/` — policies, catalogs, and generated evidence.
- `shared/` — reusable contracts and shared systems.
- `tools/` — builders, audits, and generators.
- `tests/` — executable proof.
- `website/` — the Buddy public interface.

Do not make a second copy of a shared system when one already exists. Improve the shared owner instead.

## The most important rule

**Describe what you want. Let DreamCo find the code.**

Users should not have to learn file names, YAML, Git commands, package managers, or bot internals just to make a safe update.

---


# Source document: scoring-criteria.md

> Original: [scoring-criteria.md](../../scoring-criteria.md) · blob `b376d3a35b7472a0e47b58bb4280d01fc1dd9d4b`.

# Scoring criteria

A weight is a choice. A benchmark score is not measured until a result is saved.

## Required, weight 3

- saved result
- same task twice
- median latency
- failure kept
- no secret
- no invented score

## Repo checks, weight 1

- success rate
- holdout
- second pass
- counterexample
- citation
- permission
- sandbox
- adapter
- telemetry
- auth
- rollback
- timeout
- retry
- cost
- 404 check
- 200 check
- approval
- human review
- schema
- lint
- link check
- age path
- work task
- home task

## Benchmarks

48 benchmark files are listed. Learned is 0. No benchmark score is invented.

---

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/actions-page.test.mjs](tests/actions-page.test.mjs)
- [tests/buddy-app-builder.test.mjs](tests/buddy-app-builder.test.mjs)
- [tests/buddy-arena-gateway.test.ts](tests/buddy-arena-gateway.test.ts)
