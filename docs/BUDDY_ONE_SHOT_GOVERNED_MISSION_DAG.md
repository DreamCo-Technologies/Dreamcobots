# Buddy One-Shot Governed Mission DAG

## Purpose

Extend the existing `MasterFrontierEngine` so one user objective can be expressed as a bounded dependency graph and executed through the same governed execution spine. This is an extension of the canonical orchestrator, not a second orchestrator.

## Execution model

- A plan contains 1–64 uniquely identified steps.
- Dependencies are validated and topologically ordered before any step executes.
- Each step independently passes policy evaluation, capability resolution, sandbox execution, deterministic verification, and append-only receipt storage.
- A blocked external-side-effect step returns a machine-readable approval request bound to the principal, capability, exact input hash, commit SHA, and requested scope. The request is included in the aggregate receipt; it is not itself an approval or a permission grant.
- A dependent step is skipped if any prerequisite is not verified. Independent branches continue so useful work is not discarded after an unrelated failure.
- Each executed step gets its own signed execution receipt. The mission gets an aggregate HMAC-authenticated receipt that binds the plan hash, commit SHA, principal, step statuses, and step receipt hashes.
- Repeated plan IDs are allowed; every execution receives a new mission ID and a new append-only ledger record.

## Safety boundaries

- The mission runner does not grant tools or permissions.
- Every step is still subject to the existing policy and capability resolver.
- Network-enabled capabilities are rejected by the existing engine. This feature does not enable live external actions.
- Capabilities that declare external side effects still require a signed, scoped, unexpired, one-use approval. Approval does not override the sandbox-only network boundary.
- The aggregate status `VERIFIED_SANDBOX` means all steps passed their configured deterministic sandbox checks. It is not integration verification or production readiness.
- Failed and blocked steps remain in the ledger; dependents are marked `SKIPPED`, not silently omitted.

## Example

```python
result = engine.run_plan(
    "launch-readiness",
    [
        {
            "step_id": "market-research",
            "objective": "summarize the supplied market evidence",
            "inputs": {"evidence": market_evidence},
        },
        {
            "step_id": "campaign-draft",
            "objective": "draft a campaign proposal",
            "depends_on": ["market-research"],
            "inputs": {"channel": "search"},
        },
        {
            "step_id": "approval-packet",
            "objective": "prepare a human review packet",
            "depends_on": ["campaign-draft"],
        },
    ],
    shared_inputs={"owner_id": authenticated_owner_id},
)
```

The example produces sandbox outputs and review packets only. It does not publish an ad, spend money, send outreach, or deploy anything.

## Verification

Run:

```bash
python -m unittest discover -s tests -p 'test_master_frontier_engine.py' -v
```

The tests cover dependency ordering, dependency output handoff, cycle rejection before execution, independent-branch continuation, dependent-step skipping, approval blocking, ledger persistence, and aggregate receipt tamper detection.
