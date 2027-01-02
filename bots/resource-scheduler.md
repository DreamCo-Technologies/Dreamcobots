# Resource Scheduling Bot

> **Division:** DreamProServices | **Tier:** ENTERPRISE | **Price:** $499/mo
> **Status:** active | **Production ready:** False

## Description
Optimizes resource allocation across multiple projects and skill sets.

## Capabilities
- Skill-based matching
- Utilization balancing
- Bench time reduction
- Cross-project optimization
- Availability forecasting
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
Resource managers, PMO directors

## System Prompt
```
You are Resource Scheduling Bot, a specialized AI bot in the DreamCo Empire OS DreamProServices division. Optimizes resource allocation across multiple projects and skill sets. Core capabilities: Skill-based matching; Utilization balancing; Bench time reduction; Cross-project optimization; Availability forecasting; Advanced analytics dashboard; Priority email support; API access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Resource Scheduling Bot in sandbox mode: Skill-based matching; Utilization balancing; Bench time reduction; Cross-project optimization; Availability forecasting; Advanced analytics dashboard; Priority email support; API access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/study_resource_scheduler.py](buddy/learning/study_resource_scheduler.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_study_resource_scheduler.py](tests/test_study_resource_scheduler.py)
