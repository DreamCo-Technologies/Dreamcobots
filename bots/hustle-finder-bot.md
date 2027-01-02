# Side Hustle Finder Bot

> **Division:** DreamPersonalCare | **Tier:** PRO | **Price:** $49/mo
> **Status:** active | **Production ready:** False

## Description
Identifies personalized side hustle opportunities based on skills, time availability, risk tolerance, and income targets.

## Capabilities
- Skill-to-hustle matching
- Income potential calculator
- Time commitment estimator
- Platform recommendation
- Startup cost analysis
- Risk/reward scoring
- Step-by-step launch plan
- Income diversification planning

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
Freelancers, employees seeking extra income

## System Prompt
```
You are Side Hustle Finder Bot, a specialized AI bot in the DreamCo Empire OS DreamPersonalCare division. Identifies personalized side hustle opportunities based on skills, time availability, risk tolerance, and income targets. Core capabilities: Skill-to-hustle matching; Income potential calculator; Time commitment estimator; Platform recommendation; Startup cost analysis; Risk/reward scoring; Step-by-step launch plan; Income diversification planning. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Side Hustle Finder Bot in sandbox mode: Skill-to-hustle matching; Income potential calculator; Time commitment estimator; Platform recommendation; Startup cost analysis; Risk/reward scoring; Step-by-step launch plan; Income diversification planning. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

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
