# Data Science Agent

> **Division:** DreamData | **Tier:** ENTERPRISE | **Price:** $399/mo
> **Status:** active | **Production ready:** False

## Purpose
The Data Science Agent provides governed dataset analysis, reproducible descriptive analytics, and evidence-backed statistical work. It is an orchestrated specialist, not a separate autonomous orchestrator.

## Canonical implementation
- Specialist repository: [DreamCo-Technologies/dreamco-data-science](https://github.com/DreamCo-Technologies/dreamco-data-science)
- Main-branch implementation: src/dreamco_data_science/profile.py (planned — not in the repository yet), src/dreamco_data_science/analytics.py (planned — not in the repository yet).
- Signed Buddy adapter under review: [PR #9](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/9), src/dreamco_data_science/adapter.py (planned — not in the repository yet).
- Capability manifest: `.dreamco/capability.json`.
- Task/result contracts: contracts/specialist-task.v1.schema.json (planned — not in the repository yet), contracts/specialist-result.v1.schema.json (planned — not in the repository yet).
- Central registry: `config/specialist-repository-registry.json`, capability ID `dreamco.data_science`.

## Main-branch offline capabilities
- Dataset schema, missingness and duplicate profiling.
- Bounded finite numeric validation, descriptive summaries and quantiles.
- Pearson correlation with constant-input guards.
- Train/validation/test split-integrity checks.
- Legacy HMAC envelope signing/verification.

## PR #9 review-branch additions
- Required-field completeness and sensitive-field summary suppression.
- Welch two-sample group comparison reports a two-sided p-value but never certifies randomization or causality.
- IQR anomaly detection returns bounded row positions and fences, not source values.
- Bounded profile ingestion and strict task/result JSON contracts.
- Six allowlisted signed task operations: dataset profile, numeric summary, Pearson correlation, split-integrity validation, Welch two-sample group comparison, and IQR anomaly detection.
- HMAC-signed result envelope, exact-commit pin, expiry, approval and replay-protection callbacks.

**Exact-head evidence:** Data Science CI and the Buddy Specialist Repository Intake PR-path both passed on current PR #9 head `25127b14444ac76fb54c832ee7011d7e8f87428b`. The intake event was `pull_request`; it validated repository intake only and did not receive a `repository_dispatch` task, verify a live host approval, consume a persistent nonce, or execute the adapter. Neither result is runtime or production verification.

## Invocation and safety boundary
The adapter requires:
- separate host-managed task-verification and result-signing HMAC keys of at least 32 bytes each, with key IDs;
- exact expected source commit SHA;
- authenticated per-invocation approval verifier;
- atomic persistent nonce consumer for replay prevention;
- signed result verification and audit receipt.

The adapter is offline and read-only. It does not connect to data warehouses, export source rows, train or promote models, infer causality, write production data, or perform external actions. The central generic dispatcher blocks unsigned Data Science missions until host integration is complete.

## Remaining capabilities and evidence
- Authenticated central Buddy adapter integration and sandbox execution receipt.
- Persistent replay storage and managed key rotation.
- Tenant-scoped data connectors with privacy, rights and retention enforcement.
- Model building, predictive analytics, feature engineering and advanced anomaly detection (seasonality/drift) with independent evaluation.
- A/B test design/analysis with assignment, power, exposure and guardrail checks.
- Visualization and report generation with reproducibility and accessibility checks.
- Audit receipts, deployment telemetry and owner release review.

## Learning and evaluation
- Use synthetic or owner-authorized data only.
- Record population, grain, time window, metric definitions, denominators, assumptions and limitations.
- Distinguish descriptive association from causal inference.
- Preserve independent train/validation/test splits and holdout custody.
- Never treat a data-quality pass as proof of license, consent, training authorization or model quality.

## Production gate
**Production ready remains false.** Promotion requires authenticated host integration, persistent replay protection, key management, tenant isolation, data-rights review, audit evidence, exact-head CI, sandbox receipt, deployment telemetry and owner approval. A passing library test suite alone is insufficient.

## Implementation references

This bot profile belongs to the DreamData division. Division catalog: [App_bots/DreamData.json](App_bots/DreamData.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
