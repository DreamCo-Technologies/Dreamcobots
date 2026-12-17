# Buddy GitHub Pages and Chat Runtime Boundary

**Status:** Pages preview is testable; full live model chat is not yet wired to the public static page.  
**Canonical chat UI:** `website/buddy.html` / `website/buddy.js`  
**Canonical server chat APIs:** `/api/conversations`, `/api/conversations/:id/messages`, and `/api/conversations/:id/stream`.

## What GitHub Pages can test

- The Buddy page shell and navigation.
- The 100-view Interface Studio, its filters, theme tokens, and local persistence.
- Local specialist matching from the generated catalog.
- Local task packet creation and browser-side task list behavior.
- Static documentation and workflow evidence links.

The static preview does not make an LLM request. Its answer is a deterministic local routing/plan preview, explicitly labeled as such. A task packet is not a running task.

## What requires a backend

A real chat session requires the existing authenticated conversation API, owner-scoped PostgreSQL conversation/message storage, a policy-approved inference adapter, server-side credentials, token/context budgeting, usage and cost receipts, cancellation/timeouts, and audit logging. The backend route is not the same thing as a model call from GitHub Pages.

The current frontend's static route path does not call `/api/conversations/:id/messages`; it prepares a local capability route. The server conversation API has a fixed OpenAI chat path behind a fail-closed model-preference guard. A loopback-only OpenAI-compatible local adapter is now invoked by both one-shot and streaming conversation routes. It is intentionally narrow: only a backend-host loopback endpoint with an exact configured model allowlist and SHA-256 digest verified against Ollama's live model inventory can execute. This is not yet the universal dispatcher; frontier, Buddy-native, and arbitrary custom provider routes remain blocked.

## Model and spending policy

- Never expose provider API keys in HTML, JavaScript, browser storage, Pages build artifacts, or query parameters.
- Never treat the label "Free" as evidence that inference has zero cost. A hosted API may be billable even if the user did not pay directly.
- No paid request without explicit approval for that request, a positive budget ceiling, current exact input/output pricing, and a usage receipt.
- No silent fallback from open-source/local/custom choices to a paid frontier provider.
- Unknown model IDs, licenses, prices, context limits, data policies, and quality evidence fail closed.
- Local OpenAI-compatible endpoints require an operator-configured endpoint, an exact model allowlist, HTTPS or explicit loopback-only HTTP, bounded timeout/body size, and server-side credentials if any.
- A model-selection plan or provider connector marked `contract_only` is not an inference adapter.

## Required next implementation sequence

1. Complete a shared dispatcher for all eligible adapters that consumes owner preferences and per-request approval, budget, data classification, and exact model ID. The local-only route is the first narrow adapter, not universal routing.
2. Integrate the existing OpenAI-compatible and native provider runtime modules through server-side adapters; do not copy credentials into the Pages client.
3. Add deployment-level Ollama startup/readiness checks and load-test the bounded streaming adapter; per-request loaded-model digest verification and stream response bounds are now implemented.
4. Make both one-shot and streaming conversation routes call the same dispatcher and persist provider/model/token/cost/latency receipts.
5. Connect the Buddy frontend to authenticated conversation create/list/get/message/stream APIs when served from the authenticated backend origin.
6. Wire the local adapter through the shared dispatcher; add provider adapter contract tests, tenant-isolation tests, no-paid-call-without-approval tests, cost-budget tests, stream cancellation/reconnect tests, and exact-head CI.
7. Only then enable live model chat on the backend deployment. GitHub Pages remains a static frontend and must use a same-origin authenticated backend deployment; do not weaken the same-origin/CSRF checks to make a cross-origin demo work.

## Current truthful status

| Capability | Status |
|---|---|
| 100 interface presets and client-side switcher | Implemented; repository test pending CI |
| GitHub Pages UI preview | Testable; no provider calls |
| Local specialist matching/task packet | Implemented as local planning only |
| Authenticated server conversation API | Exists; owner-scoped backend path |
| Buddy frontend wired to server conversations | Implemented for authenticated same-origin backend; Pages remains preview-only |
| Universal policy-aware provider dispatcher | Not implemented; local-only route is wired |
| Loopback local inference adapter | Wired into one-shot and streaming routes; requires backend env configuration, live Ollama digest match, and explicit quality-floor opt-out |
| Frontier/custom provider execution | Not production-ready |
| Local model receipt | Model/revision, token usage when returned, latency, and zero provider API cost note; local compute cost remains unknown |
| 120-target runtime dispatch conformance | Not verified |

This document records the gap so a future build cannot confuse a static UI preview, a route plan, a connected credential, and an actual model response.

## Local chat backend configuration

For a local Buddy backend with an Ollama-compatible server listening on loopback, configure these values in the backend process environment (never in GitHub Pages JavaScript):

```bash
LOCAL_MODEL_BASE_URL=http://127.0.0.1:11434/v1
LOCAL_MODEL_ID=qwen2.5-coder:7b
LOCAL_MODEL_ALLOWED_MODELS=qwen2.5-coder:7b
LOCAL_MODEL_REVISION=sha256:<64-hex-digest>
```

The revision must be the actual immutable SHA-256 digest for the model artifact; do not copy the placeholder text. The server rejects non-loopback endpoints, unlisted model IDs, missing revisions, and nonzero minimum-quality floors without benchmark evidence. In the Model Lab, select a local/open-weight route and set the minimum quality floor to zero only if you accept that the local model has not yet met a verified benchmark threshold. No automatic paid fallback exists.

The API reports provider API cost as unknown/null rather than claiming local compute is free. Electricity, hardware depreciation, and host costs are not measured.
