# Data Science Production Contract for Buddy Global Intelligence

**Status:** observation-quality code is merged; Global Intelligence privacy/provider hardening is in PR #19671; the separate Data Science specialist HTTP runtime is in `DreamCo-Technologies/dreamco-data-science` PR #9. Neither production host integration nor model training is verified.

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


## Dedicated Data Science specialist

General-purpose dataset profiling and descriptive analytics are owned by [DreamCo-Technologies/dreamco-data-science](https://github.com/DreamCo-Technologies/dreamco-data-science), not duplicated in the Global Intelligence observation-quality module.

The specialist PR #9 implementation includes:
- Bounded dataset profiling with sensitive-column suppression.
- Six signed, allowlisted read-only operations: dataset profile, numeric summary, Pearson correlation, train/validation/test split-integrity validation, Welch group comparison and IQR anomaly detection.
- Strict task/result schemas, exact source SHA binding, HMAC task verification and result signing, per-invocation host approval, nonce replay protection, and signed result lineage.
- An authenticated FastAPI execution router at `/internal/v1/data-science/execute`.
- A streaming 32 KiB request limit, strict JSON parsing, and an atomic SQLite nonce store for single-host execution; multi-instance deployments require a shared database-backed nonce consumer.
- Approval-policy context contains task metadata and the input hash, not raw dataset rows.

**Exact-head evidence:** Data Science CI [run #49984823391](https://github.com/DreamCo-Technologies/dreamco-data-science/actions/runs/49984823391) and Buddy Specialist Repository Intake [run #49984823402](https://github.com/DreamCo-Technologies/dreamco-data-science/actions/runs/49984823402) passed on PR #9 head `2f2d43b209982c6736797f8e3deac9be63842e6e`. Subsequent changes to the manifest/evidence metadata are not runtime receipts.

**Production boundary:** Dreamcobots has not mounted or invoked the specialist router. The capability remains `implemented_unverified`; `runtime_verified=false`. Host authentication, managed HMAC key configuration, approval policy, exact deployed source SHA and a sandbox execution receipt are still absent. The adapter does not train models, update weights/checkpoints, access external datasets, export private rows, or write production records. Dataset rights approval and model training/evaluation remain separate workflows.

The observation-level validator in `buddy/world/data_quality.py` remains a separate component. It validates source observations; it does not replace the specialist's dataset-level profiling and statistical methods.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/world/data_quality.py](../buddy/world/data_quality.py); focused test: [tests/test_buddy_world_data_quality.py](../tests/test_buddy_world_data_quality.py).
