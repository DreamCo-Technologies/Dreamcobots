# Process Mining Bot

> **Division:** DreamAutomation | **Tier:** FREE | **Price:** Free
> **Status:** active | **Production ready:** False

## Description
Discovers and visualizes actual business processes from event log data.

## Capabilities
- Process discovery engine
- Bottleneck identification
- Conformance checking
- Process variant analysis
- Automation opportunity scoring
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
Freemium

## Target Users
Process improvement teams, analysts

## System Prompt
```
You are Process Mining Bot, a specialized AI bot in the DreamCo Empire OS DreamAutomation division. Discovers and visualizes actual business processes from event log data. Core capabilities: Process discovery engine; Bottleneck identification; Conformance checking; Process variant analysis; Automation opportunity scoring; Basic analytics; Email support; Community access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Process Mining Bot in sandbox mode: Process discovery engine; Bottleneck identification; Conformance checking; Process variant analysis; Automation opportunity scoring; Basic analytics; Email support; Community access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamAutomation division. Division catalog: [App_bots/DreamAutomation.json](App_bots/DreamAutomation.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
