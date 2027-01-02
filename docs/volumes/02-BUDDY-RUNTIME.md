# Volume 02 — Buddy Identity, Runtime, Memory, and Execution

## Purpose

This volume defines the Buddy control plane, specialist routing, runtime execution boundary, memory/evidence model, Command Center surfaces, and local development workflow.

## Canonical entry points

- [Buddy Engineering Index](../../BUDDY_ENGINEERING_INDEX.md) — primary agent entry point; read before changes.
- [Next Chat Handoff](../../BUDDY_NEXT_CHAT_HANDOFF.md) — continuation order and recent merged/follow-up work.
- [Daily operating model](../BUDDY_DAILY_RUN_OPERATING_MODEL.md) — daily/hourly workflow.
- [Repository Owner Guide](../REPOSITORY_OWNER_GUIDE.md) — owner-facing system map.
- [Buddy profile](../../bots/buddy-bot.md) — profile only; not proof of runtime capability.
- [Buddy runtime and learning source tree](../../buddy/) — implementation source.
- [Buddy OS](../../buddy_os/) — local learning, memory, and guarded execution modules.
- [Command Center and website](../../website/) — UI/navigation; a visible control is not proof of backend execution.

## Runtime capability layers

1. **Identity and registry:** canonical IDs, roles, parent/child relations, capabilities, tools, models, permissions, entrypoints, health and status.
2. **Planning and orchestration:** objective decomposition, DAG/task planning, model/provider routing, specialist selection, and human-readable execution plans.
3. **Knowledge retrieval:** indexed repository content, exact source references, provenance, and conflict-aware retrieval.
4. **Memory:** persistent workflow knowledge and user-approved context, separated from training datasets and runtime logs.
5. **Execution:** allowlisted commands and tools inside bounded, isolated contexts; no arbitrary destructive execution.
6. **Evaluation:** independent graders, regression checks, benchmarks, and transfer tasks.
7. **Evidence:** immutable receipts tied to source SHA, run identity, artifacts, test outcomes, and policy decisions.
8. **User interface:** Command Center, task queue, repository views, capability workbench, model lab, and documentation library.

## Canonical implementation map

| Capability | Canonical paths / contracts |
|---|---|
| Objective routing and model council | buddy-core; provider/model routing contracts in canonical registry |
| Task learning router | `buddy/bootcamp/task_learning_router.py` |
| Live learning bridge | `buddy/bootcamp/live_learning_bridge.py` |
| Daily package builder | `buddy/bootcamp/daily_package_builder.py` |
| Daily learning-cycle queue | `buddy/bootcamp/daily_learning_cycle.py` |
| Daily measurements | `buddy/learning/daily_distillation_measurements.py` |
| Continuous learning policy | `buddy/learning/continuous_learning_policy.md` |
| App workflow memory | `buddy_os/learning/app_workflow_analyzer.py` |
| Guarded local bridge | `tools/buddy_cli.py` |
| Encrypted portability bundle | `buddy_os/data_sovereignty/buddyvault_bundle.py` |
| Official data export adapters | `buddy_os/data_sovereignty/official_export_adapters.py` |
| Creator rights and provenance | `media_studio/rights/consent_ledger.py`, `media_studio/rights/signing.py`, `media_studio/creator/provenance.py` |
| Canonical evidence ledger | `config/generated/production-evidence-ledger.json`, telemetry evidence contracts |
| Runtime connections | `config/runtime-connection-evidence.json` |
| UI navigation and documentation search | `website/documentation-library.html`, `website/nav.js` |

## Runtime truth boundaries

- A profile/catalog entry is not a running agent.
- A UI button is not an authenticated adapter.
- A plan or task queue is not an execution attempt.
- A generated exercise is not a completed lesson.
- A test passing locally is not a live integration.
- A static site is not the authenticated backend.
- A loopback bridge is not remote device takeover.
- A successful health endpoint is not proof that all integrations are connected.
- A runtime receipt must identify exact code revision, tool/adapter, task, permissions, outcome, and artifacts.
- No merge, deploy, credential change, paid compute, external outreach, account mutation, or production dispatch without the applicable human approval and policy gates.

## Local development and safe execution

The documented local CLI entry point is `python3 tools/buddy_cli.py local-start`. The bridge is described as loopback-only with ephemeral session authorization and bounded action logging. Verify the current implementation and tests before relying on any behavior. Keep allowlisted command categories, repository path boundaries, confirmation for destructive commands, timeouts, audit logs, and isolated execution.

## Source map

- Identity/registry: [Engineering Index](../../BUDDY_ENGINEERING_INDEX.md), `App_bots/`, `bots/`, `config/`.
- Task planning/learning: `buddy/bootcamp/`, `buddy/learning/`, `buddy_os/learning/`.
- Local execution: `tools/buddy_cli.py`, local bridge tests, command policy.
- UI: `website/command-center.html`, `website/buddy.html`, `website/documentation-library.html`, `website/nav.js`.
- Runtime/evidence: `config/runtime-connection-evidence.json`, `config/generated/production-evidence-ledger.json`, runtime smoke tests.
- CI: `.github/workflows/buddy-trusted-daily-distillation.yml`, `.github/workflows/continuous-learning-runner.yml`.
- Security and data sovereignty: `buddy_os/data_sovereignty/`, `media_studio/rights/`.

## Capital and advisory runtime supplement

- Funding/resource API factory: `buddy/api/funding_router.py`.
- Advisory/document API factory: `buddy/api/advisory_router.py`.
- Proposal generation: `buddy/finance/proposal_generator.py`.
- Markdown/DOCX document generation: `buddy/advisory/document_builder.py`.
- Q&A candidate export: `scripts/export_funding_advisory_lessons.py`.
- All new routes require a trusted injected per-user AuthenticatedPrincipal. They are not live routes until mounted and tested with the host identity provider.

