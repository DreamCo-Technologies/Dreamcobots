# Markdown Knowledge-Base Quality Report

## Snapshot

| Measure | Result |
|---|---:|
| Tracked source Markdown documents | 2,041 |
| Primary categories | 18 |
| Exact duplicate-content groups | 3 |
| Documents in classification review | 18 (0.9%) |
| Documents with evidence status `not_assessed` | 2,041 (100%) |
| Source snapshot | `2305f1c75ba82a60bf4f19d4a77b5b81039f735b` |

## Category distribution

| Domain | Documents | Share |
|---|---:|---:|
| Agents & Specialist Fleet | 1,174 | 57.5% |
| Training, Curriculum & Learning | 189 | 9.3% |
| Reference & Knowledge Library | 172 | 8.4% |
| Architecture & Governance | 85 | 4.2% |
| Reports, Audits & Evidence | 74 | 3.6% |
| Benchmarks & Evaluation | 52 | 2.5% |
| AI Models & Research | 51 | 2.5% |
| Product, UX & Web Experience | 43 | 2.1% |
| Data Engineering & Analytics | 37 | 1.8% |
| Infrastructure & DevOps | 34 | 1.7% |
| Strategy, Roadmaps & Delivery | 24 | 1.2% |
| Commercial, Finance & Payments | 22 | 1.1% |
| Media & Creative Systems | 20 | 1.0% |
| Needs Classification Review | 18 | 0.9% |
| Integrations, APIs & Platform | 14 | 0.7% |
| Security, Trust & Compliance | 12 | 0.6% |
| Operations & Observability | 10 | 0.5% |
| Quality Engineering & Testing | 10 | 0.5% |

Percentages are rounded to one decimal place and may not sum to exactly 100%.

## Data-quality interpretation

1. **High class imbalance:** the largest category contains 1,174 of 2,041 documents (57.5%). This is a review signal, not proof that the distribution is wrong.
2. **Artifact type is separate from subject domain:** a bot profile or agent instruction describes document form/ownership, not necessarily subject matter. Data science, analytics, model evaluation, trading, or education content should remain discoverable by subject-domain tags even when its artifact type is a profile.
3. **Data-science coverage requires content review:** the Data Engineering & Analytics category currently contains 37 documents (1.8%). This is a path/title-derived first pass; dataset cards, feature engineering, metrics, experiment design, statistical methods, telemetry, and analytics material may be classified elsewhere.
4. **Evidence is intentionally unassessed:** 100% of records remain `not_assessed`. A document's presence, title, or profile text does not prove that a capability, dataset, model, test, or deployment exists.
5. **Duplicates are review candidates only:** 3 exact-blob groups are surfaced. No duplicate is deleted or merged automatically.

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
