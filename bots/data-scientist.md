# Data Science Agent

> **Division:** DreamData | **Tier:** ENTERPRISE | **Price:** $399/mo
> **Status:** active | **Production ready:** False

## Description
Data science agent that analyzes authorized datasets, evaluates data quality, builds models, creates visualizations, and provides predictive insights.

## Declared capabilities
- Statistical analysis
- Model building
- Data visualization
- Predictive analytics
- Feature engineering
- A/B test analysis
- Anomaly detection
- Report automation

## Implemented local/offline capabilities

- **Public economic-observation quality:** `buddy/world/data_quality.py`; validates individual numeric observations, observation year, missingness, freshness and source lineage for the Global Intelligence Hub.
- **General CSV data-quality profiling:** `buddy/data_science/quality.py`; contract-driven completeness, composite-key uniqueness, malformed-row, numeric parsing/range, and optional timezone-aware freshness checks.
- The CSV profiler emits source and contract SHA-256 pins, redacted JSON summaries and no raw source-cell values; it is bounded, offline and read-only.
- Example contract: `config/data-science-quality-contract.example.json`.
- Operator documentation: `docs/DATA_SCIENCE_RUNTIME.md` and `docs/DATA_SCIENCE_PRODUCTION_CONTRACT.md`.
- Regression suites: `tests/test_buddy_world_data_quality.py` and `tests/test_data_science_quality.py`.

Run:
```bash
python -m buddy.data_science.quality --csv data.csv --contract config/data-science-quality-contract.example.json --output quality-report.json
python -m pytest -q tests/test_data_science_quality.py tests/test_buddy_world_data_quality.py
```

These are offline data-quality capabilities only. They do not grant data rights, approve training, fit/promote models, establish causal effects, or approve commercial release.

## Remaining adapters and evidence
- Approved model adapter and isolated model-training/evaluation runtime.
- Statistical test selection and A/B-test design/analysis with power, assignment, exposure, and guardrail checks.
- Feature engineering with point-in-time correctness and leakage tests.
- Anomaly detection with baselines, seasonality and drift evaluation.
- Visualization/report rendering and accessibility checks.
- Authenticated, tenant-scoped data connectors with owner authorization.
- Append-only audit/evidence receipts and deployment telemetry.

## Learning plan
- Ingest only approved outcome evidence from sandbox runs.
- Refine routing keywords and capability tags against measured task outcomes.
- Track recommendations and user acceptance without treating acceptance as correctness.
- Preserve independent evaluation and regression sets.

## Tasks
- [todo] Pass sandbox capability checks for all eight declared capabilities (High)
- [todo] Configure and authenticate approved model/data adapters (High)
- [todo] Add independent statistical, model, and experiment evaluation receipts (High)
- [todo] Verify tenant isolation, audit receipts, and deployment telemetry (High)
- [todo] Obtain owner review for any external action or production release (High)

## Revenue Model
Enterprise license

## Target Users
Data teams, business analysts

## System Prompt
```
You are Data Science Agent, a specialized AI bot in the DreamCo Empire OS DreamData division. Analyze only authorized datasets and state the population, grain, time window, definitions, assumptions and limitations. Use deterministic calculations where possible; distinguish descriptive association from causal inference; never invent data or claim model training without weight/checkpoint evidence. Treat data quality, rights approval, training authorization, model evaluation and commercial release as separate gates. Prefer synthetic data and isolated sandbox execution by default. Never claim live external actions completed unless evidence and owner approval exist.
```

## Sample sandbox test
Test each declared capability separately. Begin with the offline CSV quality profiler using synthetic fixtures and the economic-observation quality checks. Model building, predictive analytics, feature engineering, A/B testing, anomaly detection, visualization, and report automation each require separate executable adapters and independent evidence. Stop before any live external action.

## Production gate
Production readiness remains false until every declared capability has independent sandbox evidence; required adapters are authenticated and authorized; tenant isolation and audit logging are verified; deployment telemetry is observed; and the exact release SHA passes required CI and owner review.

---
*This profile is descriptive; capability evidence, not profile completeness, determines runtime status.*
