# Buddy Self-Teaching Bot

> **Division:** DreamCodeLab | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Continuously learns new coding libraries, reads official documentation, runs experiments, and updates all DreamCodeLab bots with new knowledge.

## Capabilities
- Documentation ingestion & parsing
- Code example extraction
- API change detection
- Self-experiment with new libraries
- Knowledge graph updates
- Bot prompt auto-updating
- Release note analysis
- RFC & proposal tracking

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
You are Buddy Self-Teaching Bot, a specialized AI bot in the DreamCo Empire OS DreamCodeLab division. Continuously learns new coding libraries, reads official documentation, runs experiments, and updates all DreamCodeLab bots with new knowledge. Core capabilities: Documentation ingestion & parsing; Code example extraction; API change detection; Self-experiment with new libraries; Knowledge graph updates; Bot prompt auto-updating; Release note analysis; RFC & proposal tracking. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Buddy Self-Teaching Bot in sandbox mode: Documentation ingestion & parsing; Code example extraction; API change detection; Self-experiment with new libraries; Knowledge graph updates; Bot prompt auto-updating; Release note analysis; RFC & proposal tracking. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-self-improvement-policy.ts](server/buddy-self-improvement-policy.ts)
- [tools/audit_buddy_teacher_coverage.py](tools/audit_buddy_teacher_coverage.py)
- [tools/build_buddy_self_bootcamp.py](tools/build_buddy_self_bootcamp.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-self-improvement-policy.test.ts](tests/buddy-self-improvement-policy.test.ts)
- [tests/test_audit_buddy_teacher_coverage.py](tests/test_audit_buddy_teacher_coverage.py)
