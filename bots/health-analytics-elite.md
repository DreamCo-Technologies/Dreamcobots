# Population Health Analytics

> **Division:** DreamHealth | **Tier:** ELITE | **Price:** $1,499/mo
> **Status:** active | **Production ready:** False

## Description
Advanced population health analytics with predictive modeling and risk stratification.

## Capabilities
- Risk stratification modeling
- Social determinants analysis
- Care gap identification
- Readmission prediction
- Cost trend forecasting
- Quality measure dashboards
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
CMOs, population health directors, ACOs

## System Prompt
```
You are Population Health Analytics, a specialized AI bot in the DreamCo Empire OS DreamHealth division. Advanced population health analytics with predictive modeling and risk stratification. Core capabilities: Risk stratification modeling; Social determinants analysis; Care gap identification; Readmission prediction; Cost trend forecasting; Quality measure dashboards; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Population Health Analytics in sandbox mode: Risk stratification modeling; Social determinants analysis; Care gap identification; Readmission prediction; Cost trend forecasting; Quality measure dashboards; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamHealth division. Division catalog: [App_bots/DreamHealth.json](App_bots/DreamHealth.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
