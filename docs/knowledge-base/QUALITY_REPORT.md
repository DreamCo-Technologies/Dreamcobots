# Markdown Knowledge-Base Quality Report

## Snapshot

| Measure | Result |
|---|---:|
| Tracked Markdown documents | 2,004 |
| Primary categories | 18 |
| Exact duplicate-content groups | 3 |
| Documents in classification review | 18 (0.9%) |
| Documents with evidence status `not_assessed` | 2,004 (100%) |
| Source snapshot | `f6cbea3feb808a737d30c181f940ecc7c1197f47` |

## Category distribution

| Domain | Documents | Share |
|---|---:|---:|
| Agents & Specialist Fleet | 1,173 | 58.5% |
| Training, Curriculum & Learning | 186 | 9.3% |
| Reference & Knowledge Library | 164 | 8.2% |
| Architecture & Governance | 81 | 4.0% |
| Reports, Audits & Evidence | 71 | 3.5% |
| Benchmarks & Evaluation | 52 | 2.6% |
| AI Models & Research | 50 | 2.5% |
| Product, UX & Web Experience | 43 | 2.1% |
| Data Engineering & Analytics | 32 | 1.6% |
| Infrastructure & DevOps | 32 | 1.6% |
| Strategy, Roadmaps & Delivery | 24 | 1.2% |
| Media & Creative Systems | 20 | 1.0% |
| Commercial, Finance & Payments | 16 | 0.8% |
| Integrations, APIs & Platform | 14 | 0.7% |
| Quality Engineering & Testing | 10 | 0.5% |
| Security, Trust & Compliance | 9 | 0.4% |
| Operations & Observability | 9 | 0.4% |
| Needs Classification Review | 18 | 0.9% |

Percentages are rounded to one decimal place and may not sum to exactly 100%.

## Data-quality interpretation

1. **High class imbalance:** Agents & Specialist Fleet contains 58.5% of the corpus and is over six times larger than the next category. This is a review signal, not proof that the distribution is wrong.
2. **Artifact type is being conflated with subject domain:** `bot-profile` and `agent-instructions` describe document form or ownership, not necessarily the subject matter. A bot about statistical experimentation, trading risk, animation, or education should retain its artifact type while being discoverable under the relevant subject domain.
3. **Data-science coverage may be understated:** the 32-document Data Engineering & Analytics category is path/title-derived. Dataset cards, feature engineering, metrics, experiment design, statistical methods, telemetry, and analytics bot profiles may be assigned elsewhere.
4. **Evidence is intentionally unassessed:** 100% of records remain `not_assessed`. A document's presence, title, or profile text does not prove that a capability, dataset, model, test, or deployment exists.
5. **Duplicates are review candidates only:** three exact-blob groups are surfaced. No duplicate is deleted or merged automatically.

## Recommended next classification pass

- Keep `artifact_type`, `division`, `lifecycle_intent`, `evidence_status`, and `subject_domain` as separate dimensions.
- Classify bot profiles using their Description, Capabilities, and Target Users sections—not the `bots/` path alone.
- Add explicit data-science subtopics: data engineering, analytics/BI, experimentation and causal inference, statistics, feature engineering, data quality, evaluation, and model monitoring.
- Add confidence scores and matched classification evidence; route low-confidence and conflicting matches to human review.
- Review a stratified sample from the dominant category and all 18 current review-queue records before changing primary assignments.

## Reproducibility and validation

The catalog records source paths, Git blob hashes, byte sizes, and the exact source commit. Run:

```bash
python -m unittest tests.test_markdown_knowledge_base
python -m unittest tests.test_markdown_knowledge_base_validator
python scripts/validate_markdown_knowledge_base.py
```

The validator checks source-tree provenance, current tracked-file coverage, blob sizes, category counts, category links, evidence defaults, and completeness of duplicate groups. It does not claim semantic review of all 2,004 document bodies.
