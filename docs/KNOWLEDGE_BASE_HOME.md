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
