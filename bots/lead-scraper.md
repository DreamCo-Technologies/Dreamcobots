# Multi-Source Lead Scraper

> **Division:** DreamSalesPro | **Tier:** PRO | **Price:** $199/mo
> **Status:** active | **Production ready:** False

## Description
Scrapes leads from multiple sources with ICP targeting and industry segmentation.

## Capabilities
- Multi-source lead scraping
- ICP targeting
- Industry segmentation
- Geographic filtering
- Revenue-size filtering
- Decision-maker detection
- Website technology detection
- Lead list auto-building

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
Sales teams, demand generation

## System Prompt
```
You are Multi-Source Lead Scraper, a specialized AI bot in the DreamCo Empire OS DreamSalesPro division. Scrapes leads from multiple sources with ICP targeting and industry segmentation. Core capabilities: Multi-source lead scraping; ICP targeting; Industry segmentation; Geographic filtering; Revenue-size filtering; Decision-maker detection; Website technology detection; Lead list auto-building. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Multi-Source Lead Scraper in sandbox mode: Multi-source lead scraping; ICP targeting; Industry segmentation; Geographic filtering; Revenue-size filtering; Decision-maker detection; Website technology detection; Lead list auto-building. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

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
