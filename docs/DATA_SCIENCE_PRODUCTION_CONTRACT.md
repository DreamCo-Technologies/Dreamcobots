# Data Science Production Contract for Buddy Global Intelligence

**Status:** quality-contract implementation; service integration and exact-head verification are tracked on PR #19622.

## Required data properties

Every externally sourced observation must retain:
- provider/source name and the exact HTTPS endpoint used;
- provider observation year, separate from retrieval time;
- explicit missingness and validation state;
- age/freshness disclosure without silently dropping old observations;
- a no-imputation declaration unless a separately approved and documented method is used.

## Observation quality semantics

The buddy/world/data_quality.py module defines deterministic, offline checks:
- valid: numeric finite value and valid observation year;
- incomplete: missing value or year, retained as a row;
- invalid: malformed/non-finite value or invalid/future year;
- freshness bands: fresh (0–2 years), aging (3–5 years), stale (>5 years), or unknown.

Freshness bands are disclosure conventions, not claims about provider publication schedules. They must not be used to imply that a stale value is false or that a fresh value is decision-grade.

## Production data-science controls still required

1. **Lineage:** source URL, provider, retrieval timestamp, source observation period and transformation version.
2. **Quality:** schema validation, finite numeric checks, missingness, duplicate detection, valid ranges where domain rules exist, and freshness reporting.
3. **Reproducibility:** deterministic transformations, pinned dependencies, fixture-based tests, and versioned source contracts.
4. **Statistical integrity:** no silent imputation, no mixing observation years without disclosure, no causal claims from descriptive indicators, and no ranking countries without comparable denominators/periods.
5. **Operational reliability:** provider rate-limit compliance, bounded retries/backoff, request timeouts, cache invalidation, metrics, and failure isolation.
6. **Privacy/security:** no sensitive-trait inference; family location remains consent-gated and tenant-scoped; production multi-instance storage requires reviewed shared persistence, encryption, backup and retention controls.

## Verification boundary

Offline quality tests are deterministic and do not prove upstream availability, legal reuse rights, completeness of provider data, or production deployment safety. All such claims require separate evidence.


## General dataset quality (separate from observation quality)

The Global Intelligence observation validator is intentionally record-oriented. General tabular datasets use the complementary offline profiler at `buddy/data_science/quality.py` with contract schema `dreamco.data_quality_contract.v1`.

- Example: `config/data-science-quality-contract.example.json`.
- Regression tests: `tests/test_data_science_quality.py`.
- Operator guide: `docs/DATA_SCIENCE_RUNTIME.md`.
- Required CI target: `make test-data-science`, included by `make test-all`.

The CSV profiler checks declared required-field completeness, composite primary-key uniqueness, row shape, numeric parseability/ranges and optional timezone-aware freshness. It emits source/contract hashes and value-redacted summaries. It is offline, bounded and read-only. It is not a substitute for provider observation validation, rights/consent review, training-split isolation, model evaluation, authenticated connectors or production release approval.

## Data Scientist agent status

`bots/data-scientist.md` remains `Production ready: False`. The two quality components are narrow offline capabilities, not an end-to-end data science service. Model building, prediction, feature engineering, experiment analysis, anomaly detection, visualization/report automation, authenticated data adapters, tenant isolation, audit receipts and deployment telemetry require separate implementations and evidence.
