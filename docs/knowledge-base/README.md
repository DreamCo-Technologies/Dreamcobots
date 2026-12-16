# DreamCo Markdown Knowledge Base

This is the navigational and analytical index for the repository's Markdown corpus.

- [Taxonomy and governance rules](TAXONOMY.md)
- [Machine-readable document catalog](catalog.json)
- [Classification distribution and data-quality report](QUALITY_REPORT.md)

## Corpus snapshot

| Measure | Value |
|---|---:|
| Markdown files indexed | 2004 |
| Repository tree entries scanned | 8224 |
| Distinct primary domains | 18 |
| Duplicate-content groups flagged | 3 |
| Documents awaiting classification review | 18 |

## Browse by domain

- [Architecture & Governance](categories/architecture-governance.md) — 81 documents
- [Agents & Specialist Fleet](categories/agents-bot-fleet.md) — 1173 documents
- [Data Engineering & Analytics](categories/data-analytics.md) — 32 documents
- [AI Models & Research](categories/models-ai-research.md) — 50 documents
- [Training, Curriculum & Learning](categories/training-education.md) — 186 documents
- [Benchmarks & Evaluation](categories/benchmarks-evaluation.md) — 52 documents
- [Security, Trust & Compliance](categories/security-trust-compliance.md) — 9 documents
- [Integrations, APIs & Platform](categories/integrations-platform.md) — 14 documents
- [Infrastructure & DevOps](categories/infrastructure-devops.md) — 32 documents
- [Quality Engineering & Testing](categories/quality-testing.md) — 10 documents
- [Operations & Observability](categories/operations-observability.md) — 9 documents
- [Commercial, Finance & Payments](categories/commercial-finance.md) — 16 documents
- [Media & Creative Systems](categories/media-creative.md) — 20 documents
- [Product, UX & Web Experience](categories/product-experience.md) — 43 documents
- [Strategy, Roadmaps & Delivery](categories/strategy-planning.md) — 24 documents
- [Reports, Audits & Evidence](categories/reports-evidence.md) — 71 documents
- [Reference & Knowledge Library](categories/reference-knowledge.md) — 164 documents
- [Needs Classification Review](categories/other-review.md) — 18 documents

## Important interpretation

This is a **path- and filename-derived first-pass classification**. It does not claim that all documents have been semantically read, that their requirements are implemented, or that their evidence is verified. The catalog records each source path and Git blob SHA so later audits can detect changes and preserve provenance.

## Validation

Run the repository-backed provenance and index checks from the repository root:

```bash
python -m unittest tests.test_markdown_knowledge_base
python -m unittest tests.test_markdown_knowledge_base_validator
python scripts/validate_markdown_knowledge_base.py
```

The validator checks source commit/tree identity, all tracked Markdown paths, blob hashes and sizes, category counts and links, evidence-status defaults, and duplicate groups. The quality report documents current category imbalance and the need for a semantic classification pass.
