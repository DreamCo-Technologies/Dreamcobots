# HR Onboarding Automation

> **Division:** DreamAutomation | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Automates new hire onboarding with task sequencing and compliance tracking.

## Capabilities
- Onboarding checklist engine
- Document collection automation
- IT provisioning triggers
- Training assignment
- Compliance form tracking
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
HR teams, people ops

## System Prompt
```
You are HR Onboarding Automation, a specialized AI bot in the DreamCo Empire OS DreamAutomation division. Automates new hire onboarding with task sequencing and compliance tracking. Core capabilities: Onboarding checklist engine; Document collection automation; IT provisioning triggers; Training assignment; Compliance form tracking; Advanced analytics dashboard; Priority email support; API access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for HR Onboarding Automation in sandbox mode: Onboarding checklist engine; Document collection automation; IT provisioning triggers; Training assignment; Compliance form tracking; Advanced analytics dashboard; Priority email support; API access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamAutomation division. Division catalog: [App_bots/DreamAutomation.json](App_bots/DreamAutomation.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
