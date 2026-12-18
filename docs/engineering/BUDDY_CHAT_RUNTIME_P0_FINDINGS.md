# Buddy conversation runtime: current-state audit and remaining release gates

**Audit target:** `DreamCo-Technologies/Dreamcobots` `main`, inspected 2026-12-03 after merge of PR #19078.  
**Method:** Static source inspection and GitHub check metadata. No local build, database migration, end-to-end runtime, load test, or deployment verification was executed in this audit.

## Corrected status

The earlier revision of this document described ownership and disconnect-cancellation gaps that were subsequently closed by PR #19078. Those findings are historical, not current blockers. This revision supersedes the earlier status.

### Implemented in merged PR #19078

- `conversations.owner_id` and owner/created-at index, with migration `0004_buddy_conversation_owner.sql`.
- Legacy ownerless conversations remain NULL and inaccessible through owner-scoped APIs; they are not assigned to arbitrary accounts.
- Primary conversation list/get/create/delete/message/stream operations derive owner identity from the verified signed OAuth session and scope storage calls to that owner.
- State-changing chat operations require same-origin validation.
- Public conversation responses omit internal owner IDs.
- Registered voice APIs and the separate chat storage adapter are owner-scoped; OAuth is checked before parsing the large voice body.
- The dormant alternate text-chat router is owner-hardened and remains unregistered.
- Disconnect cancellation and bounded provider execution were added for primary chat, voice transcription/conversion/generation, and alternate chat.
- Source-contract tests and a PostgreSQL ownership integration test were added; the integration job was added to the Repository Test Matrix.

**Verification caveat:** PR #19078's merge metadata is confirmed. The inspected check-run metadata for its merge commit showed checks cancelled, not passed. The PR description also stated that CI was queued at merge. Therefore these changes are merged, but this audit does not certify their complete CI or deployed behavior.

## Remaining P1/P2 work

### P1 — Durable turn lifecycle and idempotent retries

Current behavior in `server/routes.ts` persists the user message before provider execution. Provider failure can leave a user message without an assistant response or durable terminal turn status. The current message model does not expose a durable request/turn state or an idempotency key.

Implement:
1. A durable turn record or equivalent schema with states `pending`, `streaming`, `completed`, `failed`, `cancelled`, and `timed_out`.
2. A client-generated idempotency key, scoped to verified owner and conversation, with a database uniqueness constraint.
3. Atomic turn creation so concurrent duplicate requests cannot start duplicate provider work.
4. Safe retrieval of an existing completed result; explicit in-progress response for a duplicate pending request.
5. Persist terminal state and sanitized error class on every provider failure, cancellation, and timeout.
6. Recovery policy for stale pending/streaming turns. Recovery must not silently replay non-idempotent tool actions.

Acceptance tests:
- Same key/same owner/same conversation creates one turn under concurrent requests.
- Reusing a key in another owner's conversation does not disclose the first owner's content.
- Completed retry returns the existing result without a second provider call.
- Provider failure, disconnect, timeout, and process restart leave a queryable terminal or recoverable state.
- Different keys create independent turns.

### P1 — SSE event identity and reconnect contract

The primary stream currently emits `data:` delta/done/error payloads but does not provide stable SSE `id:` fields or a documented replay cursor. Disconnect cancellation is implemented; resumable replay is not.

Implement:
1. Versioned event envelopes and stable monotonically ordered event IDs scoped to a turn.
2. A bounded replay store backed by durable turn events or a justified event table; PostgreSQL remains authoritative.
3. A `Last-Event-ID` resume contract with owner and conversation authorization on every replay request.
4. Explicit behavior for expired cursors, terminal events, and gaps.
5. No replay of tool side effects; only persisted output events may be replayed.
6. Backpressure and bounded event retention.

Acceptance tests cover reconnect during generation, reconnect after completion, invalid/expired cursor, cross-owner replay denial, duplicate event suppression, and bounded storage.

### P1 — Deterministic chat/voice integration coverage

The voice end-to-end test in `tests/voice-chat.test.ts` is a live-provider test requiring `DATABASE_URL` and `AI_INTEGRATIONS_OPENAI_API_KEY`. It is not deterministic offline proof. The newer source-contract and PostgreSQL isolation tests improve coverage but do not replace a hermetic fake-provider end-to-end suite.

Implement:
1. A fake provider injected through the same adapter contract used in production.
2. Default CI tests for create/list/get/delete, non-streaming turn lifecycle, stream deltas, provider-open failure, mid-stream failure, timeout and disconnect.
3. Separate opt-in live-provider tests with explicit labels and cost/credential controls.
4. Test cleanup and exact migration application against disposable PostgreSQL.
5. Ensure all tests run in the repository's canonical test matrix rather than only as manual commands.

### P2 — Provider policy, observability and deployment evidence

- Consolidate model selection, provider timeouts, fallback policy, token/cost budgets, and request correlation behind a single provider-neutral boundary.
- Add structured trace IDs across HTTP request, turn, provider call and persisted events. Do not log raw transcript contents or secrets.
- Define per-owner limits, global provider concurrency limits, rate-limit behavior and safe overload responses.
- Add retention/deletion behavior for transcripts, turn records, replay events and related observability data.
- Add operator dashboards/runbooks for provider outage, stale turns, stream backlog, cost anomalies, and rollback.
- Validate deployment health on the exact deployed commit and rehearse rollback.

## Architecture decisions

- Keep the existing Express/TypeScript + PostgreSQL/Dream Brain path as the canonical application runtime.
- Do not add a second FastAPI chatbot or Redis transcript authority.
- Redis may be introduced only for a measured ephemeral coordination/rate-limit/cache need, with PostgreSQL remaining the durable source of truth.
- Never infer production readiness from a catalog, prompt, documentation page, mock, skipped test, merged PR, or TypeScript compile alone.

## Release gate

Buddy chat runtime may be called production-ready only after:
1. All P1 items above are implemented.
2. Unit, source-contract, PostgreSQL integration, deterministic end-to-end, security, concurrency, and recovery tests pass on the exact candidate commit.
3. Full required GitHub Actions checks complete successfully (not cancelled or skipped).
4. Migration apply and rollback are rehearsed against disposable and staging databases.
5. Deployment health, authentication/isolation smoke tests, provider health, observability, retention, and rollback are verified on the exact deployed commit.
6. An operator runbook and accountable service owner are recorded.

Until then, the status is **security foundation merged; runtime production verification and durable turn/reconnect features remain incomplete**.
