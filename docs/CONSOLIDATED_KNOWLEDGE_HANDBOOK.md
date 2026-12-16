# DreamCo / Buddy — Consolidated Knowledge Handbook

> A subject-oriented synthesis and routing guide built from the current repository architecture and engineering contracts. This handbook reduces repeated discovery; it does not replace or delete original specifications. When a summary and a source contract differ, the linked canonical source wins.

## Verbatim source compendium

- [Consolidated Source Compendium](CONSOLIDATED_SOURCE_COMPENDIUM.md) — full-text, provenance-preserving compilation of nine architecture, ownership, governance, training, rights and traceability documents. Originals remain intact.

## 1. System identity and architecture

DreamCo is a governed AI workbench and software ecosystem. Buddy is its task router, learning interface, repository assistant and coordinator. The repository contains user interfaces, backend services, shared contracts, specialist catalogs, training systems, governance controls, evaluation tools and evidence records.

- [Repository architecture overview](../ARCHITECTURE.md)
- [System architecture snapshot](../SYSTEM_ARCHITECTURE.md) — historical/current claims require reconciliation; do not treat it as automatically authoritative.
- [Repository owner guide](REPOSITORY_OWNER_GUIDE.md)
- [Buddy engineering index](../BUDDY_ENGINEERING_INDEX.md)

**Architecture rule:** one canonical shared implementation should serve configured specialists. Do not create parallel registries, duplicate services, or competing sources of truth. Static pages, profiles, plans, catalogs and mocks are not proof of live capability.

## 2. Engineering, repository operations and agent behavior

All agents must inspect existing code, registries, tests, workflows and current repository state before changing anything. Prefer minimal root-cause fixes, add regression tests, preserve failure history, and verify the exact final commit.

- [AGENTS.md](../AGENTS.md) — repository-wide coding-agent contract.
- [BUDDY.md](../BUDDY.md) — Buddy engineering behavior and safety contract.
- [Contributing guide](../CONTRIBUTING.md)
- [Easy update guide](../EASY_UPDATE.md)
- [Current continuation handoff](../BUDDY_NEXT_CHAT_HANDOFF.md) — refresh live GitHub state before relying on dated details.

Verification is evidence-based: a command existing is not a pass; a green check on another SHA is not evidence for the current head. Keep source, test, sandbox, integration, live and production readiness distinct.

## 3. Buddy runtime, orchestration and specialist fleet

Buddy routes work through shared services and specialist profiles. Profile existence is catalog evidence only. Runtime claims require the actual adapter, permission boundary, tests and run receipts.

- [Buddy runtime and learning docs](../buddy/)
- [Specialist bot profile catalog](../bots/)
- [MasterBot documentation](../masterbots/)
- [Original / historical bot records](../original-bots/)
- [Agent instructions and helper definitions](../.github/agents/)

Keep model identity, bot profile identity, domain routing, runtime deployment and mastery status separate. A bot profile does not imply a trained model or deployed agent.

## 4. Model fleet, training, curriculum and learning science

The canonical target architecture is 120 independent targets: 65 MasterBots plus 55 domain models. Preserve separate identities, datasets, checkpoints, optimizer state, evaluation lineage and mastery evidence. The documented full-weight target is 45,038,208 measured trainable parameters per model. Study, coding, full-weight update and image-distillation measurements remain separate streams.

- [Canonical 120-model fleet contract](architecture/CANONICAL_120_MODEL_FLEET_45038208.md)
- [Bootcamp and training methodology](bootcamp/)
- [Training documentation](training/)
- [Study packs](../study_packs/)
- [Study plans](../study_plans/)
- [Benchmark documentation](../benchmarks/)
- [Evaluation documentation](../eval/)

A curriculum, dataset card, package, queued job, adapter-only update, mock or planned path is not proof of a full-weight training run. Require authorized data, rights clearance, exact base/checkpoint hashes, measured tensor updates, checkpoint reload and independent holdout evaluation before claiming trained or mastered.

## 5. Data science, datasets, metrics and evidence

