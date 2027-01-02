# Buddy Real-Time Chat and Distributed Runtime Integration

**Status:** Proposed implementation contract. This document expands Buddy's runtime instructions and the existing `docs/CHATBOT_RUNTIME_ENGINEERING_HANDBOOK.md`. It does not claim that Redis, a Python service, new WebSocket routes, or worker infrastructure have been deployed.

## Objective

Add the reusable engineering patterns from Stephen Sanwo's full-stack chatbot tutorial to Buddy without copying its demo's unsafe or obsolete implementation details and without creating a competing chat stack.

Buddy should be able to design, implement, test, and operate secure real-time conversations that support concurrent users, resumable history, provider-neutral inference, distributed workers, and Dream Brain memory.

## Repository fit

The current canonical application is an Express/TypeScript service with PostgreSQL/Drizzle storage, existing conversation/message APIs, provider integrations, Buddy model policy, and a React/Vite client. The repository already has:

- `docs/CHATBOT_RUNTIME_ENGINEERING_HANDBOOK.md` — security, Redis lifecycle, streaming, queue recovery, observability, and staged release rules.
- `server/routes.ts` — canonical API route registration and existing chat/task surfaces.
- `server/storage.ts` and `shared/schema.ts` — durable conversation and message storage contracts.
- `server/provider_integrations/` — provider-specific integrations.
- `server/seed-buddy-bot.ts` — Buddy's canonical capabilities and system prompt.
- `client/` — the existing React/Vite interface.

Do not create duplicate session authorities, message stores, provider routers, chat pages, or orchestrators. Inventory exact current route behavior and test coverage before wiring new infrastructure.

## Target architecture

```mermaid
flowchart TD
  UI[Existing React chat client] --> AUTH[Existing authenticated API]
  AUTH --> POLICY[Validation, tenant policy, rate limits]
  POLICY --> CHAT[Conversation service]
  CHAT --> DB[(PostgreSQL / Drizzle)]
  CHAT --> BRAIN[Dream Brain retrieval and durable memory]
  CHAT --> STREAM[Existing SSE stream or approved WebSocket gateway]
  CHAT --> JOBS[Redis Streams job queue when async work is justified]
  JOBS --> WORKER[Isolated worker process]
  WORKER --> MODEL[Provider-neutral model adapters]
  MODEL --> WORKER
  WORKER --> EVENTS[Versioned result events]
  EVENTS --> CHAT
  CHAT --> UI
  CHAT --> AUDIT[Audit, usage, tracing and metrics]
```

Redis is an optional operational layer for ephemeral state, distributed rate limiting, caching, coordination, and queued jobs. PostgreSQL remains the durable conversation store; Dream Brain remains the durable knowledge/memory system. The architecture must work without Redis for features that do not require distributed coordination.

## Tutorial concepts to adopt

| Tutorial concept | Buddy implementation |
|---|---|
| Application architecture | Maintain a reviewed architecture decision record and service boundaries |
| FastAPI routes and dependency injection | Use existing Express routes by default; use FastAPI only for a separately justified Python service |
| UUID chat token | Use authenticated owner/tenant-bound opaque session IDs; an ID is never authentication |
| WebSocket connection manager | Use a lifecycle-managed transport gateway with per-user/tenant authorization, limits, cancellation, and cleanup |
| Redis client | Use maintained Node `redis` or Python `redis.asyncio`, pinned and tested |
| Redis Streams producer/consumer | Use versioned job envelopes, consumer groups, pending recovery, idempotency, retries, and dead-letter handling |
| RedisJSON chat records | Keep durable messages in PostgreSQL; use RedisJSON only if provisioned, capability-detected, and justified |
| Background inference worker | Isolate slow inference and long-running tasks from web request processes |
| Hugging Face inference | Implement as an optional provider adapter with pinned model revision, license review, quota/cost policy, and server-side credentials |
| Last-four-message memory | Replace fixed message count with token-budgeted context compilation using summary + relevant retrieval + recent turns |
| Refresh-token endpoint | Resume from authenticated conversation/event cursors; do not mint an unauthenticated bearer token |
| Multiple Postman clients | Add automated multi-user, multi-tenant, concurrency, reconnect, and worker-recovery integration tests |

## Canonical event and job contracts

Every asynchronous job should carry a validated, versioned envelope with:

- `schemaVersion`, `jobId`, `idempotencyKey`, `correlationId`;
- authenticated `tenantId`, `actorId`, `conversationId`, and authorization context resolved by the server;
- `kind`, `createdAt`, `deadlineAt`, `attempt`, and bounded priority;
- provider/model target only after model policy validation;
- a reference to authorized input data, not copied secrets or unbounded transcripts.

Every client-facing event should carry a stable `eventId`, `conversationId`, sequence/cursor, timestamp, event type, and typed payload. Terminal event types must distinguish completed, refused, failed, timed out, and cancelled. A reconnect can replay authorized events after a cursor without re-running tools or repeating external side effects.

## Queue processing rules

