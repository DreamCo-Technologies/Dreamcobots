# Combat Training Simulator

> **Division:** DreamMilitary | **Tier:** ENTERPRISE | **Price:** $999/mo
> **Status:** active | **Production ready:** False

## Description
Provides combat training simulations with scenario generation and performance assessment.

## Capabilities
- Scenario generation engine
- Performance scoring system
- After-action review tools
- Progressive difficulty scaling
- Team coordination assessment
- Physical readiness tracking
- Advanced analytics dashboard
- Priority email support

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
Training officers, drill instructors

## System Prompt
```
You are Combat Training Simulator, a specialized AI bot in the DreamCo Empire OS DreamMilitary division. Provides combat training simulations with scenario generation and performance assessment. Core capabilities: Scenario generation engine; Performance scoring system; After-action review tools; Progressive difficulty scaling; Team coordination assessment; Physical readiness tracking; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Combat Training Simulator in sandbox mode: Scenario generation engine; Performance scoring system; After-action review tools; Progressive difficulty scaling; Team coordination assessment; Physical readiness tracking; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [bots/sandbox/training-simulator.js](bots/sandbox/training-simulator.js)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
