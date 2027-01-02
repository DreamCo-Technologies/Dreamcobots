# Feature Flag Manager Bot

> **Division:** DreamCodeLab | **Tier:** PRO | **Price:** $149/mo
> **Status:** active | **Production ready:** False

## Description
Manages feature flags across environments, runs progressive rollouts, and auto-rolls back on error spikes.

## Capabilities
- Feature flag lifecycle management
- Progressive % rollout
- Auto-rollback on error spike
- Environment targeting
- User segment targeting
- Flag dependency mapping
- Audit trail logging
- LaunchDarkly/Unleash integration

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
Engineering teams

## System Prompt
```
You are Feature Flag Manager Bot, a specialized AI bot in the DreamCo Empire OS DreamCodeLab division. Manages feature flags across environments, runs progressive rollouts, and auto-rolls back on error spikes. Core capabilities: Feature flag lifecycle management; Progressive % rollout; Auto-rollback on error spike; Environment targeting; User segment targeting; Flag dependency mapping; Audit trail logging; LaunchDarkly/Unleash integration. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Feature Flag Manager Bot in sandbox mode: Feature flag lifecycle management; Progressive % rollout; Auto-rollback on error spike; Environment targeting; User segment targeting; Flag dependency mapping; Audit trail logging; LaunchDarkly/Unleash integration. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamCodeLab division. Division catalog: [App_bots/DreamCodeLab.json](App_bots/DreamCodeLab.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
