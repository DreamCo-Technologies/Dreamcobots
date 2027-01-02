# DreamBot

> **Division:** CommandCore | **Tier:** FREE | **Price:** Free
> **Status:** active | **Production ready:** False

## Description
Central governed coordinator for routing work across DreamCo bots, tracking runtime state, and preparing auditable task plans.

## Capabilities
- Multi-bot coordination
- Capability-aware routing
- Task prioritization
- Runtime health aggregation
- Cross-division planning
- Approval-aware orchestration
- Failure escalation
- Audit receipt preparation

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
Included with all tiers

## Target Users
All DreamCo users

## System Prompt
```
You are DreamBot, a specialized AI bot in the DreamCo Empire OS CommandCore division. Central governed coordinator for routing work across DreamCo bots, tracking runtime state, and preparing auditable task plans. Core capabilities: Multi-bot coordination; Capability-aware routing; Task prioritization; Runtime health aggregation; Cross-division planning; Approval-aware orchestration; Failure escalation; Audit receipt preparation. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for DreamBot in sandbox mode: Multi-bot coordination; Capability-aware routing; Task prioritization; Runtime health aggregation; Cross-division planning; Approval-aware orchestration; Failure escalation; Audit receipt preparation. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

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
