# Volume 04 — Data Science, Data Engineering, and Measurement

## Purpose

This volume defines how DreamCo treats source data, datasets, feature/metric pipelines, analytics, quality, experiment design, reproducibility, and evidence-based conclusions.

## Core data principles

- Every dataset and derived artifact has a named owner, source lineage, timestamp, schema/version, license/consent state, transformation history, and content hash.
- Separate raw/source records, normalized data, curated datasets, training splits, private holdouts, runtime telemetry, and generated reports.
- Treat missing, stale, inaccessible, partial, duplicated, or conflicting data as explicit states; never silently convert unknown into zero or success.
- Metrics require a unit, numerator, denominator, time window, cohort/population, source, freshness, and missing-data policy.
- Preserve immutable input snapshots and deterministic transformation versions for reproducibility.
- Use quality checks for schema drift, missingness, duplicates, outliers, broken joins, leakage, and distribution shift.
- A generated report is a derived artifact; it does not replace source data or prove causal impact.

## Source map

| Domain | Source anchors |
|---|---|
| Data and training resource docs | `data/`, `study_packs/datasets/`, `benchmarks/` |
| Data-foundry ownership | REPO-06 data-foundry |
| Data policy and rights | REPO-07 data governance |
| Source synchronization | REPO-05 upstream sync |
| Portfolio and repository scans | `tools/dreamco_portfolio_scan.py`, `tools/dreamco_portfolio_source_scan.py` |
| Data/quality and traceability audits | `docs/MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md`, `docs/MARKDOWN_REQUIREMENTS_AUDIT.md` |
| Daily measurements | `config/buddy-daily-distillation-measurement-contract.json`, `buddy/learning/daily_distillation_measurements.py` |
| Evaluation and benchmark catalog | `eval/`, `evals/`, `benchmarks/`, `docs/benchmarks/` |
| Evidence ledgers | `evidence/`, `reports/`, `config/generated/production-evidence-ledger.json` |
| General CSV dataset quality | `buddy/data_science/quality.py`, `config/data-science-quality-contract.example.json`, `tests/test_data_science_quality.py`, `docs/DATA_SCIENCE_RUNTIME.md` |
| Public economic observation quality | `buddy/world/data_quality.py`, `tests/test_buddy_world_data_quality.py`, `docs/DATA_SCIENCE_PRODUCTION_CONTRACT.md` |
| O*NET package-specific quality | `tools/score_data_package_dataset.py`, `config/data_package_dataset_qa_scorecard.json`, `tests/test_score_data_package_dataset.py` |
| Data rights and sale gate | `tools/license_provenance_gate.py`, `tools/build_sellable_data_package.py`, `tests/test_license_provenance_gate.py` |
| Split-manifest structural preflight | `tools/validate_buddy_dataset_splits.py` |
| Training-resource catalog | `tools/build_dreamco_training_catalog.py`, `data/dreamco_training/README.md` |
| Data quality work | Data Foundry quality contracts and the above focused validators |
| Public global intelligence and economic indicators | `buddy/world/global_intelligence_hub.py`, `buddy/world/data_quality.py`, `tests/test_global_intelligence_hub.py`, `tests/test_buddy_world_data_quality.py` |
| Data-science quality contract | `docs/DATA_SCIENCE_PRODUCTION_CONTRACT.md`; provider URLs, observation years, units, freshness, missingness and no-imputation policy |

## Recommended analytical lifecycle

1. Define the decision/question and unit of analysis.
2. Identify authoritative source systems and access scope.
3. Snapshot inputs and record exact provenance.
4. Validate schema, grain, coverage, freshness, missingness, duplicates and joins.
5. Define metric formulas and cohort/denominator rules before inspecting outcomes.
6. Separate descriptive, diagnostic, predictive and causal claims.
7. Use holdout/time-split design where leakage is possible.
8. Record code version, query/transform version, parameters, random seeds, environment and artifacts.
9. Reproduce key calculations independently.
10. Publish a report with limitations, uncertainty, data-quality warnings and links to source evidence.

## Metric and experiment standards

For each KPI record:
- canonical metric name and definition;
- unit and aggregation grain;
- numerator and denominator;
- cohort and inclusion/exclusion rules;
- time window and timezone;
- source table/API/file and extraction timestamp;
- freshness SLA and missing-data treatment;
- owner and intended decision;
- guardrail metrics and known failure modes.

For experiments, preserve hypothesis, treatment/control definition, randomization unit, sample size/power rationale, exposure window, stopping rule, primary outcome, guardrails, exclusions, analysis code, and result artifacts. Avoid causal language for observational correlations.

## Duplicate/conflict register

| Cluster | Similar records | Resolution |
|---|---|---|
| Raw data vs curated/training data | `data/`, `study_packs/datasets/`, Foundry artifacts | Preserve distinct lineage and transformations; never overwrite source records. |
| Data quality vs rights approval | REPO-06 transformations vs REPO-07 policy | Data quality cannot grant training rights; policy approval is an upstream prerequisite. |
| Benchmark score vs training receipt | `eval/`, `benchmarks/`, daily measurements | Benchmark performance does not prove weight updates; maintain independent evidence types. |
| Repository inventory vs product analytics | Portfolio scanners and operational telemetry | Different grains and questions; do not merge counts or denominators. |
| Generated reports vs source evidence | `reports/`, `evidence/`, config/generated | Generated summaries link to immutable input and tool version; do not hand-edit generated outputs. |
| Historical metric snapshots vs current dashboards | Dated reports and live dashboards | Keep timestamps and source revision; do not present stale values as current. |
| Latest economic observation vs retrieval time | World Bank observation year vs Buddy retrieval timestamp | Preserve both; classify age, retain missingness and never describe retrieval time as observation time. |

## Production data-science runtime slice

Two complementary offline quality capabilities now exist: `buddy/world/data_quality.py` assesses individual public economic observations and freshness for the Global Intelligence Hub; `buddy/data_science/quality.py` profiles general CSV datasets against a declared contract. The CSV profiler checks required-field completeness, composite-key uniqueness, malformed row shape, numeric parsing/ranges and optional timezone-aware freshness. It emits source/contract SHA-256 pins, suppresses cell values, redacts sensitive-looking columns and enforces bounded input sizes. Its example contract is `config/data-science-quality-contract.example.json`; regression tests are `tests/test_data_science_quality.py` and are wired into `make test-all`.

These profilers do not replace O*NET-specific QA, rights/provenance checks, split-manifest preflight, training evaluation or the sellable-package gate. The Data Scientist profile remains `Production ready: False`: seven other declared capabilities, authenticated adapters, tenant isolation, audit receipts, deployment telemetry and owner review remain unverified.

## Data-science acceptance gate

An analytical output is reviewable only when the source population, data contract, transformations, metric definitions, validation results, reproducibility metadata, uncertainty and limitations are inspectable. A dashboard or model score without source lineage is not sufficient.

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

PR #19622 adds the Global Intelligence Hub and observation-quality contract to this volume. The branch contribution is not production-verified until focused tests, security checks, authenticated host integration and exact-head repository CI pass.

The seven volumes are curated navigation and synthesis layers over the source corpus, not destructive concatenations. Original files, paths, Git blobs, and historical wording remain intact. A source path being listed does not mean its full contents have been audited or its claims verified. Each claim retains its source path and must be checked against current code, tests, runtime receipts, and exact tested SHA before being promoted to implementation truth.
