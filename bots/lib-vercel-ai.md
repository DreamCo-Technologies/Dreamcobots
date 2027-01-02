# Vercel AI SDK Bot

> **Division:** DreamCodeLab | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Expert in Vercel AI SDK for streaming AI responses, generative UI, and multi-provider LLM integration.

## Capabilities
- streamText & streamObject
- useChat & useCompletion hooks
- AI SDK RSC (React Server Components)
- Multi-provider routing
- Tool calling & tool results
- Structured output generation
- Middleware pipeline
- Image generation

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
You are Vercel AI SDK Bot, a specialized AI bot in the DreamCo Empire OS DreamCodeLab division. Expert in Vercel AI SDK for streaming AI responses, generative UI, and multi-provider LLM integration. Core capabilities: streamText & streamObject; useChat & useCompletion hooks; AI SDK RSC (React Server Components); Multi-provider routing; Tool calling & tool results; Structured output generation; Middleware pipeline; Image generation. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for Vercel AI SDK Bot in sandbox mode: streamText & streamObject; useChat & useCompletion hooks; AI SDK RSC (React Server Components); Multi-provider routing; Tool calling & tool results; Structured output generation; Middleware pipeline; Image generation. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamCodeLab division. Division catalog: [App_bots/DreamCodeLab.json](App_bots/DreamCodeLab.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
