# Buddy Model Routing and Local Chat: Production Integration

**Status:** Authenticated owner-scoped preferences, Buddy conversation API integration, and a loopback-only Ollama chat adapter are implemented in this change. Universal multi-provider dispatch, benchmark-backed quality routing, and production deployment are not claimed.

## User controls

The Model Lab supports seven strategies: automatic quality/efficiency, verified open-source only, open-weight/self-host, frontier, Buddy-native, custom provider/model, and model council. Preferences include providers, exact catalog model ID, tier, quality/cost/latency/privacy priorities, minimum quality floor, maximum cost ceiling, candidate count, and owner-only discovery.

The verified open-source shortlist remains empty unless an exact catalog entry has verified license evidence. Open-weight is not equivalent to open-source. The current local Ollama adapter does not label a model open-source merely because it is hosted locally.

## Authenticated chat path

The Buddy browser client now uses the existing same-origin authenticated APIs:

- `GET /api/conversations` to locate owner-scoped conversation history.
- `POST /api/conversations` to create a new conversation.
- `GET /api/conversations/:id` to restore authorized history.
- `POST /api/conversations/:id/stream` for server-sent event chat output.

The client preserves the active conversation ID in browser storage, supports a new-chat action, restores history on the authenticated backend origin, and renders streamed assistant text using text nodes (not HTML injection). The server still enforces OAuth identity, owner-scoped storage, and same-origin write requests.

## Local model dispatch

Both one-shot and streaming conversation endpoints use `server/buddy-local-chat-adapter.ts`. The old fixed-model OpenAI conversation path is no longer used by these routes.

The adapter:

- accepts only a backend-configured loopback Ollama-compatible endpoint;
- requires `LOCAL_MODEL_ID` to exactly match `LOCAL_MODEL_ALLOWED_MODELS`;
- requires an immutable `sha256:<64 hex>` `LOCAL_MODEL_REVISION`;
- checks the loaded Ollama model name and digest against live `/api/tags` inventory on each request;
- bounds message count, message size, output size, and request timeout;
- supports cancellation and SSE deltas;
- returns model/revision, token usage where supplied, latency, and an explicit unknown local-compute-cost receipt;
- never falls back to a paid provider.

For an unbenchmarked model, the default quality floor blocks execution. The owner must explicitly set the minimum quality floor to zero in saved preferences to accept unbenchmarked quality. This does not turn unknown quality into a passing benchmark.

`open_source`, frontier, council, Buddy-native model execution, and unimplemented custom providers remain blocked. A local endpoint is not proof of an open-source license. A positive cost ceiling is not price evidence. No paid provider call is made from the chat routes.

## Backend configuration

Configure the Buddy backend process, not the Pages frontend:

```bash
LOCAL_MODEL_BASE_URL=http://127.0.0.1:11434/v1
LOCAL_MODEL_ID=qwen2.5-coder:7b
LOCAL_MODEL_ALLOWED_MODELS=qwen2.5-coder:7b
LOCAL_MODEL_REVISION=sha256:<64-hex-digest>
LOCAL_MODEL_CONTEXT_TOKENS=32768
LOCAL_MODEL_MAX_OUTPUT_TOKENS=2048
```

Replace the model ID with the exact model installed in Ollama. Replace the revision placeholder with the actual digest reported by the live Ollama inventory. The model must be present and loaded. Never put these values, or any credentials, into browser local storage or public Pages assets.

In the Model Lab, select `open_weight` with provider `Ollama` (or `auto` with no conflicting provider preference) and set minimum quality to zero only if you explicitly accept the lack of a verified benchmark. The backend rejects a nonzero quality floor without benchmark evidence. It estimates input tokens conservatively, removes oldest conversation context first while preserving the system prompt and newest turn, and blocks rather than silently truncating if the request still exceeds the configured input budget.

## Preference persistence and security

- `buddy_model_preferences` stores validated preference metadata only; it does not store API keys, arbitrary endpoints, or paid approval tokens.
- PostgreSQL row-level security is enabled and forced. Owner transactions set transaction-local `app.owner_id` and reject superuser/BYPASSRLS roles.
- Preference GET/PUT routes require verified OAuth identity; writes are same-origin and rate-limited.
- The selection planner remains allowlist-filtered. Its candidate list is not itself execution authorization.
- Discovery remains owner-only.
- The browser never receives backend provider secrets. The current local chat route is text-only: it does not invoke tools, browse, execute code, access repository files, send messages, or perform external actions. The system prompt explicitly tells the model not to claim those actions were executed.

## Remaining production gates

1. Add a shared dispatcher that all inference surfaces must call; no direct provider invocation may bypass it.
2. Integrate frontier providers only after exact model IDs, current prices, per-request approvals, data-classification rules, quality/reliability evidence, and cost receipts are enforced.
3. Add verified license and commercial-use evidence before enabling the open-source-only strategy.
4. Add signed task-specific benchmark receipts and measured context/reliability limits for each exact model revision.
5. Persist a durable usage/cost ledger for both local and hosted inference. Local API billing is not incurred, but local compute/electricity cost is currently unmeasured.
6. Extend adapter conformance and no-paid-call-without-approval tests across all 120 independent MasterBot and Domain Model targets.
7. Test reconnect/replay, conversation deletion, concurrency, load, worker recovery, and provider timeout behavior before production promotion.

Apply `migrations/20261217_buddy_model_preferences.sql` before deploying the preference feature, using the approved database migration identity:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/20261217_buddy_model_preferences.sql
```

Verify that the table exists and RLS is enabled and forced before releasing the application.

## GitHub Pages boundary

GitHub Pages is static hosting. It can test the Buddy UI, 100 interface presets, theme persistence, filters, and local planning preview. It cannot host the authenticated API, Ollama loopback endpoint, private provider credentials, or persistent workers. The Pages client therefore labels its response as a local routing preview and does not claim an AI model answered. For real local chat, serve Buddy from the authenticated backend origin with the Ollama runtime configured.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [server/buddy-local-chat-adapter.ts](../server/buddy-local-chat-adapter.ts); focused test: [tests/buddy-local-chat-adapter.test.ts](../tests/buddy-local-chat-adapter.test.ts).
