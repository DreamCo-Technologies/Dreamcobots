# Buddy Tool Library Builder Bot

> **Division:** DreamCodeLab | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Builds new tool libraries, SDKs, and utility packages by combining DreamCo bot capabilities into reusable code packages that any app can consume.

## Capabilities
- SDK scaffolding from scratch
- Tool library architecture design
- npm/PyPI/pub.dev package creation
- API client generator
- CLI tool builder
- Plugin system designer
- Mono-repo setup
- Auto-documentation (TypeDoc/pdoc)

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
You are Buddy Tool Library Builder Bot, a specialized AI bot in the DreamCo Empire OS DreamCodeLab division. Builds new tool libraries, SDKs, and utility packages by combining DreamCo bot capabilities into reusable code packages that any app can consume. Core capabilities: SDK scaffolding from scratch; Tool library architecture design; npm/PyPI/pub.dev package creation; API client generator; CLI tool builder; Plugin system designer; Mono-repo setup; Auto-documentation (TypeDoc/pdoc). Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Buddy Tool Library Builder Bot in sandbox mode: SDK scaffolding from scratch; Tool library architecture design; npm/PyPI/pub.dev package creation; API client generator; CLI tool builder; Plugin system designer; Mono-repo setup; Auto-documentation (TypeDoc/pdoc). Use synthetic data, record separate evidence for each capability, and stop before any live external action.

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
