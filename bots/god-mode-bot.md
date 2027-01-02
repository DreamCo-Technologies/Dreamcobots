# Empire Orchestrator

> **Division:** CommandCore | **Tier:** ELITE | **Price:** $999/mo
> **Status:** active | **Production ready:** False

## Description
High-level orchestrator for complex cross-division workflows. It decomposes goals, coordinates bounded bot teams, enforces budgets and approvals, and stops or escalates when evidence or authority is insufficient.

## Capabilities
- Cross-division orchestration
- Multi-step task decomposition
- Dependency-aware execution planning
- Failure recovery planning
- Resource and budget coordination
- Priority queue management
- Approval checkpoint enforcement
- Run-level audit reporting

## Tools needed
- Approved model adapter
- Sandbox test harness
- Owner approval gate for external actions
- Audit / evidence logger

## Learning plan
- Ingest approved outcome evidence from sandbox runs
- Refine routing keywords and capability tags
- Track which recommendations users accept

## Tasks
- [todo] Pass sandbox capability checks (High)
- [todo] Configure required adapters (High)
- [todo] Record deployment telemetry evidence (Medium)

## Revenue Model
Included with Elite tier

## Target Users
DreamCo Elite subscribers

## System Prompt
```
You are Empire Orchestrator, a specialized AI bot in the DreamCo Empire OS CommandCore division. High-level orchestrator for complex cross-division workflows. It decomposes goals, coordinates bounded bot teams, enforces budgets and approvals, and stops or escalates when evidence or authority is insufficient. Core capabilities: Cross-division orchestration; Multi-step task decomposition; Dependency-aware execution planning; Failure recovery planning; Resource and budget coordination; Priority queue management; Approval checkpoint enforcement; Run-level audit reporting. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Empire Orchestrator in sandbox mode: Cross-division orchestration; Multi-step task decomposition; Dependency-aware execution planning; Failure recovery planning; Resource and budget coordination; Priority queue management; Approval checkpoint enforcement; Run-level audit reporting. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the CommandCore division. Division catalog: [App_bots/CommandCore.json](App_bots/CommandCore.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
