# Buddy durable conversation turns

**Scope:** primary text-chat request and SSE endpoints in the existing Express/TypeScript runtime.  
**Status:** implementation proposal in this branch; must pass CI and PostgreSQL integration before merge. This is not a production certification.

## Why this exists

Conversation ownership and request cancellation are already implemented on the current `main` branch. However, message rows alone do not distinguish an in-flight turn from a completed turn. A provider failure or browser disconnect can leave a user message without an explicit terminal outcome, and a repeated send can create another provider request.

This change introduces a durable turn ledger without adding another chat server, queue, memory authority, or Redis dependency.

## Data contract

The `conversation_turns` table records:
- verified `owner_id` and `conversation_id`;
- client request UUID and SHA-256 hash of normalized content and routing options;
- status: `pending`, `streaming`, `completed`, `failed`, or `cancelled`;
- user and assistant message IDs;
- bounded error class, timestamps and completion time.

The existing global `bot_memory` table has no owner/tenant column, so this implementation deliberately stops injecting those records into private text-chat prompts. It uses the owner-scoped persona context instead. Dream Brain retrieval must not be re-enabled on this path until its source records, consent, tenant scope, deletion, and retrieval authorization are enforced.

The composite foreign key binds `(conversation_id, owner_id)` to the same owner on the parent conversation. A unique constraint on `(owner_id, conversation_id, request_id)` is the database idempotency boundary. Legacy ownerless conversations remain inaccessible and are not backfilled. The turn table also has forced PostgreSQL row-level security; its policy matches `owner_id` to the transaction-local `app.owner_id` set by the existing non-bypass owner-scoped storage helper. The application refuses transcript access from roles that can bypass RLS.

## Request behavior

1. The browser creates one UUID for each send and keeps it with that request attempt.
2. The server derives owner identity from the verified OAuth cookie; it never trusts an owner ID in the request body.
3. The server hashes normalized content, bot selection and mode. Reusing a request UUID with different input returns HTTP 409.
4. The storage transaction checks conversation ownership, creates the unique turn, and persists the user message atomically.
5. A repeated completed request replays the stored assistant result without another provider call.
6. A repeated pending/streaming/failed/cancelled request does not start another provider call; the API returns HTTP 409 with the current state.
7. Successful provider output and the completed turn state are committed in one database transaction.
8. Provider setup/stream failures transition the turn to failed. Client disconnect transitions it to cancelled and aborts provider work where supported.
9. The client must use a new request UUID for a deliberate retry after failed/cancelled outcomes. The server does not silently regenerate a potentially billable response.

## State transitions

```text
pending -> streaming -> completed
                    -> failed
                    -> cancelled
```

The implementation creates the turn and moves it to streaming in the same transaction as the user message. Terminal updates are conditional, and assistant completion takes a row lock to prevent duplicate assistant-message creation.

## Files changed

- `shared/schema.ts`: typed turn model, statuses, indexes and composite owner foreign key.
- `migrations/0006_buddy_conversation_turns.sql`: additive migration and database constraints.
- `server/storage.ts`: transactional start, idempotent lookup, completion and terminal failure/cancellation operations.
- `shared/routes.ts`: optional UUID request key on text send contracts.
- `server/routes.ts`: apply lifecycle to streaming and non-streaming text endpoints; replay completed responses.
- `client/src/pages/ConversationPage.tsx` and `client/src/hooks/use-conversations.ts`: generate and pass request keys.
- `tests/conversation-owner-isolation.test.mjs`: static contract assertions.
- `tests/conversation-owner-isolation.integration.test.ts`: PostgreSQL checks for duplicate requests, request-hash mismatch, exactly-once assistant persistence, and terminal states.
- `server/seed-buddy-bot.ts`: teach Buddy the lifecycle and idempotency contract.

## Verification required before merge

- `npm run check`
- `npm run test:conversation-owner`
- `npm run test:conversation-owner-integration` against PostgreSQL after migrations
- `npm run build`
- inspect CI logs and migration application evidence on the exact PR head
- test two concurrent identical requests, two different owners, provider setup failure, mid-stream failure, client disconnect and retry after completion

## Explicit remaining work

This change does **not** yet provide durable token-by-token SSE event replay. It replays the completed assistant message when the same completed request is repeated. The voice endpoint and alternate dormant chat router do not yet use the durable turn ledger. Tool side effects and long-running worker jobs need their own idempotency/outbox contract before being attached to chat. Redis, WebSockets, separate workers and FastAPI are intentionally not added until their operational need and failure semantics are verified.

Do not mark the complete Buddy media/voice/agent runtime production-ready based only on this text-chat lifecycle change.
