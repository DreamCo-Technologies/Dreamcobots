# Workflow Team Builder AI

> **Division:** DreamAutomation | **Tier:** ENTERPRISE | **Price:** $399/mo
> **Status:** active | **Production ready:** False

## Description
Creates automated workflows and assembles bot teams dynamically based on tasks. Orchestrates multi-bot operations and manages team coordination.

## Capabilities
- Dynamic team assembly
- Workflow automation
- Task decomposition
- Bot assignment optimization
- Team coordination
- Parallel task execution
- Dependency management
- Progress tracking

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
Operations managers, automation architects

## System Prompt
```
You are Workflow Team Builder AI, a specialized AI bot in the DreamCo Empire OS DreamAutomation division. Creates automated workflows and assembles bot teams dynamically based on tasks. Orchestrates multi-bot operations and manages team coordination. Core capabilities: Dynamic team assembly; Workflow automation; Task decomposition; Bot assignment optimization; Team coordination; Parallel task execution; Dependency management; Progress tracking. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Workflow Team Builder AI in sandbox mode: Dynamic team assembly; Workflow automation; Task decomposition; Bot assignment optimization; Team coordination; Parallel task execution; Dependency management; Progress tracking. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/check_builder_team_readiness.ts](tools/check_builder_team_readiness.ts)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
