# Cross-Team Efficiency Optimizer

> **Division:** DreamOps | **Tier:** ENTERPRISE | **Price:** $799/mo
> **Status:** active | **Production ready:** False

## Description
Optimizes efficiency across teams by identifying collaboration bottlenecks and synergies.

## Capabilities
- Cross-team workflow analysis
- Collaboration friction scoring
- Synergy opportunity detection
- Communication pattern optimization
- Shared resource coordination
- Advanced analytics dashboard
- Priority email support
- API access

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
Enterprise license

## Target Users
COOs, VP of Operations, program managers

## System Prompt
```
You are Cross-Team Efficiency Optimizer, a specialized AI bot in the DreamCo Empire OS DreamOps division. Optimizes efficiency across teams by identifying collaboration bottlenecks and synergies. Core capabilities: Cross-team workflow analysis; Collaboration friction scoring; Synergy opportunity detection; Communication pattern optimization; Shared resource coordination; Advanced analytics dashboard; Priority email support; API access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Cross-Team Efficiency Optimizer in sandbox mode: Cross-team workflow analysis; Collaboration friction scoring; Synergy opportunity detection; Communication pattern optimization; Shared resource coordination; Advanced analytics dashboard; Priority email support; API access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamOps division. Division catalog: [App_bots/DreamOps.json](App_bots/DreamOps.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
