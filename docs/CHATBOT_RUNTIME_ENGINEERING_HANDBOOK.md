# DreamCo Chatbot Runtime Engineering Handbook

**Status:** Reference architecture and implementation standard. This document is not evidence that the Redis-backed chatbot runtime has been installed, deployed, or production-verified.

## 1. Current repository audit

At the audited `main` revision:

- The Node application declares Express, `express-session`, `express-rate-limit`, and the OpenAI SDK.
- The root application dependency manifest does not declare `redis` or `connect-redis`; no Redis-backed session store is therefore verified as installed.
- `server/oauth-login.ts` uses `express-rate-limit` for OAuth routes. That does not by itself prove distributed rate limiting across multiple application instances.
- `server/seed-buddy-bot.ts` contains Redis session example material, but it is a seed/content file, not evidence that the imports are part of the running server.
- No `aioredis` dependency or production Python Redis client was found in the audited source.
- No dedicated chatbot runtime handbook existed in `docs/` before this document.

Keep these distinctions in release notes: examples, dependencies, configuration, tests, and live runtime evidence are separate states.

## 2. Target architecture

A production chatbot request should pass through:

1. authenticated identity and tenant resolution;
2. request validation and distributed rate limiting;
3. session and conversation-state retrieval;
4. context/memory assembly under a token and data-access budget;
5. provider selection through a stable adapter interface;
6. bounded model/tool execution;
7. streaming response delivery with cancellation and backpressure;
8. durable event/audit recording and usage accounting;
9. session update and safe completion.

Every request carries a correlation ID, authenticated owner/tenant context, deadline, idempotency key where applicable, and a structured outcome.

## 3. Asynchronous Redis and data access

### Client selection

- **Node.js:** use the supported asynchronous `redis` client and await all connection, command, transaction, and shutdown operations. Use a Redis session-store adapter only after its version compatibility with the selected Express session package is verified.
- **Python:** use `redis.asyncio` from the maintained `redis` package. Do not introduce the retired standalone `aioredis` package.
- Pin versions in the lockfile and test the exact versions used in CI. Do not rely on a globally installed Redis client.

### Lifecycle

- Create one managed client per process, connect during controlled startup, and close during graceful shutdown.
- Expose connection health, reconnect attempts, pool saturation, command latency and timeout counts.
- Use bounded connection/read/write timeouts. Reconnect with exponential backoff and jitter; avoid tight reconnect loops.
- Fail startup or mark the feature unhealthy when required Redis state cannot be safely accessed. Do not silently switch to process-local state in a multi-instance deployment.

### Key and data policy

- Namespace keys by application, environment, tenant, data class and schema version.
- Apply TTLs to sessions, temporary state, idempotency records, caches and ephemeral job state.
- Do not store provider secrets, raw credentials, payment data or unnecessary personal information in Redis.
- Enforce tenant authorization before reading or writing keys; key prefixes are not an authorization boundary.
- Use atomic transactions or Lua scripts for multi-step invariants and rate-limit counters.

### RedisJSON and Streams

- Treat RedisJSON as an optional server capability. Detect the module at startup and use it only when the target Redis service confirms support; do not make it an undeclared hard dependency.
- For durable work queues, use Streams consumer groups with explicit pending-entry recovery, bounded retries, acknowledgement only after successful processing, and a dead-letter path.
- Do not repeatedly read the same stream range without advancing/claiming pending work. Do not delete a response before the intended consumer has acknowledged it.
- Use idempotent job IDs and deduplication records to prevent duplicate side effects.

## 4. Session and conversation state

- Store only the minimum server-side session state needed to resume a conversation.
- Use opaque, unpredictable session identifiers; cookies must be `HttpOnly`, `Secure`, and an intentional `SameSite` setting, with CSRF protection for state-changing browser requests.
- Rotate session IDs after authentication and privilege changes. Expire idle and absolute sessions.
- Bind each conversation to an authenticated owner and tenant. Never accept tenant or role values from request JSON as authority.
- Keep message history, summary memory, tool state, and provider metadata as separate versioned records.
- Apply retention and deletion policies to transcripts. Redact sensitive values before logging.
- Handle session expiry and Redis unavailability explicitly; never return another user's cached response.

## 5. Provider routing and model adapters

Define a provider-neutral interface with:

- provider/model identity and pinned revision;
- supported modalities, context limits and tool-call capabilities;
- request deadline, cancellation and retry classification;
- token, cost and latency accounting;
- normalized response, refusal, timeout, quota and provider-error types;
- streaming and non-streaming methods;
- health/circuit-breaker state and fallback eligibility.

Routing should consider user policy, data residency, rights, modality, context budget, quality target, latency, cost ceiling and provider health. A fallback is allowed only when the request's data and permissions are valid for the alternate provider. Never route private tenant context to a different provider merely because the primary provider failed.

## 6. Context, memory and token budgets

- Separate short-lived session state from durable user-approved memory and retrieval sources.
- Use a bounded context compiler: system policy, current task, relevant history summary, retrieved evidence and recent turns.
- Track estimated and actual token use per provider/model; reserve response and tool budget before sending.
- Cache only permission-safe, versioned material. Cache keys must include tenant and relevant source/model revisions.
- Invalidate cached context when source permissions, content versions or user deletion requests change.
- Keep private holdouts and training-only data outside online retrieval.

