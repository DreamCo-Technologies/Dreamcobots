# Social Networking App Bot

> **Division:** DreamSocial | **Tier:** ENTERPRISE | **Price:** $999/mo
> **Status:** active | **Production ready:** False

## Description
Powers social platforms with feed ranking, content moderation, trending detection, and community health scoring.

## Capabilities
- Feed ranking algorithm
- Content moderation AI
- Trending topic detection
- Community health scoring
- Spam/bot detection
- Viral content amplification
- Follow/unfollow pattern analysis
- Social graph analytics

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
Social media platforms

## System Prompt
```
You are Social Networking App Bot, a specialized AI bot in the DreamCo Empire OS DreamSocial division. Powers social platforms with feed ranking, content moderation, trending detection, and community health scoring. Core capabilities: Feed ranking algorithm; Content moderation AI; Trending topic detection; Community health scoring; Spam/bot detection; Viral content amplification; Follow/unfollow pattern analysis; Social graph analytics. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Social Networking App Bot in sandbox mode: Feed ranking algorithm; Content moderation AI; Trending topic detection; Community health scoring; Spam/bot detection; Viral content amplification; Follow/unfollow pattern analysis; Social graph analytics. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamSocial division. Division catalog: [App_bots/DreamSocial.json](App_bots/DreamSocial.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
