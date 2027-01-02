# Buddy Durable Conversation Turns and Idempotency

## Goal

Make each user submission a durable, owner-scoped logical turn so a retry cannot append a duplicate user message or generate a second assistant response for the same request key. Expose a durable status endpoint so clients can recover after a lost response.

## Scope

- Add a PostgreSQL `conversation_turns` record for each logical send.
- Require an `Idempotency-Key` UUID for both non-streaming and streaming send endpoints.
- Hash the normalized request (content, bot slug, and mode) and reject reuse of a key with different content.
- Atomically claim a turn and create its user message in one transaction.
- Atomically create the assistant message and mark the turn completed.
- Persist failed and cancelled states and a bounded processing lease.
- Return the prior result for a completed duplicate; return a processing response for an active duplicate; safely reclaim failed/cancelled/expired turns without creating another user message.
- Add an owner-scoped turn status endpoint.
- Update the first-party chat client to keep the same key while retrying the same unsent message and poll an existing turn after a 202 response.
- Add PostgreSQL integration tests for duplicate submissions, request-hash conflicts, completion replay, lease expiry, and cross-owner denial.

## State model

```text
new request
   |
   v
processing --provider success--> completed
   |                                  |
   +--provider failure--> failed      +--same key retry--> replay saved result
   |
   +--client disconnect--> cancelled
   |
   +--lease expires--> processing (new attempt, same user message)
```

A key is unique within an owner and conversation. A matching key with a different request hash is a conflict, never a new turn. Only one text-chat turn managed by this lifecycle may be in `processing` for a conversation; a second distinct submission waits for the active turn rather than racing conversation history. Reclaims increment an attempt counter and reuse the original user message. The attempt counter is a fencing token: a stale provider attempt cannot complete, fail, or cancel a newer attempt.

## Transaction boundaries

1. Lock and verify the owner-scoped conversation.
2. Lock or create the idempotency record.
3. On first use, insert the user message and processing turn in the same transaction.
4. On completion, insert the assistant message and transition the turn to completed in the same transaction.
5. On failure or cancellation, transition only a currently processing turn and clear its lease.

The database enforces uniqueness and the composite conversation-owner foreign key. Application storage methods still apply explicit owner filters, and row-level security hides turns without a matching owner context.

## Operational behavior

- Provider requests remain bounded by the existing 90-second timeout.
- Processing leases last 120 seconds, allowing recovery after a crashed request without treating a live provider call as abandoned.
- A 202 response includes the turn ID and status URL; the first-party client polls until a terminal state or its own abort signal.
- A completed duplicate returns the stored result without invoking the provider again.
- Crash recovery is at-least-once at the external provider boundary: an expired turn may invoke the provider again if the process died before persisting the first result. Attempt fencing prevents stale attempts from writing duplicate assistant messages, but does not guarantee exactly-once provider billing.
- No Redis dependency is introduced. PostgreSQL remains the durable source of truth.
- This work does not yet persist individual SSE delta events or provide cross-process live event fan-out. That is a separate replay/worker workstream.

## Acceptance gates

Checked items ran against PostgreSQL 16 on 2026-12-31 with the least-privilege `buddy_app` role, or are covered by the static contract tests.

- [x] Schema and numbered migration apply on a clean PostgreSQL database.
- [x] Duplicate same-key/same-payload submissions create one turn and one user message.
- [x] Same key with a different payload returns 409.
- [x] Completed retries replay the original assistant result without a provider call.
- [x] Active retries return 202 and expose the same turn ID.
- [x] A different text-chat key cannot start a second processing turn in the same conversation.
- [x] Failed, cancelled, and expired turns can be reclaimed without duplicating the user message.
- [x] Owner B cannot read, claim, complete, or mutate Owner A's turn.
- [x] Client reuses a key for the same pending message and rotates it when content changes.
- [ ] Static contracts, PostgreSQL integration, typecheck, build, Code Trust, dependency review, and security workflows pass on the exact PR head.

## Explicit non-goals

- Persisted per-token SSE replay.
- Applying this text-turn idempotency contract to the separate voice transcription endpoint; voice request idempotency remains a follow-on.
- Redis workers or distributed provider execution.
- Exactly-once external provider execution/billing across process crashes; provider-level idempotency support must be evaluated separately.
- Automatic provider failover.
- Claiming production readiness before CI and deployment verification.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_conversation_learning_policy.py](tools/buddy_conversation_learning_policy.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_conversation_learning_policy.py](tests/test_buddy_conversation_learning_policy.py)
