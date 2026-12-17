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


## Dedicated Data Science specialist

General-purpose dataset profiling and descriptive analytics are owned by [DreamCo-Technologies/dreamco-data-science](https://github.com/DreamCo-Technologies/dreamco-data-science), not duplicated in the Global Intelligence observation-quality module. The specialist's main branch contains the profiler, bounded numeric analytics, Pearson correlation, and split-integrity checks. PR #9 adds six signed allowlisted operations: dataset profile, numeric summary, Pearson correlation, split-integrity validation, Welch group comparison and IQR anomaly detection. Data Science CI and the Buddy Specialist Repository Intake PR-path both passed on current specialist PR #9 head `25127b14444ac76fb54c832ee7011d7e8f87428b`. The intake event was `pull_request`; it did not receive a `repository_dispatch` task or execute the adapter.

The adapter still requires central Buddy host integration with an authenticated approval verifier, persistent atomic nonce store, separate managed task/result HMAC key rotation, exact-commit pinning, and a sandbox receipt. It is not yet runtime-verified or production-ready. The observation-level validator in `buddy/world/data_quality.py` remains a separate component.