Treat data products as governed analytical assets. Every metric needs a definition, unit, numerator, denominator, time window, source, freshness, missing-data policy and reproducible query or calculation. Preserve raw lineage and transformation versions. Separate observations, derived metrics, estimates and claims.

- [Data and knowledge documentation](../data/)
- [Study dataset documentation](../study_packs/datasets/)
- [Evaluation and benchmark records](../eval/)
- [Evidence records](../evidence/)
- [Generated reports](../reports/)
- [Scoring criteria](../scoring-criteria.md)

Generated reports must identify source revision and generation time. A report is not a canonical specification unless explicitly designated.

## 6. Security, governance, privacy, licensing and provenance

Use least privilege, fail-closed gates and explicit human approval for external side effects, paid services, production writes, publishing, outreach, account changes and financial actions. Never expose credentials or place secrets in docs, logs, prompts or generated artifacts. Private or customer data must not enter shared training without explicit scoped consent and rights clearance.

- [Repository security policy](../SECURITY.md)
- [Governance documentation](../governance/)
- [Security documentation](security/)
- [Third-party notices](../THIRD_PARTY_NOTICES.md)
- [License and rights materials](../licenses/)
- [Media Studio rights documentation](../media_studio/)

A hash proves content integrity, not signer identity. Production signing, identity, payment, consent and vault claims require their real provider-backed implementation and independent verification.

## 7. Product, revenue, payments and domain systems

Product descriptions, financial models, market estimates and UI controls must be distinguished from operating services and realized revenue. Financial or external actions require permissioned integrations, audit trails, reconciliation and explicit approval.

- [Product and capability docs](product/)
- [Money OS docs](../money_os/)
- [DreamPayments docs](../DreamPayments/)
- [Media Studio and creator systems](../media_studio/)
- [Stage system docs](../stages/)

## 8. Documentation lifecycle and consolidation standard

Each source document should have a stable path, a subject, an owner/canonical status where known, lifecycle state, source revision, last-reviewed date and links to implementation/tests/evidence where relevant. Keep two separate axes:

- **Document class:** canonical, active plan, implementation guide, generated report, historical note, or archive candidate.
- **Implementation state:** planned, documented, implemented, repository-tested, sandbox-tested, integration-tested, live-verified, or production-ready.

Do not collapse these axes. Similarity is a discovery signal, not permission to delete. Consolidate by creating a reviewed canonical synthesis that links its source set, preserves unique requirements and records unresolved conflicts. Retain originals until an owner-reviewed migration and link audit proves no information or reference is lost.

- [Documentation organization policy](NOTES_ORGANIZATION.md)
- [Documentation status standard](REPOSITORY_DOCUMENTATION_STATUS_STANDARD.md)
- [Markdown preservation rules](MARKDOWN_PRESERVATION_AND_STATUS_RULES.md)
- [Complete source inventory](KNOWLEDGE_BASE_INDEX.md)
- [Knowledge metadata manifest](knowledge-base/manifest.json)

## 9. Recommended discovery workflow for Buddy and Google

1. Search this handbook and the category index using the user intent, domain synonyms and exact identifiers.
2. Resolve the result to an exact repository-relative path from the manifest.
3. Fetch the source file and its linked canonical references; never act on a title or snippet alone.
4. Extract requirements with source path, heading, source SHA and evidence state.
5. Trace each requirement to code, tests, workflows, runtime receipts and known blockers.
6. Detect duplicate and conflicting claims; preserve both source references until reconciled.
7. Return concise answer plus direct links, confidence, freshness and explicit unknowns.

Suggested search fields: `title`, `path`, `category`, `aliases`, `tags`, `owner`, `document_class`, `implementation_state`, `source_sha`, `updated_at`, `related_paths`. Do not infer missing metadata as fact.

## 10. Source of truth and change control

The repository's current code, canonical registries, policies and exact-head verification evidence are authoritative for implementation status. Dated handoffs and generated reports are useful historical context but must be refreshed. Never auto-merge, deploy, change credentials, spend money, publish or perform other production mutations based only on documentation organization.
