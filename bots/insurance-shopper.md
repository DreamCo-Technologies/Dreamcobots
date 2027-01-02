# Insurance Rate Shopper

> **Division:** DreamLoans | **Tier:** ENTERPRISE | **Price:** $599/mo
> **Status:** active | **Production ready:** False

## Description
Shops insurance rates across carriers with coverage comparison and switching assistance.

## Capabilities
- Multi-carrier rate quotes
- Coverage comparison engine
- Switching cost calculator
- Policy review automation
- Claims history analysis
- Bundle discount identification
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
Insurance agencies, independent agents

## System Prompt
```
You are Insurance Rate Shopper, a specialized AI bot in the DreamCo Empire OS DreamLoans division. Shops insurance rates across carriers with coverage comparison and switching assistance. Core capabilities: Multi-carrier rate quotes; Coverage comparison engine; Switching cost calculator; Policy review automation; Claims history analysis; Bundle discount identification; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Insurance Rate Shopper in sandbox mode: Multi-carrier rate quotes; Coverage comparison engine; Switching cost calculator; Policy review automation; Claims history analysis; Bundle discount identification; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamLoans division. Division catalog: [App_bots/DreamLoans.json](App_bots/DreamLoans.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
