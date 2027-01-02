# False Readiness Audit

This register identifies claims that must not be accepted without direct evidence.

| Claim pattern | Required counter-evidence / proof | Rule |
|---|---|---|
| Feature exists because a file or page exists | Working implementation and acceptance tests | File presence is not feature completion |
| TESTED because workflow was green | Exact workflow run, head SHA, test scope, artifacts | No cross-SHA evidence |
| Production-ready because CI passes | Integration, security, reliability, live and rollback evidence | CI is necessary, not sufficient |
| Integration exists because adapter/config exists | Signed 2xx sandbox/live probe receipt | Config is not connection |
| Model is trained because recipe/plan exists | Optimizer steps, nonzero loss/gradients, weight digest delta, checkpoint and eval | Plan-only is not trained |
| Fleet is complete because registry has 120 rows | 120 independent identities and per-target evidence | Catalog count is not readiness |
| Branch is obsolete because far behind | Unique commit analysis and owner-reviewed disposition | Age/divergence is not deletion authority |
| PR is safe because non-draft | Exact-head tests, reviews, mergeability and scope review | Ready-for-review is not tested |
| Payments work because checkout endpoint exists | Sandbox transaction, webhook, ledger, refunds and reconciliation | Source is not payment proof |
| Pages deployment proves backend works | Authenticated backend probes and deployment evidence | Static hosting is not backend |
| Gmail works because OAuth foundation exists | Authorized account, sync, Pub/Sub verifier and worker evidence | Foundation is not live integration |
| Security is complete because scanner has no findings | Threat model, route inventory, negative tests and scope validation | Scanner coverage is bounded |

## Required audit actions

- Search claims in docs, dashboards, generated JSON, API responses, and UI labels.
- Compare each claim to exact-SHA evidence.
- Record unsupported, stale, contradictory, or overbroad claims as findings.
- Preserve user-visible truthful labels: `SPECIFIED_NOT_TRAINED`, `PLANNED_PATHS_NOT_CREATED`, `BLOCKED_EXTERNAL`, and `UNVERIFIED` where applicable.
- Do not downgrade a real blocker to make dashboards look healthy.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_bootcamp_track_readiness.py](tools/audit_bootcamp_track_readiness.py)
- [tools/audit_division_specialist_course_readiness.py](tools/audit_division_specialist_course_readiness.py)
- [tools/audit_huggingface_module_review_readiness.py](tools/audit_huggingface_module_review_readiness.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
