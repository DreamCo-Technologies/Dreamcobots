# DreamCo and Buddy

**Buddy is an open AI helper that learns from the people who use it.** DreamCo is the workshop
around it: bots for dozens of industries, a school that trains models and people, and a
language arena where Python, Rust, C, C++, Swift and more race on the same jobs.
Everything is built in the open, and you can help train it.

### Start here in 5 minutes

| I want to... | Go here |
|---|---|
| Help train Buddy (no coding needed) | [contributions/README.md](contributions/README.md) |
| Make my first pull request | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Open the project in an editor with everything installed | **Code > Codespaces > Create codespace** |
| See what's built and what isn't | [Production readiness registry](PRODUCTION_READINESS_REGISTRY.md) |
| Report a bug or suggest an idea | [Issues](https://github.com/DreamCo-Technologies/Dreamcobots/issues/new/choose) |

---

# DreamCo / Buddy Global Intelligence Hub

See [Buddy Global Intelligence Hub](docs/BUDDY_GLOBAL_INTELLIGENCE_HUB.md) for the current implementation scope, public-data provenance, API contract, family-circle privacy controls, and exact verification requirements.

# DreamCo Empire OS - Bot Registry

**Start here:** [Buddy Engineering Index for ChatGPT, Google, and developers](BUDDY_ENGINEERING_INDEX.md) · [Documentation index](docs/README.md) · [Daily distillation and Bootcamp operating model](docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md) · [Owner guide: what exists and what needs setup](docs/REPOSITORY_OWNER_GUIDE.md) · [Public issue catalog](docs/ISSUE_CATALOG.md) · [Repository map](docs/REPOSITORY_OWNER_GUIDE.md)

[![Bots](https://img.shields.io/badge/bots-live%20registry-blue)](App_bots/)
[![Divisions](https://img.shields.io/badge/divisions-dynamic-purple)](App_bots/)
[![Autonomy](https://img.shields.io/badge/autonomy-governed-green)](docs/)

DreamCo is a governed AI workbench with a changing specialist and division inventory. Current totals are derived from the canonical registries and audits; no badge, list, or historical count is a permanent ceiling. Buddy routes requests, prepares testable task packets, and pauses before external writes, publishing, outreach, account changes, or spending.

## Repository traceability on GitHub Pages

- [Goals, milestones, latest available audit findings, and pull-request status](website/goals-build-status.html)
- [Machine-readable audit report and run history](https://github.com/DreamCo-Technologies/Dreamcobots/tree/repository-health-results/reports)
- [Goal and milestone registry](config/repository-goals.json)

The scheduled repository health audit publishes timestamped, revision-linked reports when the workflow completes. Missing or stale reports are unavailable, not evidence of readiness. Static inventory does not prove runtime behavior or model learning; those require service-specific evidence.

## Seven-volume Knowledge Library

- [Seven-volume documentation hub](docs/volumes/README.md) — architecture, Buddy/runtime, training, data science, governance, product/revenue, and historical evidence. Each volume contains source mapping, duplicate/conflict handling, and provenance. Original records remain in place.

## Documentation Library — all files by category

- [Unified Knowledge Library](docs/knowledge/README.md) — subject map, consolidated core handbook, and machine-readable catalog for Buddy and search tools.
- [Knowledge Discovery Standard](docs/KNOWLEDGE_DISCOVERY_STANDARD.md) — rules for Google indexing and Buddy retrieval.

- [Open the searchable Documentation Library](website/documentation-library.html) — every tracked Markdown file, grouped by repository category, with direct links to the original files.
- [Complete Markdown Category Index](docs/MARKDOWN_CATEGORY_INDEX.md) — repository-side index of all document paths.
- [Documentation index](docs/README.md) — canonical start-here guide, governance rules, and documentation tooling.

## Capability Workbench and verified boundaries

- [Capability workbench](website/capability-workbench.html) — browse repository evidence, bot routes, guided build tools, and permission-gated capabilities. This is a static public interface, not proof of universal live execution.
- [Model benchmark lab](website/models.html) — model comparisons require reproducible benchmark evidence; provider catalogs do not establish trained model weights.
- [App connections](website/connections.html) — signup and documentation links are not authenticated live adapters; external writes require scoped authorization and exact-action approval.
- [Bot prospectus](website/bots.html) — profile and sandbox contracts are distinct from production integrations.
- [Buddy training](website/professional-bootcamp.html) — curriculum and generated evidence are distinct from actual weight-training jobs.

## Capability Workbench and Evidence Status

[Capability workbench](website/capability-workbench.html) shows repository-backed navigation and capability controls. GitHub Pages is a static interface; a visible control or bot profile is not evidence of external execution. Check runtime adapters, explicit permissions, benchmark evidence, and backend availability before describing an action as live. Training and personal fine-tuning require consent, reviewed datasets, provider credentials, cost limits, and independent evaluation. Unsupported tasks must use a guided handoff rather than silently executing.\n\n## Buddy on GitHub Pages

Original Buddy chrome plus the desks from the latest Grok chat. Static HTML. No API keys. Hugging Face public cards work. Grok teacher stays on the hosted app.

- [Original Buddy chat](website/buddy.html)
- [Buddy Bootcamp](website/own-bootcamp.html) — our curriculum; [FreeCodeCamp complete learning path, owner setup steps and video-summary standard](docs/FREECODECAMP_COMPLETE_BUDDY_LEARNING_PATH.md); [HF packages](website/hf-bootcamp.html), [step wrappers](website/bootcamp-wrappers.html); [DreamCo Model Foundry roadmap](buddy/bootcamp/sources/DREAMCO_MODEL_FOUNDRY_ROADMAP.md); [first-party training data license template](licenses/DREAMCO-FIRST-PARTY-TRAINING-DATA-LICENSE-TEMPLATE.md)
- [Model picker](website/models.html) — plus [Open Model Lab](website/open-model-lab.html) and [Pretrained Model Store](website/pretrained-model-store.html) — catalog foundation, hardware estimator, and rights/evaluation gates
- [Living AI & Technology Radar](website/technology-radar.html) — current discoveries across AI models, vibe coding, coding agents, remote work, and home-business tools
- [Markdown → Code Gap Audit](website/markdown-gap-audit.html) — maps all tracked Markdown requirements to code, tests, workflows, and missing paths
- [Category Systems](website/category-systems.html) — source-derived taxonomy systems and evidence states
- [Packages](website/hf-bootcamp.html) — plus [Marketplace](website/marketplace.html)
- [Bot fleet](website/bots.html) — plus [Divisions](website/divisions.html)
- [Gates](website/autonomy.html) — plus [Test Center](website/test-center.html)
- [This chat → Pages](website/chat-sync.html)
- [Hub OS](website/hub.html) — study datasets, license first
- [7-day Hugging Face week](website/learn-hf.html)
- [Learn methods](website/learn.html)
- [Tasks](website/work.html) — watch or screen-off; a closed laptop is not a worker
- [Buddy OS](website/os.html)
- [Complete a goal](website/goals.html)
- [Sources](website/sources.html)
- [Devices](website/devices.html) — pairing only
- [Recovery](website/recover.html)
- [Build readiness](website/build.html)
- [Actions health](website/actions.html)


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

Buddy Bot ([profile](bots/buddy-bot.md)) provides one interface for the repository fleet:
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

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/actions-page.test.mjs](tests/actions-page.test.mjs)
- [tests/buddy-app-builder.test.mjs](tests/buddy-app-builder.test.mjs)
- [tests/buddy-arena-gateway.test.ts](tests/buddy-arena-gateway.test.ts)
