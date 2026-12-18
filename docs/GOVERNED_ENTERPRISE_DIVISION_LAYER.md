# Governed enterprise division capability layer

## Scope

The enterprise division handlers add deterministic, sandbox-safe business capabilities for marketing, sales, recruiting/HR, operations, data provisioning, and legal-information preparation. They are capability handlers, not a new orchestration engine.

The module intentionally reuses the existing `MasterFrontierEngine` as the execution and evidence authority. `prepare_governed_invocation` builds a stable, hashed invocation envelope; `execute_through_master_frontier` delegates it to a configured engine. The engine's policy check, capability resolver, sandbox executor, approval gate, receipt signing, and evidence ledger remain authoritative.

## Division actions

| Division | Action | Output / boundary |
|---|---|---|
| Marketing and advertising | `create_campaign` | Draft variants and proposed budget; no ad account access or spend |
| Sales | `qualify_and_draft_outreach` | Heuristic lead context and draft; no send operation |
| Recruiting and HR | `screen_candidate` | Transparent job-skill coverage summary; no hiring/rejection decision |
| Business operations | `build_sop` | Reviewable SOP checklist; no workflow dispatch |
| Databases and datasets | `install_sqlite_schema` | New local SQLite file below configured data root; refuses overwrite |
| Databases and datasets | `export_jsonl` | New JSONL file below configured data root; refuses overwrite |
| Legal information | `build_review_checklist` | General checklist only; no jurisdiction-specific legal conclusion |

## Security and correctness

- Input values must be JSON-compatible, bounded, and finite.
- SQL identifiers are allowlisted and SQL values are parameterized.
- Database and JSONL paths must be relative to the configured data root; traversal and symlink targets are rejected.
- Existing database and dataset files are never overwritten.
- Campaign spending and outbound sales communication are always marked pending approval. The handlers do not execute either action.
- Approval must be cryptographically verified and bound to principal, capability, exact input hash, commit SHA, scope, expiry, and one-use nonce by the existing engine approval gate. A caller-provided Boolean is not an approval.
- Candidate rubric output is advisory only and cannot make an employment decision.
- Legal checklist output explicitly reports `NOT_RESEARCHED`; jurisdiction text alone is not legal research.
- No live CRM, SMTP, ad-network, payroll, HRIS, or legal-provider connection is claimed or performed.

## Runtime integration contract

The PR includes `build_enterprise_master_frontier_engine`, a concrete adapter factory for Buddy's existing `MasterFrontierEngine`. It supplies a strict enterprise invocation resolver, local handler executor, and deterministic output verifier. The host must supply its authenticated principal, exact commit SHA, policy callback, canonical SQLite evidence ledger, and a receipt HMAC key. Missing or invalid host configuration fails closed in the engine constructor.

Example:

```python
from buddy.enterprise import (
    DivisionRequest,
    EnterpriseDivisionHandlers,
    build_enterprise_master_frontier_engine,
    execute_through_master_frontier,
)
from buddy.orchestrator.master_frontier_engine import SQLiteEvidenceLedger

handlers = EnterpriseDivisionHandlers(data_root="artifacts/enterprise-sandbox")
engine = build_enterprise_master_frontier_engine(
    handlers=handlers,
    commit_sha=verified_full_commit_sha,
    principal_id=authenticated_operator_id,
    policy_check=host_policy_check,
    ledger=SQLiteEvidenceLedger("artifacts/telemetry/buddy_evidence.db"),
    receipt_key=host_managed_receipt_hmac_key,
)
request = DivisionRequest(
    "business_operations",
    "build_sop",
    {
        "workflow_name": "Customer onboarding",
        "owner_role": "Operations lead",
        "steps": ["Validate agreement", "Provision sandbox", "Run smoke tests"],
    },
)
receipt = execute_through_master_frontier(engine, request)
assert receipt["status"] == "VERIFIED"
```

This factory registers only the local preparation capability, with network access disabled and no external side effects. The caller's host policy remains authoritative. It does not provide external dispatch or bypass approval. A future send/spend/payroll capability must be registered separately and use the existing signed approval gate with exact principal, capability, input hash, commit SHA, scope, expiry, and one-use nonce.

## Verification

Run:

```bash
python -m pytest tests/test_enterprise_division_capabilities.py -q
```

The tests cover draft-only marketing/sales behavior, HR advisory boundaries, input validation, SQL identifier/path defenses, no-overwrite provisioning, JSONL validity, legal disclaimer behavior, and real MasterFrontierEngine execution, receipt persistence, tamper rejection, and host-policy denial.

## Lifecycle truth

Passing these unit tests proves only that the local deterministic handlers pass their tests. It does not establish connected provider integrations, production readiness, live business operations, model training, or completed end-to-end mission-DAG integration.
