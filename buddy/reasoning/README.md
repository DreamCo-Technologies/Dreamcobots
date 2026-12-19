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

## Safety

- Production-mutating tasks automatically include RS-099 and require explicit approval.
- Potential credential material in evidence is rejected before it is persisted.
- Failed high/critical-risk gates halt the pipeline.
- Token budgets are enforced before and after executor calls.
- Receipts are stored in SQLite WAL mode with SHA-256 content-integrity digests. `verify_receipt_integrity` detects changed receipt fields; an unkeyed digest is not a cryptographic signature and does not prove who created a receipt.
- External documents and model outputs must remain untrusted data at the caller boundary.

## API

If FastAPI and Pydantic are installed, the optional router is **closed by default**. The execute endpoint returns 503 unless the host injects a real `authorize_execute` callback. Production-mutating requests additionally require a host-supplied `verify_production_approval(task_id, approval_ref)` callback backed by the trusted approval ledger. A client-supplied boolean is never accepted as human approval. The host must still supply identity-aware authorization, rate limits, request-size limits, audit controls and deployment-specific abuse protection before mounting the router.

## Export and tests

```python
from buddy.reasoning import export_registry_json
export_registry_json("BUDDY_REASONING_REGISTRY.json")
```

```bash
pytest -q tests/test_buddy_reasoning_engine.py
```

The example executor is an integration contract, not a production model adapter. Connect it to DreamCo's actual model/solver router before claiming strategy capabilities are operational.