1. Publish only validated envelopes.
2. Consume through a Redis Streams consumer group when distributed work is enabled.
3. Claim abandoned pending entries after a bounded idle threshold.
4. Enforce one end-to-end deadline and bounded retry policy.
5. Make handlers idempotent; use durable idempotency records for side effects.
6. Acknowledge only after durable result and audit writes succeed.
7. Route exhausted or malformed jobs to a dead-letter stream with redacted diagnostics.
8. Do not delete a result before its intended authorized consumer has acknowledged it.
9. Apply backpressure and per-tenant concurrency quotas.
10. On Redis loss, fail closed for operations that require global coordination; do not silently use per-process memory.

## Security and privacy

- Authenticate all protected chat and socket connections.
- Resolve tenant membership and conversation ownership on the server.
- Validate origin, CORS, payload size, message schema, and connection limits.
- Use secure, HttpOnly cookies and CSRF protections for browser session flows.
- Rotate and expire sessions; support logout/revocation.
- Never place provider keys, raw bearer tokens, or unnecessary personal data in Redis, logs, URLs, browser storage, or fixtures.
- Redact message content in telemetry by default.
- Enforce retention, export, and deletion rights across PostgreSQL, caches, streams, and backups according to the canonical data policy.
- Keep all external actions behind existing approval and audit gates.

## Provider and memory policy

Provider adapters must expose provider/model identity, pinned revision, modality and context capabilities, streaming support, deadlines, cancellation, retry classification, quota/error normalization, usage/cost accounting, health, and fallback eligibility.

Dream Brain memory is not equivalent to a short chat transcript. Build context from system policy, the active task, permission-filtered durable memory, retrieved evidence, a compact conversation summary, and recent turns. Enforce token and data-access budgets. Invalidate caches when permissions, source versions, or deletion requests change. Do not use private holdouts or training-only material in online retrieval.

## Delivery sequence and PR boundaries

### PR A — Buddy capability and engineering contract
- Extend Buddy's seeded capabilities and system prompt with this architecture.
- Link the existing runtime handbook and this integration contract.
- Preserve truthful readiness language.
- No new runtime dependencies or production claims.

### PR B — Chat contract and transport audit
- Inventory existing chat, stream, auth, storage, and UI paths.
- Define versioned event/error/session contracts.
- Add route-coverage and tenant-isolation tests.
- Decide SSE versus WebSocket per actual interaction requirements.

### PR C — Redis adapter and distributed limits
- Add a maintained Redis client only after compatibility and deployment support are confirmed.
- Implement lifecycle, health, namespaced keys, TTLs, distributed rate limits, and shutdown.
- Add deterministic unit tests and ephemeral-Redis integration tests.
- Feature-flag rollout with explicit failure policy and rollback.

### PR D — Worker queue and recovery
- Add consumer groups, pending recovery, idempotency, bounded retries, dead-letter stream, and durable acknowledgements.
- Isolate inference/tool execution from HTTP request handling.
- Test duplicate delivery, crash/reclaim, queue lag, poison messages, and tenant isolation.

### PR E — Resumable real-time chat
- Add authenticated streaming transport, event IDs/cursors, heartbeat, cancellation, backpressure, and reconnect.
- Reuse the existing React chat UI and PostgreSQL conversation history.
- Test concurrent clients and reconnect during active inference.

### PR F — Provider and Dream Brain integration
- Normalize provider adapters and enforce model policy, licensing, privacy, cost, and timeout controls.
- Add token-budgeted context assembly and durable memory retrieval.
- Add usage accounting and cache invalidation tests.

### PR G — Production verification
- Run CI, security review, load tests, multi-instance tests, failure injection, staging smoke tests, and rollback rehearsal.
- Attach exact commit/run IDs and redacted artifacts.
- Promote each capability only through the repository's documented evidence lifecycle.

## Acceptance criteria

- Existing Buddy chat and conversation history remain functional.
- Unauthenticated, cross-tenant, and unauthorized conversation access is rejected.
- Redis is optional until a reviewed feature flag and environment are provisioned.
- No retired `aioredis` or unverified RedisJSON module dependency is introduced.
- Worker jobs survive process restarts without duplicate side effects or lost acknowledgements.
- Client reconnect resumes only its authorized conversation and does not replay external actions.
- Provider failures, quota exhaustion, cancellation, and Redis outages have explicit outcomes.
- Logs and metrics contain correlation metadata but no secrets or raw private prompts.
- CI tests pass on the exact PR commit; integration and live evidence are recorded separately.
- Documentation, prompts, mocks, and unit tests are never represented as proof of production deployment.

## Source attribution

This design adapts general engineering concepts from Stephen Sanwo's tutorial, *The AI Chatbot Handbook – How to Build an AI Chatbot with Redis, Python, and GPT*. The repository implementation intentionally modernizes the client libraries, queue semantics, authentication, memory model, and deployment assumptions.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [server/routes.ts](../server/routes.ts); focused test: [tests/conversation-owner-isolation.test.mjs](../tests/conversation-owner-isolation.test.mjs).
- Component: [server/storage.ts](../server/storage.ts); focused test: [tests/conversation-turn-idempotency.test.mjs](../tests/conversation-turn-idempotency.test.mjs).
