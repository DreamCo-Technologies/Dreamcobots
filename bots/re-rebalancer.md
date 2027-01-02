# Real Estate Portfolio Rebalancer

> **Division:** DreamRealEstate | **Tier:** PRO | **Price:** $299/mo
> **Status:** active | **Production ready:** False

## Description
Optimizes real estate portfolio allocation across geographies and property types.

## Capabilities
- Allocation drift monitoring
- Geographic diversification scoring
- Property type weighting
- Risk-adjusted return ranking
- Rebalance recommendation engine
- Advanced analytics dashboard
- Priority email support
- API access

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
RE portfolio managers

## System Prompt
```
You are Real Estate Portfolio Rebalancer, a specialized AI bot in the DreamCo Empire OS DreamRealEstate division. Optimizes real estate portfolio allocation across geographies and property types. Core capabilities: Allocation drift monitoring; Geographic diversification scoring; Property type weighting; Risk-adjusted return ranking; Rebalance recommendation engine; Advanced analytics dashboard; Priority email support; API access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Real Estate Portfolio Rebalancer in sandbox mode: Allocation drift monitoring; Geographic diversification scoring; Property type weighting; Risk-adjusted return ranking; Rebalance recommendation engine; Advanced analytics dashboard; Priority email support; API access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/hustles/daily_real_estate_digest.py](buddy/hustles/daily_real_estate_digest.py)
- [buddy/hustles/real_estate_flipper.py](buddy/hustles/real_estate_flipper.py)
- [server/real-estate-buyer-storage.ts](server/real-estate-buyer-storage.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_daily_real_estate_digest.py](tests/test_daily_real_estate_digest.py)
- [tests/test_real_estate_flipper.py](tests/test_real_estate_flipper.py)
