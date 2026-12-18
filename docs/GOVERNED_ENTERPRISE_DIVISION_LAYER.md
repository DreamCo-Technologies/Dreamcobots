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

Configure the existing engine's capability resolver to recognize the registered enterprise capability and its sandbox executor to dispatch the `division_invocation` envelope to `EnterpriseDivisionHandlers.run`. Keep network access disabled for this capability. The engine must enforce approvals for any later external dispatch capability as a separate registered capability. Do not grant this drafting/data-preparation capability broad network or external-side-effect permissions.

Example:

```python
from buddy.enterprise import (
    DivisionRequest,
    EnterpriseDivisionHandlers,
    execute_through_master_frontier,
)

handlers = EnterpriseDivisionHandlers(data_root="artifacts/enterprise-sandbox")
request = DivisionRequest(
    "business_operations",
    "build_sop",
    {
        "workflow_name": "Customer onboarding",
        "owner_role": "Operations lead",
        "steps": ["Validate agreement", "Provision sandbox", "Run smoke tests"],
    },
)

# engine must already be configured with the enterprise capability resolver
# and sandbox adapter described above. It owns all execution and receipts.
receipt = execute_through_master_frontier(engine, request)
```

## Verification

Run:

```bash
python -m pytest tests/test_enterprise_division_capabilities.py -q
```

The tests cover draft-only marketing/sales behavior, HR advisory boundaries, input validation, SQL identifier/path defenses, no-overwrite provisioning, JSONL validity, legal disclaimer behavior, and delegation to the existing engine.

## Lifecycle truth

Passing these unit tests proves only that the local deterministic handlers pass their tests. It does not establish connected provider integrations, production readiness, live business operations, model training, or completed end-to-end mission-DAG integration.
