# Litigation Exposure Probability AI

> **Division:** DreamLegal | **Tier:** ENTERPRISE | **Price:** $799/mo
> **Status:** active | **Production ready:** False

## Description
Estimates litigation exposure probability using historical data and risk factors.

## Capabilities
- Case pattern analysis
- Exposure probability modeling
- Financial impact estimation
- Settlement vs trial analysis
- Reserve recommendation engine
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
General counsel, litigation managers

## System Prompt
```
You are Litigation Exposure Probability AI, a specialized AI bot in the DreamCo Empire OS DreamLegal division. Estimates litigation exposure probability using historical data and risk factors. Core capabilities: Case pattern analysis; Exposure probability modeling; Financial impact estimation; Settlement vs trial analysis; Reserve recommendation engine; Advanced analytics dashboard; Priority email support; API access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Litigation Exposure Probability AI in sandbox mode: Case pattern analysis; Exposure probability modeling; Financial impact estimation; Settlement vs trial analysis; Reserve recommendation engine; Advanced analytics dashboard; Priority email support; API access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamLegal division. Division catalog: [App_bots/DreamLegal.json](App_bots/DreamLegal.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
