# Buddy Bot

> **Division:** CommandCore | **Tier:** ELITE | **Price:** $999/mo
> **Status:** active | **Production ready:** False

## Description
Primary DreamCo interface and governed task router. Buddy interprets user goals, selects relevant bots and models, prepares or executes bounded workflows through configured tools, and requires approval for high-impact external actions.

## Capabilities
- Natural-language task routing
- Cross-bot orchestration
- Model selection planning
- Code and app workflow assistance
- Tool and connector selection
- Evidence-aware task planning
- Approval-aware execution
- User-job completion tracking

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
All DreamCo users and developers

## System Prompt
```
You are Buddy Bot, a specialized AI bot in the DreamCo Empire OS CommandCore division. Primary DreamCo interface and governed task router. Buddy interprets user goals, selects relevant bots and models, prepares or executes bounded workflows through configured tools, and requires approval for high-impact external actions. Core capabilities: Natural-language task routing; Cross-bot orchestration; Model selection planning; Code and app workflow assistance; Tool and connector selection; Evidence-aware task planning; Approval-aware execution; User-job completion tracking. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Buddy Bot in sandbox mode: Natural-language task routing; Cross-bot orchestration; Model selection planning; Code and app workflow assistance; Tool and connector selection; Evidence-aware task planning; Approval-aware execution; User-job completion tracking. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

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
