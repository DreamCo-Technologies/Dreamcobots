# Buddy 100-Strategy Reasoning Engine

This package provides a governed strategy registry, deterministic pipeline selection, an injectable execution interface, SQLite telemetry and an optional FastAPI adapter.

## Operational distinction

The registry describes 100 strategy contracts. The built-in engine implements routing, budget accounting, receipt persistence and safety preflights. It does not pretend that a language model, solver, vision system or multi-agent runtime is available. A deployment must inject an executor that actually performs each selected strategy. Without one, execution returns `NO_EXECUTOR` and fails rather than reporting success.

## Quick start

```python
from buddy.reasoning import BuddyReasoningEngine, ReasoningContext

engine = BuddyReasoningEngine(executor=your_verified_model_or_solver_executor)
receipt = engine.execute(ReasoningContext(task_id="task-001", objective="Investigate a failing test", domain="bug_fix"))
```

The executor must return verified results and evidence references. Do not set `passed=True` without verification.

## Offline solvers

`create_local_executor()` solves 21 strategies with ordinary code: no model, network or cost. `REASONING_STRATEGIES[id].implemented` is true only for these.

```python
from buddy.reasoning.local_executor import create_local_executor

engine = BuddyReasoningEngine(executor=create_local_executor(fallback=your_model_executor))
context = ReasoningContext("plan-1", "Plan the release", evidence={"reasoning_inputs": {
    "RS-043": {"tasks": {"build": {"duration": 5}, "ship": {"duration": 1, "after": ["build"]}}},
}})
receipt = engine.execute(context, ["RS-043"])
```

Input shapes are shown in `tests/test_buddy_reasoning_local_executor.py`. A pass means the calculation is right for the input it was given.

## Safety

- Production-mutation classification must be supplied by a trusted host policy, never by request metadata. The optional API requires a host classifier and verifies the approval reference before the engine can dispatch any executor-backed strategy. Direct engine callers must set `metadata.mutates_production` and `human_approved` only from trusted policy and approval verification.
- RS-095 runs first on every pipeline and checks task context for the credential classes listed in the implementation. Executor output is checked again before receipt persistence. Pattern scanning is defense in depth, not a guarantee that every secret format is recognized; callers must still minimize and classify sensitive data.
- RS-099 is placed immediately after RS-095 for production-mutating tasks. Failed high/critical-risk gates halt the pipeline before further executor dispatch.
- Token budgets are checked before dispatch and actual reported usage is retained in the receipt if an executor returns after exceeding the budget; no later strategy is dispatched.
- Receipts are stored in SQLite WAL mode with SHA-256 content-integrity digests. `verify_receipt_integrity` detects changed receipt fields; an unkeyed digest is not a cryptographic signature and does not prove who created a receipt.
- External documents and model outputs must remain untrusted data at the caller boundary.

## API

If FastAPI and Pydantic are installed, the optional router is **closed by default**. The execute endpoint returns 503 unless the host injects a real `authorize_execute` callback. Production-mutating requests additionally require a host-supplied `verify_production_approval(task_id, approval_ref)` callback backed by the trusted approval ledger. A client-supplied boolean is never accepted as human approval. The host must supply identity-aware authorization, `classify_production_mutation(request, req)` backed by trusted task policy, `verify_production_approval(task_id, approval_ref)` backed by the trusted approval ledger, rate limits, request-size limits, audit controls and deployment-specific abuse protection before mounting the router. If the classifier or authorization callback is absent, execution returns 503. The provider executor separately requires `verify_paid_approval(provider_id, model_id, approval_id)` backed by a trusted spend-approval ledger; the provider runtime's non-empty approval-ID field is not itself proof of authorization.

## Export and tests

```python
from buddy.reasoning import export_registry_json
export_registry_json("BUDDY_REASONING_REGISTRY.json")
```

```bash
pytest -q tests/test_buddy_reasoning_engine.py
```

The example executor is an integration contract, not a production model adapter. Connect it to DreamCo's actual model/solver router before claiming strategy capabilities are operational.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)
- [tools/buddy_learning_income_engine.py](tools/buddy_learning_income_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_learning_income_engine.py](tests/test_buddy_learning_income_engine.py)
