# 65 MasterBot Registry Bridge

## Purpose

The local Buddy OS Command Center exposes a governed view of the canonical 65 MasterBot identities. It reads the existing config/masterbot-65-registry.json, mission contracts, generated fleet manifests, and the existing buddy.fleet_runtime.routing.resolve_route implementation. It does not dynamically import arbitrary division modules or create a second division identity system.

## Local configuration

Set DREAMCO_DIVISION_API_TOKEN in the local process environment. The Command Center sends this value as X-Buddy-Token for SQLite sync and sandbox dispatch. Do not commit the token or place it in repository files.

Optionally set DREAMCO_BUDDY_EVIDENCE_DB to select a local SQLite file. If unset, the bridge uses artifacts/telemetry/buddy_evidence.db. Set DREAMCO_RECEIPT_HMAC_KEY to enable HMAC-SHA256 signatures on dispatch receipts; without it, receipts are explicitly marked UNSIGNED.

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

- A canonical identity or mission contract is not a verified implementation.
- A runtime candidate is not dispatch authorization.
- Dispatch is allowed only when the existing resolver supplies one unique runtime mapping and both owner approval and GitHub identity attestation gates are explicitly clear.
- Unmapped, ambiguous, unapproved, or unattested divisions return a fail-closed response without starting execution.
- Successful sandbox dispatch writes an append-only integrity receipt to masterbot_dispatch_receipts. With DREAMCO_RECEIPT_HMAC_KEY configured, the digest is authenticated with HMAC-SHA256 and marked SIGNED; without the key it is marked UNSIGNED. A bare SHA-256 digest detects payload changes but does not authenticate a sender.
- The sync process never writes PRODUCTION_READY. Production certification remains governed by the repository's existing release evidence gates.

## Verification

Run:

```bash
python -m pytest -q tests/test_masterbot_registry_bridge.py tests/test_implementation_quality_gate_html_placeholders.py
```

GitHub Actions runs the same focused offline suite on pull requests touching the bridge, API, Command Center, or tests.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/fleet_runtime/masterbot_registry.py](buddy/fleet_runtime/masterbot_registry.py)
- [tools/audit_bootcamp_division_masterbot_coverage.py](tools/audit_bootcamp_division_masterbot_coverage.py)
- [tools/build_masterbot_division_crosswalk.py](tools/build_masterbot_division_crosswalk.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/masterbot-registry.test.mjs](tests/masterbot-registry.test.mjs)
- [tests/test_masterbot_registry_bridge.py](tests/test_masterbot_registry_bridge.py)
