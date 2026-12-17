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
| Dedicated Data Science specialist | [dreamco-data-science](https://github.com/DreamCo-Technologies/dreamco-data-science), `src/dreamco_data_science/`, manifest `.dreamco/capability.json`, adapter PR #9 |
| Data policy and rights | REPO-07 data governance |
| Source synchronization | REPO-05 upstream sync |
| Portfolio and repository scans | `tools/dreamco_portfolio_scan.py`, `tools/dreamco_portfolio_source_scan.py` |
| Data/quality and traceability audits | `docs/MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md`, `docs/MARKDOWN_REQUIREMENTS_AUDIT.md` |
| Daily measurements | `config/buddy-daily-distillation-measurement-contract.json`, `buddy/learning/daily_distillation_measurements.py` |
| Evaluation and benchmark catalog | `eval/`, `evals/`, `benchmarks/`, `docs/benchmarks/` |
| Evidence ledgers | `evidence/`, `reports/`, `config/generated/production-evidence-ledger.json` |
| Data quality work | [Data quality workflow](../../tools/) and the Data Foundry quality contracts |
| Public global intelligence and economic indicators | `buddy/world/global_intelligence_hub.py`, `buddy/world/data_quality.py`, `buddy/world/private_data_crypto.py`, `buddy/api/world_hub_router.py`, `scripts/rotate_buddy_private_data_keys.py`, `tests/test_global_intelligence_hub.py`, `tests/test_buddy_world_data_quality.py`, `tests/test_world_hub_router.py`, `tests/test_world_private_data_crypto.py` |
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

## Dedicated specialist runtime and evidence

The canonical general-purpose data-science implementation lives in `DreamCo-Technologies/dreamco-data-science`, not a duplicate module in Dreamcobots. Its main branch provides bounded dataset profiling, descriptive statistics/quantiles, Pearson correlation, split-integrity checks and HMAC envelope support. PR #9 adds six strict signed Buddy operations: dataset profile, numeric summary, Pearson correlation, split-integrity validation, Welch group comparison and IQR anomaly detection. It adds exact-commit pinning, expiry, separate task/result HMAC keys, host approval callback, persistent replay callback and signed aggregate results. Data Science CI passed on current PR head `25127b14444ac76fb54c832ee7011d7e8f87428b`, including contract-consistency tests. Buddy Specialist Repository Intake passed on current PR head only through its `pull_request` path; it did not receive a `repository_dispatch` task or execute the adapter. The two later PR commits are documentation/contract-only. PR #9 remains under review. The specialist manifest remains `implemented_unverified` and the central lifecycle remains `discovered` until a real authenticated Buddy host invokes the adapter in a sandbox and records a verifiable receipt.

## Data Scientist capability status

| Capability | Evidence state | Boundary |
|---|---|---|
| Dataset profiling and schema/missingness/duplicate checks | Main-branch offline library | Aggregate summaries only; rights/privacy approval remains separate |
| Descriptive statistics and quantiles | Main-branch offline library | Deterministic calculations; no causal claim |
| Pearson correlation | Main-branch offline library | Association only; not causality |
| Train/validation/test split integrity | Main-branch offline library | ID-overlap check; not proof of holdout custody |
| Sensitive-field redaction and bounded profile ingestion | PR #9 review branch; code/test CI passed | Header heuristics are not a substitute for owner-declared sensitivity classification |
| Welch two-sample group comparison | PR #9 review branch; code/test CI passed | Reports a two-sided p-value; does not verify randomization or justify causal claims |
| IQR anomaly detection | PR #9 review branch; code/test CI passed | Returns fences and bounded row positions, not source values; does not model seasonality or drift |
| Predictive model building and model promotion | Not implemented/verified | Requires train/evaluation pipelines, model registry, protected holdouts and independent evidence |
| Feature engineering and point-in-time leakage controls | Not implemented/verified | Requires feature contracts and temporal leakage tests |
| Full A/B experiment design and power analysis | Not implemented/verified | Welch comparison alone is not a complete experiment workflow |
| Visualization and automated reporting | Not implemented/verified | Requires rendering, accessibility, reproducibility and export controls |
| Authenticated data connectors and production runtime | Blocked pending host integration | Requires authenticated principal, persistent replay protection, separate HMAC keys, tenant isolation, audit receipts and sandbox/deployment evidence |

The specialist PR's intake workflow passing on a pull-request event is repository intake evidence only; it is not a repository-dispatch receipt or capability execution. The Data Scientist profile therefore remains `Production ready: False`.

## Incremental specialist provenance — 2026-12-17

The dedicated Data Science specialist details above were reconciled against these exact source revisions:

- Specialist repository: `DreamCo-Technologies/dreamco-data-science`.
- Main baseline and merged manifest/foundation PR #8: `c24ee99285bcae6ca5dbd8c16c80d4a6d8ae483b` (merge commit and current main SHA at verification time).
- Adapter implementation review: [PR #9](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/9), head `25127b14444ac76fb54c832ee7011d7e8f87428b`, still open/draft and not merged.
- Exact-head Data Science CI: run [49950180796](https://github.com/DreamCo-Technologies/dreamco-data-science/actions/runs/49950180796), conclusion `success`.
- Exact-head Buddy Specialist Repository Intake: run [49950180781](https://github.com/DreamCo-Technologies/dreamco-data-science/actions/runs/49950180781), conclusion `success`, event `pull_request`. This validates repository intake only; no `repository_dispatch` task was received and no adapter operation was executed.
- The current specialist capability manifest pins its last code/test verification to `13e9d52fd7ab50e4100ff1c89eee8e6945aaae50`; the current head also passed Data Science CI after documentation/manifest updates and the contract-consistency test.
- Central registry/docs reconciliation is reviewed in Dreamcobots PR #19634. The central registry remains `manifest_merged_unverified` with `runtime_verified=false`.

These records prove source identity and CI results only. They do not prove authenticated Buddy invocation, persistent replay protection, production data access, deployment, or production readiness.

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

PR #19622 added the first Global Intelligence Hub and observation-quality implementation. PR #19671 adds AES-256-GCM private-data envelopes, key rotation, retention, provider throttling and authenticated route tests. PR #9 in `DreamCo-Technologies/dreamco-data-science` adds a separate authenticated analytics runtime. The specialist CI passed on its recorded exact head; the Global Hub hardening branch's exact-head CI and the specialist's central host integration remain unverified.

The seven volumes are curated navigation and synthesis layers over the source corpus, not destructive concatenations. Original files, paths, Git blobs, and historical wording remain intact. A source path being listed does not mean its full contents have been audited or its claims verified. Each claim retains its source path and must be checked against current code, tests, runtime receipts, and exact tested SHA before being promoted to implementation truth.
