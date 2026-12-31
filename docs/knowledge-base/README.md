# DreamCo Markdown Knowledge Base

This is the navigational and analytical index for the repository's Markdown corpus.

- [Taxonomy and governance rules](TAXONOMY.md)
- [Machine-readable document catalog](catalog.json)
- [Classification distribution and data-quality report](QUALITY_REPORT.md)

## Corpus snapshot

| Measure | Value |
|---|---:|
| Markdown files indexed | 2,156 |
| Repository tracked files scanned | 8,494 |
| Primary categories | 18 |
| Duplicate-content groups flagged | 2 |
| Documents awaiting classification review | 127 |
| Source snapshot | `e1efb0cbee3d60ed960d54732a13ced313d73dfa` |

## Browse by domain

- [Architecture & Governance](categories/architecture-governance.md) — 85 documents
- [Agents & Specialist Fleet](categories/agents-bot-fleet.md) — 1,174 documents
- [Data Engineering & Analytics](categories/data-analytics.md) — 37 documents
- [AI Models & Research](categories/models-ai-research.md) — 51 documents
- [Training, Curriculum & Learning](categories/training-education.md) — 193 documents
- [Benchmarks & Evaluation](categories/benchmarks-evaluation.md) — 52 documents
- [Security, Trust & Compliance](categories/security-trust-compliance.md) — 12 documents
- [Integrations, APIs & Platform](categories/integrations-platform.md) — 14 documents
- [Infrastructure & DevOps](categories/infrastructure-devops.md) — 34 documents
- [Quality Engineering & Testing](categories/quality-testing.md) — 10 documents
- [Operations & Observability](categories/operations-observability.md) — 10 documents
- [Commercial, Finance & Payments](categories/commercial-finance.md) — 22 documents
- [Media & Creative Systems](categories/media-creative.md) — 20 documents
- [Product, UX & Web Experience](categories/product-experience.md) — 43 documents
- [Strategy, Roadmaps & Delivery](categories/strategy-planning.md) — 24 documents
- [Reports, Audits & Evidence](categories/reports-evidence.md) — 76 documents
- [Reference & Knowledge Library](categories/reference-knowledge.md) — 172 documents
- [Needs Classification Review](categories/other-review.md) — 127 documents

## Important interpretation

This is a **path- and filename-derived first-pass classification**. It does not claim that all documents have been semantically read, that their requirements are implemented, or that their evidence is verified. The catalog records each source path and Git blob SHA so later audits can detect changes and preserve provenance. Every document remains `not_assessed` until independently reviewed.

## Preservation and governance

Original Markdown files remain at their current paths. Category pages link to source documents rather than moving them, preserving relative links, registry paths, workflow references, and automation contracts. Duplicate groups are review candidates only; nothing is deleted or merged automatically.

## Validation

Run the repository-backed provenance and index checks from the repository root:

```bash
python scripts/build_markdown_knowledge_base.py
python -m unittest tests.test_markdown_knowledge_base
python -m unittest tests.test_markdown_knowledge_base_validator
python scripts/validate_markdown_knowledge_base.py
```

The validator checks source commit/tree identity, all tracked Markdown paths, blob hashes and sizes, category counts and links, evidence-status defaults, and duplicate groups. The quality report documents class imbalance and where content-based semantic review is still needed.
