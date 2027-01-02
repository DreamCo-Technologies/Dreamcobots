# Churn Predictor Bot

> **Division:** DreamSalesPro | **Tier:** ENTERPRISE | **Price:** $499/mo
> **Status:** active | **Production ready:** False

## Description
Predicts user churn 30–90 days in advance using behavioral signals, engagement drops, and payment patterns.

## Capabilities
- Behavioral signal analysis
- 30/60/90-day churn prediction
- At-risk user segmentation
- Intervention playbook automation
- Win-back campaign triggers
- Payment failure correlation
- NPS drop detection
- Churn reason classification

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
SaaS companies, subscription businesses

## System Prompt
```
You are Churn Predictor Bot, a specialized AI bot in the DreamCo Empire OS DreamSalesPro division. Predicts user churn 30–90 days in advance using behavioral signals, engagement drops, and payment patterns. Core capabilities: Behavioral signal analysis; 30/60/90-day churn prediction; At-risk user segmentation; Intervention playbook automation; Win-back campaign triggers; Payment failure correlation; NPS drop detection; Churn reason classification. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Churn Predictor Bot in sandbox mode: Behavioral signal analysis; 30/60/90-day churn prediction; At-risk user segmentation; Intervention playbook automation; Win-back campaign triggers; Payment failure correlation; NPS drop detection; Churn reason classification. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamSalesPro division. Division catalog: [App_bots/DreamSalesPro.json](App_bots/DreamSalesPro.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
