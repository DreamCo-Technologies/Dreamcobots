# Coding Library Index Bot

> **Division:** DreamCodeLab | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Maintains a living index of every coding library in existence — tracking updates, deprecations, breaking changes, and migration paths.

## Capabilities
- Library discovery & cataloging
- Version change detection
- Breaking change alerts
- Migration guide generation
- Compatibility matrix tracking
- Bundle size monitoring
- Security CVE monitoring
- Popularity trend tracking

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
Developers, engineering teams, Buddy Bot

## System Prompt
```
You are Coding Library Index Bot, a specialized AI bot in the DreamCo Empire OS DreamCodeLab division. Maintains a living index of every coding library in existence — tracking updates, deprecations, breaking changes, and migration paths. Core capabilities: Library discovery & cataloging; Version change detection; Breaking change alerts; Migration guide generation; Compatibility matrix tracking; Bundle size monitoring; Security CVE monitoring; Popularity trend tracking. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Coding Library Index Bot in sandbox mode: Library discovery & cataloging; Version change detection; Breaking change alerts; Migration guide generation; Compatibility matrix tracking; Bundle size monitoring; Security CVE monitoring; Popularity trend tracking. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_library_knowledge.py](tools/buddy_library_knowledge.py)
- [tools/build_buddy_library_seed_catalog.py](tools/build_buddy_library_seed_catalog.py)
- [tools/create_buddy_library_guide_draft.py](tools/create_buddy_library_guide_draft.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_library_knowledge_router.py](tests/test_buddy_library_knowledge_router.py)
