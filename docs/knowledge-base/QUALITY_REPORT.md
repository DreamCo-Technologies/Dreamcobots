# Markdown Knowledge-Base Quality Report

## Snapshot

| Measure | Result |
|---|---:|
| Tracked source Markdown documents | 2,223 |
| Primary categories | 18 |
| Exact duplicate-content groups | 2 |
| Documents in classification review | 192 (8.6%) |
| Documents with evidence status `not_assessed` | 2,223 (100%) |
| Source snapshot | `cc9346c0748de47e54f34f2a7f68bf689ee5a40b` |

## Category distribution

| Domain | Documents | Share |
|---|---:|---:|
| Agents & Specialist Fleet | 1,174 | 52.8% |
| Training, Curriculum & Learning | 194 | 8.7% |
| Needs Classification Review | 192 | 8.6% |
| Reference & Knowledge Library | 172 | 7.7% |
| Architecture & Governance | 85 | 3.8% |
| Reports, Audits & Evidence | 76 | 3.4% |
| Benchmarks & Evaluation | 52 | 2.3% |
| AI Models & Research | 51 | 2.3% |
| Product, UX & Web Experience | 43 | 1.9% |
| Data Engineering & Analytics | 37 | 1.7% |
| Infrastructure & DevOps | 35 | 1.6% |
| Strategy, Roadmaps & Delivery | 24 | 1.1% |
| Commercial, Finance & Payments | 22 | 1.0% |
| Media & Creative Systems | 20 | 0.9% |
| Integrations, APIs & Platform | 14 | 0.6% |
| Security, Trust & Compliance | 12 | 0.5% |
| Operations & Observability | 10 | 0.4% |
| Quality Engineering & Testing | 10 | 0.4% |

Percentages are rounded to one decimal place and may not sum to exactly 100%.

## Data-quality interpretation

1. **High class imbalance:** the largest category contains 1,174 of 2,223 documents (52.8%). This is a review signal, not proof that the distribution is wrong.
2. **Artifact type is separate from subject domain:** a bot profile or agent instruction describes document form/ownership, not necessarily subject matter. Data science, analytics, model evaluation, trading, or education content should remain discoverable by subject-domain tags even when its artifact type is a profile.
3. **Data-science coverage requires content review:** the Data Engineering & Analytics category currently contains 37 documents (1.7%). This is a path/title-derived first pass; dataset cards, feature engineering, metrics, experiment design, statistical methods, telemetry, and analytics material may be classified elsewhere.
4. **Evidence is intentionally unassessed:** 100% of records remain `not_assessed`. A document's presence, title, or profile text does not prove that a capability, dataset, model, test, or deployment exists.
5. **Duplicates are review candidates only:** 2 exact-blob groups are surfaced. No duplicate is deleted or merged automatically.

## Recommended next classification pass

- Keep `artifact_type`, `division`, `lifecycle_intent`, `evidence_status`, and `subject_domain` as separate dimensions.
- Classify bot profiles using their Description, Capabilities, and Target Users sections—not the `bots/` path alone.
- Add explicit data-science subtopics: data engineering, analytics/BI, experimentation and causal inference, statistics, feature engineering, data quality, evaluation, and model monitoring.
- Add confidence scores and matched classification evidence; route low-confidence and conflicting matches to human review.
- Review a stratified sample from the dominant category and all current review-queue records before changing primary assignments.

## Reproducibility and validation

The catalog records source paths, Git blob hashes, byte sizes, and the exact source commit. Run:

```bash
python scripts/build_markdown_knowledge_base.py
python -m unittest tests.test_markdown_knowledge_base
python -m unittest tests.test_markdown_knowledge_base_validator
python scripts/validate_markdown_knowledge_base.py
```

The validator checks source-tree provenance, current tracked-file coverage, blob sizes, category counts, category links, evidence defaults, and completeness of duplicate groups. It does not claim semantic review of all source document bodies.
