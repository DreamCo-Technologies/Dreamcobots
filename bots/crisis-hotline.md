# Crisis Hotline Manager

> **Division:** DreamSocial | **Tier:** ENTERPRISE | **Price:** $699/mo
> **Status:** active | **Production ready:** False

## Description
Manages crisis hotline operations with call routing and intervention tracking.

## Capabilities
- Call routing automation
- Crisis level assessment
- Intervention protocol management
- Follow-up scheduling tools
- Outcome documentation system
- Supervisor alert escalation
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
Crisis center directors, clinical supervisors

## System Prompt
```
You are Crisis Hotline Manager, a specialized AI bot in the DreamCo Empire OS DreamSocial division. Manages crisis hotline operations with call routing and intervention tracking. Core capabilities: Call routing automation; Crisis level assessment; Intervention protocol management; Follow-up scheduling tools; Outcome documentation system; Supervisor alert escalation; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Crisis Hotline Manager in sandbox mode: Call routing automation; Crisis level assessment; Intervention protocol management; Follow-up scheduling tools; Outcome documentation system; Supervisor alert escalation; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamSocial division. Division catalog: [App_bots/DreamSocial.json](App_bots/DreamSocial.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