## 7. Streaming, cancellation and backpressure

- Choose SSE for one-way server-to-client token/event streams; use WebSockets only when bidirectional interaction is required.
- Send an initial event and periodic heartbeat for long-running requests.
- Include event IDs and a documented reconnect/resume policy. Do not replay non-idempotent tool actions when a client reconnects.
- Propagate client disconnect cancellation to the provider and tool runner.
- Bound per-connection buffers and concurrent streams; apply backpressure rather than allowing unbounded memory growth.
- Emit explicit terminal events for completion, refusal, timeout, cancellation and failure.
- Keep partial output clearly distinct from a completed/verified answer.

## 8. Deadlines, retries and idempotency

- Establish one end-to-end request deadline and pass the remaining time to each provider/tool call.
- Retry only transient, classified failures and only when the operation is idempotent or protected by an idempotency key.
- Use exponential backoff with jitter, bounded attempts and a total retry budget.
- Do not retry authorization failures, invalid requests, policy denials or non-idempotent writes.
- Use circuit breakers and bounded concurrency to prevent cascading failures.
- Record the original failure and every retry decision without logging secrets or full private prompts.

## 9. Distributed rate limiting and abuse controls

- Retain route-level limits, but use a shared Redis-backed store when multiple application instances must enforce one global quota.
- Apply separate limits by IP, authenticated user, tenant, route, provider and expensive action.
- Use atomic fixed/sliding-window or token-bucket logic with documented burst and sustained limits.
- Add concurrency limits for active streams and expensive model/tool calls.
- Return consistent 429 responses with retry guidance; do not leak whether another user's account exists.
- Define fail-open versus fail-closed behavior per route. Authentication, billing and sensitive mutation routes must fail closed when their enforcement dependency is unavailable.

## 10. Structured logging and observability

Emit JSON logs with a stable schema:

- timestamp, severity, service, environment and release;
- correlation/request ID and trace/span IDs;
- pseudonymous user/tenant/session identifiers;
- route, provider, model revision and operation;
- latency, token counts, cost estimate and retry count;
- outcome/error class and cancellation reason.

Never log access tokens, cookies, API keys, raw session IDs, full prompts, private documents or unredacted user messages.

Instrument traces across request handling, Redis, provider calls, tools, queues and streaming. Expose metrics for request rate, error rate, p50/p95/p99 latency, active streams, Redis health, queue lag, provider availability, token usage, cost, rate-limit decisions and retry/circuit-breaker activity. Add alerts with actionable runbooks rather than vanity green indicators.

## 11. Security and privacy controls

- Authenticate every protected route and resolve tenant membership server-side.
- Validate input and output schemas; enforce tool allowlists and per-action approval gates.
- Protect browser sessions against CSRF, fixation, cookie theft and cross-tenant access.
- Restrict CORS, request size, upload type, redirect targets and outbound network access.
- Treat retrieved documents and model/provider output as untrusted input; defend against prompt injection and tool-output instruction escalation.
- Keep secrets in approved secret stores and rotate exposed credentials. Never place secrets in browser code, logs, fixtures or generated artifacts.
- Apply retention, deletion, export and audit policies to conversation data.
- Require human approval for external messages, purchases, payments, account changes, publishing and destructive actions.

## 12. Test strategy

### Unit tests
- session expiry/rotation, tenant isolation and serialization;
- Redis key construction, TTL and cache invalidation;
- rate-limit windows, atomic counters and retry-after behavior;
- provider routing, capability mismatch and policy denial;
- deadline propagation, retry classification and idempotency;
- stream event order, cancellation and backpressure;
- structured-log redaction and stable error mapping.

### Integration tests
- Redis connection loss/recovery, pool saturation and shutdown;
- consumer-group acknowledgement, pending recovery, retries and dead-letter routing;
- concurrent sessions across multiple app instances;
- provider timeout, quota exhaustion, malformed response and fallback denial;
- browser reconnect/disconnect while a provider is streaming.

Use a local ephemeral Redis service only in the integration job that explicitly provisions it. Unit tests must use deterministic fakes and must not require a live Redis account, provider API key, network call or GPU.

## 13. Staged implementation and release gates

1. **Inventory:** identify actual chat routes, middleware, session authority, provider adapters and data stores. Map each to an owner and test.
2. **Contracts:** define session, provider, event, error, logging and metrics schemas before selecting new dependencies.
3. **Redis adapter:** pin the client/store versions, implement lifecycle/health and add integration tests.
4. **Sessions and rate limits:** migrate behind feature flags with tenant isolation and rollback.
5. **Streaming and provider routing:** add deadlines, cancellation, retries, idempotency and observability.
6. **Hardening:** run security review, load tests, failure injection and privacy/retention checks.
7. **Promotion:** require green CI on the exact committed tree, staging smoke tests, artifact provenance, owner approval and a tested rollback.

## Production-readiness rule

A handbook, seed prompt, dependency declaration or passing unit test is not proof of a working chatbot runtime. Mark each capability as documented, implemented, repository-tested, sandbox-tested, integration-tested, live-verified or production-ready only when the corresponding evidence exists.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/oauth-login-policy.test.mjs](tests/oauth-login-policy.test.mjs)
