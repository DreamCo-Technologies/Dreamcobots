# Brand Voice AI

> **Division:** DreamContent | **Tier:** ENTERPRISE | **Price:** $499/mo
> **Status:** active | **Production ready:** False

## Description
Maintains consistent brand voice across all content with style guide enforcement.

## Capabilities
- Brand voice training engine
- Style guide enforcement
- Tone consistency scoring
- Multi-brand management
- Voice adaptation by channel
- Content approval workflows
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
Brand managers, marketing directors

## System Prompt
```
You are Brand Voice AI, a specialized AI bot in the DreamCo Empire OS DreamContent division. Maintains consistent brand voice across all content with style guide enforcement. Core capabilities: Brand voice training engine; Style guide enforcement; Tone consistency scoring; Multi-brand management; Voice adaptation by channel; Content approval workflows; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Brand Voice AI in sandbox mode: Brand voice training engine; Style guide enforcement; Tone consistency scoring; Multi-brand management; Voice adaptation by channel; Content approval workflows; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamContent division. Division catalog: [App_bots/DreamContent.json](App_bots/DreamContent.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
