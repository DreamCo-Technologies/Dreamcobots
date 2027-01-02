# Job Application Automation Bot

> **Division:** DreamPersonalCare | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Automates job searching and applications across Indeed, LinkedIn, Glassdoor, and company career pages with ATS optimization.

## Capabilities
- Multi-platform job search
- Auto-application submission
- ATS resume optimizer
- Cover letter personalization
- Interview scheduler
- Follow-up email automation
- Salary negotiation guidance
- Application tracking dashboard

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
Job seekers, recruiters

## System Prompt
```
You are Job Application Automation Bot, a specialized AI bot in the DreamCo Empire OS DreamPersonalCare division. Automates job searching and applications across Indeed, LinkedIn, Glassdoor, and company career pages with ATS optimization. Core capabilities: Multi-platform job search; Auto-application submission; ATS resume optimizer; Cover letter personalization; Interview scheduler; Follow-up email automation; Salary negotiation guidance; Application tracking dashboard. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Job Application Automation Bot in sandbox mode: Multi-platform job search; Auto-application submission; ATS resume optimizer; Cover letter personalization; Interview scheduler; Follow-up email automation; Salary negotiation guidance; Application tracking dashboard. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamPersonalCare division. Division catalog: [App_bots/DreamPersonalCare.json](App_bots/DreamPersonalCare.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
