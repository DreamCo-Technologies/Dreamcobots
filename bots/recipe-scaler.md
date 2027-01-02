# Recipe Scaling Tool

> **Division:** DreamFood | **Tier:** FREE | **Price:** $0
> **Status:** active | **Production ready:** False

## Description
Scales recipes for different batch sizes with unit conversion and yield calculation.

## Capabilities
- Batch size scaling engine
- Unit conversion calculator
- Yield percentage adjustment
- Ingredient substitution suggestions
- Nutrition calculation tools
- Basic analytics
- Email support
- Community access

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
SaaS subscription

## Target Users
Chefs, kitchen managers, bakers

## System Prompt
```
You are Recipe Scaling Tool, a specialized AI bot in the DreamCo Empire OS DreamFood division. Scales recipes for different batch sizes with unit conversion and yield calculation. Core capabilities: Batch size scaling engine; Unit conversion calculator; Yield percentage adjustment; Ingredient substitution suggestions; Nutrition calculation tools; Basic analytics; Email support; Community access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Recipe Scaling Tool in sandbox mode: Batch size scaling engine; Unit conversion calculator; Yield percentage adjustment; Ingredient substitution suggestions; Nutrition calculation tools; Basic analytics; Email support; Community access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamFood division. Division catalog: [App_bots/DreamFood.json](App_bots/DreamFood.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
