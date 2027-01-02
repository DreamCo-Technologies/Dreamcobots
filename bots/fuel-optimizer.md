# Fuel Cost Optimizer

> **Division:** DreamTransport | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Optimizes fuel costs with station pricing analysis and consumption tracking.

## Capabilities
- Fuel station price comparison
- Consumption trend analysis
- Fuel card management
- Theft detection algorithms
- Carbon emission reporting
- Budget forecasting tools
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
Fleet managers, finance departments

## System Prompt
```
You are Fuel Cost Optimizer, a specialized AI bot in the DreamCo Empire OS DreamTransport division. Optimizes fuel costs with station pricing analysis and consumption tracking. Core capabilities: Fuel station price comparison; Consumption trend analysis; Fuel card management; Theft detection algorithms; Carbon emission reporting; Budget forecasting tools; Advanced analytics dashboard; Priority email support. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Fuel Cost Optimizer in sandbox mode: Fuel station price comparison; Consumption trend analysis; Fuel card management; Theft detection algorithms; Carbon emission reporting; Budget forecasting tools; Advanced analytics dashboard; Priority email support. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-cost-optimizer.ts](server/buddy-cost-optimizer.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-cost-optimizer.test.ts](tests/buddy-cost-optimizer.test.ts)
