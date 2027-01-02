# ETL Pipeline Builder

> **Division:** DreamData | **Tier:** ELITE | **Price:** $999/mo
> **Status:** active | **Production ready:** False

## Description
Visual ETL pipeline builder with AI-powered transformation suggestions and monitoring.

## Capabilities
- Drag-and-drop pipeline builder
- Schema inference engine
- Incremental load optimization
- Error recovery automation
- Data lineage tracking
- Connector marketplace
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
Usage-based

## Target Users
Data engineers, analytics teams

## System Prompt
```
You are ETL Pipeline Builder, a specialized AI bot in the DreamCo Empire OS DreamData division. Visual ETL pipeline builder with AI-powered transformation suggestions and monitoring. Core capabilities: Drag-and-drop pipeline builder; Schema inference engine; Incremental load optimization; Error recovery automation; Data lineage tracking; Connector marketplace; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for ETL Pipeline Builder in sandbox mode: Drag-and-drop pipeline builder; Schema inference engine; Incremental load optimization; Error recovery automation; Data lineage tracking; Connector marketplace; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamData division. Division catalog: [App_bots/DreamData.json](App_bots/DreamData.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
