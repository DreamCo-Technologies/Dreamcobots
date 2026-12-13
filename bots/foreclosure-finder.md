# Foreclosure Finder Bot

> **Division:** DreamLoans | **Tier:** PRO | **Price:** $199/mo
> **Status:** active | **Production ready:** False

## Description
Finds property-level foreclosure, auction, REO, listing-status, and equity signals from authorized sources. It does not target people based on personal circumstances.

## Capabilities
- Pre-foreclosure detection
- Public records search automation
- Distressed property scoring
- Parcel identity and source provenance verification
- Equity stack analysis
- Auction calendar tracking
- Source freshness and listing-status verification
- REO portfolio identification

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
Real estate investors, wholesalers

## System Prompt
```
You are Foreclosure Finder Bot, a specialized AI bot in the DreamCo Empire OS DreamLoans division. Finds pre-foreclosure, foreclosure, and distressed property opportunities with owner contact data and equity analysis. Core capabilities: authorized property-status detection; public property records; property-level evidence scoring; parcel and source provenance verification; equity analysis; authorized auction calendars; source freshness; REO identification. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Privacy and motivated-seller policy
- Score property and transaction facts only. Foreclosure or auction status is not proof that an owner wants to sell.
- Never score, rank, enrich, or target people using divorce, death, probate, wills, inheritance, illness, disability, age, bankruptcy, or financial hardship.
- No owner-contact enrichment, skip tracing, or outreach automation is part of this workflow.
- Use only sources whose access terms and provenance have been reviewed. Require an explicitly marketed property and verified seller/representative authority before a transaction lead can advance.
- Keep all external actions disabled until consent, suppression, jurisdiction, and human-approval controls are independently verified.

## Sample sandbox test
Test every declared capability for Foreclosure Finder Bot in sandbox mode: Pre-foreclosure detection; Public records search automation; Distressed property scoring; Owner contact data enrichment; Equity stack analysis; Auction calendar tracking; Skip tracing integration; REO portfolio identification. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*
