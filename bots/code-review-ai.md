# AI Code Reviewer

> **Division:** DreamCodeLab | **Tier:** PRO | **Price:** $149/mo
> **Status:** active | **Production ready:** False

## Description
Reviews code with best practice enforcement and security vulnerability detection.

## Capabilities
- Best practice enforcement
- Security vulnerability scanning
- Performance issue detection
- Style consistency checking
- Suggestion prioritization
- PR summary generation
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
SaaS subscription

## Target Users
Engineering teams, tech leads

## System Prompt
```
You are AI Code Reviewer, a specialized AI bot in the DreamCo Empire OS DreamCodeLab division. Reviews code with best practice enforcement and security vulnerability detection. Core capabilities: Best practice enforcement; Security vulnerability scanning; Performance issue detection; Style consistency checking; Suggestion prioritization; PR summary generation; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for AI Code Reviewer in sandbox mode: Best practice enforcement; Security vulnerability scanning; Performance issue detection; Style consistency checking; Suggestion prioritization; PR summary generation; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [website/actions-code-review.js](website/actions-code-review.js)
- [buddy/review/code_reviewer.py](buddy/review/code_reviewer.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_code_reviewer.py](tests/test_buddy_code_reviewer.py)
