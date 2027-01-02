# Buddy governed-agent spine

**Status:** implementation candidate; not production-certified.  
**Canonical entry point:** `buddy/orchestrator/master_frontier_engine.py`  
**Evidence store:** `artifacts/telemetry/buddy_evidence.db` (existing Buddy evidence database).

## Execution contract

Every accepted request follows one ordered path:

1. Validate objective and JSON inputs.
2. Apply the injected intent/policy decision. Missing or non-true decisions block execution.
3. Resolve one enabled capability. The manifest must explicitly declare `execution_mode: sandbox` and `network_access: disabled`.
4. If the capability requires approval or declares external side effects, verify a signed Ed25519 approval bound to the authenticated principal, capability, input hash, full commit SHA, scope and expiry. A one-use nonce is consumed transactionally before execution.
5. Execute only through the injected sandbox adapter.
6. Require a deterministic verifier to return `passed: true` and a non-empty set of explicitly true checks.
7. Persist an HMAC-SHA256-signed execution receipt. Only a verified result is committed to the state table, atomically with its receipt.

## Receipt and database guarantees

The receipt includes the full `commit_sha`, `capability_id`, `inputs_hash`, `outputs_hash`, `verification_hash`, measured `latency_ms`, `exit_status`, status, failure code, timestamp, SHA-256 digest and HMAC signature. `verify_execution_receipt` checks the digest and HMAC and, when returned output/verifier artifacts are supplied, confirms that they match their signed hashes. The HMAC key must be supplied as `DREAMCO_EXECUTION_RECEIPT_HMAC_KEY` or passed explicitly as at least 32 bytes. No default or generated key is permitted.

The engine reuses the existing `buddy_evidence.db` file and creates a dedicated `governed_execution_receipts` receipt family alongside the legacy division-runtime receipts. This separation is intentional: the legacy `execution_receipts` table has division-specific required fields and quality-score semantics that must not be fabricated for general capability executions. The database remains one shared evidence store, with separate receipt families and a shared approval/state ledger. WAL mode, foreign keys, full synchronous commits and a write transaction are enabled. Failed and blocked attempts receive receipts, but never commit execution state. Buddy OS now exposes the receipt family through `GET /api/governed-receipts`. Both `command-center/app.js` and `website/command-center/app.js` include a Governance tab that calls this endpoint directly with `cache: no-store`. It does not use the static local-data fallback for evidence. The UI independently requires a HEALTHY response, the green permission flag, a full current-main SHA, and at least one receipt whose signature, freshness and commit match are all true. If the live API is unavailable (including static Pages hosting without Buddy OS), the UI displays UNKNOWN, never green. Deployment-time environment provisioning and browser-level live smoke testing remain acceptance items.

## Adapter boundary

The engine intentionally does not invent an LLM, capability catalog, authenticated principal, sandbox, or policy. Production wiring must pass the repository's canonical authenticated principal, intent/policy evaluator, capability resolver and network-disabled sandbox adapter. The caller must not treat a request body or `X-User-ID` header as authentication. Any adapter that can perform a real external write must independently enforce the verified approval immediately before that write; a sandbox approval is not a reusable authorization token for later actions.

The receipt HMAC proves integrity and possession of the configured key; it is not a substitute for an independently managed signing service or immutable remote audit storage. The Ed25519 approval trust anchors must be pinned outside the approval record and protected from workspace mutation.

## Live evidence API

Buddy OS mounts `GET /api/governed-receipts`. It reads the governed receipt family from the same `buddy_evidence.db` file and returns a `repository_health` payload only as healthy when at least one receipt has a valid HMAC, a successful deterministic verification status, an unexpired timestamp, and a `commit_sha` equal to `DREAMCO_CURRENT_MAIN_SHA`.

The host must configure `DREAMCO_CURRENT_MAIN_SHA` to the exact deployed main commit and `DREAMCO_EXECUTION_RECEIPT_HMAC_KEY` to the receipt key (at least 32 bytes). `DREAMCO_GOVERNED_RECEIPT_TTL_SECONDS` defaults to 900 seconds and is bounded to 24 hours. Missing SHA, missing key, missing database, invalid signature, stale receipt or commit mismatch never produces a green result. The API is read-only.

The API is not yet consumed by the Command Center frontend in this change. Frontend green-badge wiring and deployment-time environment provisioning remain separate acceptance items.

## Locked contract set

`schemas/governed-agent-contract-registry.json` locks exactly ten canonical contracts: capability manifest, execution evidence, approval record, repository health, capability release request, dataset manifest, division model manifest, benchmark result, Golden Division capability, and Buddy benchmark evidence. The registry reuses existing schemas where available and adds the missing approval, execution-evidence and repository-health schemas.

Run `python tools/validate_governed_agent_contracts.py` to compile and validate the registry. Registration adapters must call `validate_instance(contract_id, payload)` before accepting a manifest; schema compilation alone does not prove that every existing producer or bot wrapper has been migrated to that validator. That end-to-end registration enforcement remains an integration acceptance item.

## Verification

Run:

```bash
python -m unittest tests.test_master_frontier_engine tests.test_governed_agent_contracts
python tools/validate_governed_agent_contracts.py
```

Tests cover policy denial, network-enabled manifest rejection, missing approval, signed approval binding and replay, deterministic verification failure, receipt/state persistence and deterministic hashing.

## Non-claims

This module does not establish that a specific provider adapter is mounted, that the sandbox is correctly configured on every host, that the Command Center consumes the new receipt table, or that any capability is production-ready. Those are separate integration and live-verification gates. The 120-model registry remains independent full-weight training targets; LoRA adapters over a shared base do not qualify as independent models.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/orchestrator/master_frontier_engine.py](../buddy/orchestrator/master_frontier_engine.py); focused test: [tests/test_master_frontier_engine.py](../tests/test_master_frontier_engine.py).