## Duplicate/conflict register

| Cluster | Overlap | Canonical treatment |
|---|---|---|
| Buddy persona/profile vs runtime | `bots/buddy-bot.md`, `BUDDY.md`, `buddy/`, `buddy_os/` | Profile and persona remain explanatory; runtime code and receipts establish behavior. |
| Memory vs learning vs training | Memory stores context; learning queues practice; training updates model weights | Keep separate data stores, permissions, evidence and metrics. |
| Model council vs specialist registry | buddy-core routes; REPO-01 owns canonical identities | One identity authority; orchestration consumes registry. |
| Local bridge vs remote automation | `tools/buddy_cli.py` and UI actions | Loopback-scoped safe operations do not imply arbitrary desktop control. |
| Command Center status vs production evidence | Dashboard widgets and evidence ledger | UI is a presentation layer; source ledger and runtime receipts decide status. |
| Hourly vs daily learning | continuous-learning-runner and buddy-trusted-daily-distillation | Preserve both workflows; daily extends hourly validation, does not replace it. |

### Capital/advisory duplicate and conflict entries

- Funding fit score versus lender decision: heuristic fit is not eligibility or approval probability.
- 211 adapter metadata versus live service: adapter status is a handoff path, not proof of local provider connection, service coverage or availability.
- Proposal/document draft versus external action: no application, filing, signature, bid, contract acceptance or regulated transaction is performed.

## Current known continuation items

- Verify draft PR #19571's exact head and checks before any readiness statement; PR #19473 and #19470 are merged per the current handoff snapshot.
- The daily learning-cycle builder queues work but does not execute training, grade attempts, or award mastery without signed receipts from an authorized isolated FleetExecutor.
- Preserve production/deployment isolation holds until review-branch pushes are proven unable to trigger production deployments.
- Keep creator release flags false until issue #19472's legal, security, KMS, identity, payment and CI gates are evidenced.
- Mount the funding/advisory router factories only through the host's trusted principal dependency; complete authenticated API and DOCX download tests.
- Verify official funding/resource availability at runtime; do not turn curated URLs or 211 adapter metadata into live availability claims.

## Provenance and status

- Repository: `DreamCo-Technologies/Dreamcobots`
- Source branch: `main`
- Source commit used for this synthesis: `0fd272d6ee9d08bebc2bc3f05945186566f76a31` (2026-12-16T23:10:38Z).
- Markdown preservation catalog: `docs/MARKDOWN_DOCUMENTATION_CATALOG.md`, blob `03e0962d44df20537e0028ab4d9a5b5a65b6d76a`; it inventories 2,004 `.md` blobs at baseline commit `e12c264373db2556657d5a24e0b2288d1a963a18`.
- Current generated category index: `docs/MARKDOWN_CATEGORY_INDEX.md`, blob `ad4780953d857da8f867a3b5179fa70ec544320c`; it reports 2,010 tracked `.md/.mdx` files in 51 top-level categories. These counts have different extensions/snapshot scopes and are not silently reconciled.
- Current docs index: `docs/README.md`, blob `1f075ee798055a20aff2b7e9b7d28285fa8f2e21`.
- Engineering index: `BUDDY_ENGINEERING_INDEX.md`, blob `c97af6b00a4e76b15036945649201009a6eb1eeb`.
- Next-chat handoff: `BUDDY_NEXT_CHAT_HANDOFF.md`, blob `b25a2984d97421273c6a163d74b53a96b0fcef9e`.
- Organization policy: `docs/NOTES_ORGANIZATION.md`, blob `297360fad502e48c1a106586c1cb273b5673475e`.
- Preservation rules: `docs/MARKDOWN_PRESERVATION_AND_STATUS_RULES.md`, blob `4a9c031a092b55befd324179c2e0bc31b6f96191`.
- Architecture conflict register: `docs/ARCHITECTURE_RECONCILIATION.md`, blob `95ebe338a68f5d5868f4e6afb818c6db6b76d671`.
- Root README: `README.md`, blob `b49cd21e70ec8de5975030824130423c79edff4c`.

The seven volumes are curated navigation and synthesis layers over the source corpus, not destructive concatenations. Original files, paths, Git blobs, and historical wording remain intact. A source path being listed does not mean its full contents have been audited or its claims verified. Each claim retains its source path and must be checked against current code, tests, runtime receipts, and exact tested SHA before being promoted to implementation truth.


## Supplemental provenance — capital/advisory implementation

- Funding/resource/advisory foundation: PR #19623, merged by the repository account at merge commit `89140946d6d6bc3a34469dd665b2d84fbb07051b`.
- Proposal/document/training-candidate follow-up: PR #19632, branch `feat/buddy-proposal-documents-training-export-20261216-v2`, source snapshot `c5b7756729d632359f09d87371562dcf1cbd0728`.
- The follow-up snapshot adds proposal and DOCX generation, candidate Q&A export, source-map updates and duplicate/conflict entries. It is a review snapshot, not a verified release.
- At this snapshot, exact-head CI, Ruff/Black, pytest and CodeQL checks were queued; no passing result or production-readiness claim is implied.
- The original volume synthesis provenance above remains unchanged; this is an additive source supplement.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-app-builder.test.mjs](tests/buddy-app-builder.test.mjs)
- [tests/buddy-arena-gateway.test.ts](tests/buddy-arena-gateway.test.ts)
- [tests/buddy-bootcamp-resource-picker.test.mjs](tests/buddy-bootcamp-resource-picker.test.mjs)
