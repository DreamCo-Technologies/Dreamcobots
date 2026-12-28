# Buddy conversation runtime: verified security and reliability findings

**Audit target:** `DreamCo-Technologies/Dreamcobots` `main` at the repository revision inspected on 2026-12-03.  
**Status:** Static source audit; no runtime, database, browser, or deployment test was executed. This is a blocker register, not a production certification.

## Executive result

Retain and harden the existing Express/TypeScript conversation implementation. Do not deploy a second FastAPI/Redis chatbot alongside it. The findings below block private or multi-user production use until closed.

## Verified findings

### P0 — Conversation records have no owner boundary

Evidence:
- `shared/schema.ts`: `conversations` has only `id`, `title`, and `createdAt`; it has no owner or tenant column.
- `messages` reference a conversation ID but carry no independent owner boundary.
- `server/storage.ts`: conversation list/get/create/delete and message lookup methods are global ID-based operations.

Impact: the data model cannot enforce per-user conversation ownership. A public integer conversation ID is not an authorization credential.

Required closure:
1. Add owner identity using the verified OAuth resolver; never accept owner identity from request JSON.
2. Backfill or explicitly quarantine legacy ownerless conversations; never assign them to an arbitrary account.
3. Add owner-scoped storage methods, database constraints and indexes.
4. Add PostgreSQL row-level security only with verified transaction-local owner context and a non-bypass application role, or prove an equivalent isolation design.
5. Test cross-owner list/get/message/stream/delete denial, guessed IDs, and legacy records.

### P0 — Conversation HTTP routes do not authenticate or authorize

Evidence:
- `server/routes.ts` conversation list, get, create, delete, create-message and stream handlers call global storage methods directly.
- These handlers do not call `getAuthenticatedOAuthIdentity(req)` or another route guard.
- `server/oauth-login.ts` exports `getAuthenticatedOAuthIdentity(request)`, which verifies the signed OAuth session cookie and derives the owner ID server-side.

Impact: conversation operations lack a route-level authenticated owner check. Combined with the ownerless schema, private transcript isolation is not established.

Required closure:
1. Require verified OAuth identity on every private conversation route.
2. Return consistent 401 responses for absent/expired identity.
3. Scope every operation to the resolved owner ID.
4. Add same-origin/CSRF protection for browser mutations as appropriate to the cookie-auth model.
5. Keep public health/provider-discovery endpoints separate from private conversation data.
6. Add route-level integration tests for unauthenticated and cross-owner access.

### P0 — Registered voice route and alternate chat adapter also bypass ownership

Evidence:
- `server/routes.ts` registers `registerAudioRoutes(app)`.
- `server/provider_integrations/audio/routes.ts` originally accepted voice requests without resolving a signed OAuth identity and used a separate `chatStorage` adapter.
- `server/provider_integrations/chat/storage.ts` originally exposed global ID-based conversation/message operations.
- `server/provider_integrations/chat/routes.ts` contains a second global text-chat router. Repository registration search indicates it is currently not registered, but it remains unsafe to register as written.

Impact: securing only the primary `server/routes.ts` handlers would leave the registered voice route able to read/write transcripts by guessed conversation ID. A future registration of the dormant router could restore the same exposure.

Required closure:
1. Apply verified OAuth owner middleware before the 50 MB audio body parser.
2. Scope voice conversation lookup, transcript reads and message writes by the derived owner.
3. Scope the alternate chat storage adapter's entire interface and implementation by owner.
4. Require verified OAuth identity on every handler in the dormant router; keep it unregistered until route ownership and route-collision behavior are separately reviewed.
5. Add source-contract and runtime tests for unauthenticated voice access, cross-owner transcript access, and all alternate adapter operations.

### P1 — SSE has incomplete cancellation and reconnect semantics

Evidence:
- `server/routes.ts` sets SSE headers and iterates the provider stream.
- The handler does not register a response-close cancellation path or propagate an abort signal to the provider.
- Events are emitted as raw `data:` records without stable SSE event IDs or a replay/resume cursor.
- Provider stream creation occurs before the local streaming try/catch.

Impact: disconnected clients can leave provider work running; reconnect behavior is undefined; provider-open failures can bypass the intended terminal error event.

Required closure:
1. Create an AbortController per request and abort provider work when the response closes before completion.
2. Pass the signal and a bounded deadline to the provider adapter.
3. Emit explicit, schema-validated terminal events and stable event IDs.
4. Define replay semantics; never replay tool side effects.
5. Handle provider-open and iteration errors uniformly, without writing after the response closes.
6. Test disconnect, provider-open failure, mid-stream failure, timeout and reconnect behavior.

### P1 — Persisted user messages lack an explicit turn lifecycle

Evidence:
- `server/routes.ts` persists the user message before requesting the model response.
- Provider failure can leave a committed user message without a corresponding assistant response or durable terminal status.

Impact: partial turns can be mistaken for completed exchanges unless pending/failed/cancelled state is represented explicitly.

Required closure:
1. Add durable turn/run state: pending, streaming, completed, failed, cancelled and timed_out.
2. Persist terminal status and safe error class after provider failure.
3. Make retries idempotent with a client request key and database uniqueness constraint.
4. Prevent duplicate user/assistant messages on retry.
5. Recover abandoned pending turns.

### P1 — Voice integration test is not a hermetic default CI test

Evidence:
- `tests/voice-chat.test.ts` requires `DATABASE_URL` and `AI_INTEGRATIONS_OPENAI_API_KEY`, and skips when either is absent.
- When configured, it starts a server and sends a real provider request.

Impact: this is an opt-in live integration test, not deterministic offline proof of the voice pipeline.

Required closure:
1. Add a deterministic fake-provider integration test to the default suite.
2. Keep the live-provider test opt-in and label its mode.
3. Ensure test conversations are owner-scoped and cleaned up.
4. Record test mode and provider/model revision in evidence.

## Implementation sequence

1. **Conversation ownership and auth (P0):** schema migration, verified identity, owner-scoped storage, route guards, RLS/transaction policy, cross-owner tests.
2. **Turn lifecycle and idempotency (P1):** durable turn state, request keys, failure/cancellation state, retry and recovery tests.
3. **Streaming reliability (P1):** abort propagation, deadlines, event IDs, terminal events, backpressure, reconnect contract and tests.
4. **Provider adapter consolidation:** move direct model calls behind the existing provider-neutral boundary; preserve data-permission and cost policy.
5. **Redis only where justified:** optional distributed rate-limit/cache/queue adapter after durable PostgreSQL contracts are sound. Redis must not become transcript authority.
6. **Operational verification:** migrations on disposable PostgreSQL, offline integration suite, security tests, load/soak tests, deployment health checks, rollback rehearsal and exact deployed-commit evidence.

## Release gate

Do not mark Buddy conversation runtime production-ready until every P0/P1 item has implementation references and migration IDs, passing positive/negative/isolation/recovery tests, CI evidence on the exact proposed commit, deployment evidence on the exact deployed commit, and an operator runbook with rollback path.

A catalog entry, documentation check, mock, skipped test, or successful TypeScript compile is not sufficient evidence.
