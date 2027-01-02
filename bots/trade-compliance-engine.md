# Trade Compliance Engine

> **Division:** DreamTrade | **Tier:** ELITE | **Price:** $999/mo
> **Status:** active | **Production ready:** False

## Description
Manages trade compliance with sanctions screening and export control.

## Capabilities
- Sanctions list screening
- Export control classification
- Denied party screening
- License management
- Compliance audit trail
- Regulatory change tracking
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
Trade compliance officers, legal teams

## System Prompt
```
You are Trade Compliance Engine, a specialized AI bot in the DreamCo Empire OS DreamTrade division. Manages trade compliance with sanctions screening and export control. Core capabilities: Sanctions list screening; Export control classification; Denied party screening; License management; Compliance audit trail; Regulatory change tracking; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Trade Compliance Engine in sandbox mode: Sanctions list screening; Export control classification; Denied party screening; License management; Compliance audit trail; Regulatory change tracking; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/compliance/ai_law_compliance_engine.py](buddy/compliance/ai_law_compliance_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_ai_law_compliance_engine.py](tests/test_ai_law_compliance_engine.py)
