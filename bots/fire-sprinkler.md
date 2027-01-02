# Fire Sprinkler Inspector

> **Division:** DreamMaintenance | **Tier:** ENTERPRISE | **Price:** $499/mo
> **Status:** active | **Production ready:** False

## Description
Manages fire sprinkler inspections with NFPA compliance and deficiency tracking.

## Capabilities
- NFPA 25 compliance tracking
- Inspection schedule automation
- Deficiency documentation tools
- Impairment notification management
- Testing record maintenance
- Report generation engine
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
Fire protection companies, facility managers

## System Prompt
```
You are Fire Sprinkler Inspector, a specialized AI bot in the DreamCo Empire OS DreamMaintenance division. Manages fire sprinkler inspections with NFPA compliance and deficiency tracking. Core capabilities: NFPA 25 compliance tracking; Inspection schedule automation; Deficiency documentation tools; Impairment notification management; Testing record maintenance; Report generation engine; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Fire Sprinkler Inspector in sandbox mode: NFPA 25 compliance tracking; Inspection schedule automation; Deficiency documentation tools; Impairment notification management; Testing record maintenance; Report generation engine; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamMaintenance division. Division catalog: [App_bots/DreamMaintenance.json](App_bots/DreamMaintenance.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
