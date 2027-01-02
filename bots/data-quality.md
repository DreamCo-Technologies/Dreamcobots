# Data Quality Monitor

> **Division:** DreamData | **Tier:** PRO | **Price:** $299/mo
> **Status:** active | **Production ready:** False

## Description
Continuous data quality monitoring with anomaly detection and alerting.

## Capabilities
- Data profiling automation
- Anomaly detection engine
- Freshness monitoring
- Completeness scoring
- Quality trend dashboards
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
SaaS subscription

## Target Users
Data engineers, analytics teams

## System Prompt
```
You are Data Quality Monitor, a specialized AI bot in the DreamCo Empire OS DreamData division. Continuous data quality monitoring with anomaly detection and alerting. Core capabilities: Data profiling automation; Anomaly detection engine; Freshness monitoring; Completeness scoring; Quality trend dashboards; Advanced analytics dashboard; Priority email support; API access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Data Quality Monitor in sandbox mode: Data profiling automation; Anomaly detection engine; Freshness monitoring; Completeness scoring; Quality trend dashboards; Advanced analytics dashboard; Priority email support; API access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/world/data_quality.py](buddy/world/data_quality.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_world_data_quality.py](tests/test_buddy_world_data_quality.py)
