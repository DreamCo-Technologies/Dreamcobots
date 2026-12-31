# Markdown Knowledge Taxonomy

## Purpose

This taxonomy organizes the repository's Markdown corpus as a governed knowledge base. It separates subject domain from artifact type, intended lifecycle stage, and evidence status so documentation can support discovery, analytics, engineering traceability, and audits.

## Primary domains

| Category key | Domain | Scope | Documents |
|---|---|---|---:|
| `architecture-governance` | Architecture & Governance | System architecture, technical decisions, policies, engineering standards, and repository-wide governance. | 85 |
| `agents-bot-fleet` | Agents & Specialist Fleet | Bot profiles, agent instructions, specialist roles, division identities, and orchestration contracts. | 1,174 |
| `data-analytics` | Data Engineering & Analytics | Data sources, schemas, analytics, metrics, telemetry, pipelines, and data quality. | 37 |
| `models-ai-research` | AI Models & Research | Model architecture, model providers, AI research, model strategy, and technical research. | 51 |
| `training-education` | Training, Curriculum & Learning | Bootcamp materials, courses, study packs, curricula, learning paths, and knowledge transfer. | 191 |
| `benchmarks-evaluation` | Benchmarks & Evaluation | Benchmark suites, evaluations, scoring, model comparisons, and reproducibility. | 52 |
| `security-trust-compliance` | Security, Trust & Compliance | Security, privacy, consent, governance controls, licensing, legal obligations, and risk. | 12 |
| `integrations-platform` | Integrations, APIs & Platform | APIs, adapters, connectors, external services, platform contracts, and interoperability. | 14 |
| `infrastructure-devops` | Infrastructure & DevOps | CI/CD, workflows, deployment, build systems, runtime, hosting, and developer operations. | 33 |
| `quality-testing` | Quality Engineering & Testing | Test plans, QA, validation, acceptance criteria, regression, and reliability engineering. | 10 |
| `operations-observability` | Operations & Observability | Runbooks, incidents, monitoring, support, maintenance, operational procedures, and SRE. | 10 |
| `commercial-finance` | Commercial, Finance & Payments | Business operations, revenue, pricing, finance, payments, contracts, and marketplace operations. | 22 |
| `media-creative` | Media & Creative Systems | Audio, video, image, creator tools, media pipelines, and creative production. | 20 |
| `product-experience` | Product, UX & Web Experience | Product requirements, interfaces, accessibility, websites, user journeys, and client experience. | 43 |
| `strategy-planning` | Strategy, Roadmaps & Delivery | Strategic plans, roadmaps, proposals, milestones, initiatives, and delivery sequencing. | 24 |
| `reports-evidence` | Reports, Audits & Evidence | Generated reports, audit findings, evidence records, status summaries, and decision support. | 76 |
| `reference-knowledge` | Reference & Knowledge Library | Reference material, source notes, historical context, and general knowledge documents. | 172 |
| `other-review` | Needs Classification Review | Documents whose path and title do not provide enough signal for a confident primary-domain assignment. | 120 |

## Metadata dimensions

- **Primary domain (category):** one controlled category from the table above.
- **Artifact type (artifact_type):** what the document is, such as bot profile, specification, curriculum, benchmark, report, or runbook.
- **Documentation lifecycle intent:** the stage the document primarily supports: design, build, validate, operate, govern, learn, report, or reference. This is inferred from location and title; it is not a project status.
- **Evidence status:** initialized to `not_assessed`. A document's existence is not proof that an implementation, test, dataset, model, or deployment exists.
- **Tags:** normalized filename/path tokens for filtering and search.
- **Provenance:** source path, Git blob SHA, and byte size.

## Classification and governance rules

1. Original Markdown files remain at their current paths in this first pass. Category pages link to source documents rather than moving them, preserving existing relative links, automation paths, bot registries, and external references.
2. Every tracked Markdown file outside `docs/knowledge-base/` appears exactly once in `catalog.json` and exactly once in a primary category index.
3. Classification is deterministic and based on repository path and filename rules (`repository_path_and_filename_rules_v1`); it is a first-pass assignment, not semantic review of every document's body.
4. `other-review` is an explicit review queue, not a hidden miscellaneous bucket. New documents with insufficient path/title signals are routed there.
5. Duplicate blob hashes are flagged for review. Do not delete or merge duplicates until canonical ownership, inbound links, and differing context have been checked.
6. Preserve historical and reference documents. Retire or supersede them with explicit metadata and links; do not silently delete them.
7. Actionable requirements must be traceable through: source document → requirement → capability → implementation → test → evidence → deployment. Never infer completion from prose alone.
8. Do not claim live execution, trained weights, production integrations, or passing tests without independently inspectable evidence.

## Updating the catalog

Run `python scripts/build_markdown_knowledge_base.py` after Markdown additions, deletions, or renames. The generator preserves existing classifications, routes unknown new documents to `other-review`, and fails closed on source removals until they are reviewed. Run it in `--check` mode in CI to prove the committed catalog and indexes match the source snapshot.
