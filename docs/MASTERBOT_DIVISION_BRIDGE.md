# 65 MasterBot Registry Bridge

## Purpose

The local Buddy OS Command Center exposes a governed view of the canonical 65 MasterBot identities. It reads the existing config/masterbot-65-registry.json, mission contracts, generated fleet manifests, and the existing buddy.fleet_runtime.routing.resolve_route implementation. It does not dynamically import arbitrary division modules or create a second division identity system.

## Local configuration

Set DREAMCO_DIVISION_API_TOKEN in the local process environment. The Command Center sends this value as X-Buddy-Token for SQLite sync and sandbox dispatch. Do not commit the token or place it in repository files.

Optionally set DREAMCO_BUDDY_EVIDENCE_DB to select a local SQLite file. If unset, the bridge uses artifacts/telemetry/buddy_evidence.db. Set DREAMCO_RECEIPT_HMAC_KEY to enable HMAC-SHA256 signatures on dispatch receipts; without it, receipts are explicitly marked UNSIGNED. Set DREAMCO_PACKAGE_ATTESTATION_KEY to verify signed MasterBot package manifests; without this key, every package remains non-dispatchable.

All three endpoints require X-Buddy-Token. Status is read-only and does not create or mutate the SQLite database; sync and dispatch are write operations. The current local API does not establish multi-tenant identity; do not expose this local service as a public multi-tenant API.

## Endpoints

| Method | Path | Behavior |
|---|---|---|
| GET | /api/buddy/divisions/status | Reassesses all 65 identities and reports the last persisted SQLite sync state |
| POST | /api/buddy/divisions/sync | Requires X-Buddy-Token; upserts the 65-entry snapshot into masterbot_division_registry |
| POST | /api/buddy/divisions/dispatch | Requires X-Buddy-Token; permits read-only/sandbox only and requires exactly one target selector |

Dispatch body fields:
- Exactly one of lane, division_id (DIV-01 through DIV-65), or objective.
- task_type is the executor objective; parameters is a JSON object.
- action_level is limited to read_only or sandbox.

## Readiness and evidence semantics

- A canonical identity or mission contract is not a verified implementation. The full mission, outcome, authority boundary, served audiences, focus areas, training requirements, and evidence requirements are returned in the status snapshot and stored in the SQLite evidence record.
- Every division package must provide `masterbots/<slug>/manifest.json` matching `config/schemas/masterbot-package-manifest.schema.json`.
- The package manifest must HMAC-sign the exact mission-contract digest and generated fleet-manifest digest, bind exactly one runtime slug, and include repository-test and sandbox-attestation references.
- Dispatch is allowed only when the package attestation verifies, the package is at least `SANDBOX_VERIFIED`, the existing resolver supplies one unique runtime mapping, and owner-approval/GitHub-identity gates are explicitly clear.
- Missing packages, missing signing keys, digest mismatches, invalid signatures, unmapped or ambiguous runtimes, and unapproved routes return a fail-closed response without starting execution.
- All 65 current mission contracts still declare `SPEC_ONLY`, and no verified package manifests are present. Therefore the real repository currently has zero package-attested dispatch-eligible divisions.
- Successful sandbox dispatch writes an append-only integrity receipt to masterbot_dispatch_receipts. With DREAMCO_RECEIPT_HMAC_KEY configured, the digest is authenticated with HMAC-SHA256 and marked SIGNED; without the key it is marked UNSIGNED. A bare SHA-256 digest detects payload changes but does not authenticate a sender.
- The sync process never writes PRODUCTION_READY. Production certification remains governed by the repository's existing release evidence gates.

## Verification

Package attestation signing uses the canonical JSON body with the `signature` field omitted, serialized with sorted keys and compact separators, then HMAC-SHA256 with `DREAMCO_PACKAGE_ATTESTATION_KEY`. Never commit the key. The package manifest signature authenticates the manifest; its attestation digest is a reference to the CI evidence and must be backed by the protected release process.

Run:

```bash
python -m pytest -q tests/test_masterbot_registry_bridge.py tests/test_implementation_quality_gate_html_placeholders.py
```

GitHub Actions runs the same focused offline suite on pull requests touching the bridge, API, Command Center, or tests.
