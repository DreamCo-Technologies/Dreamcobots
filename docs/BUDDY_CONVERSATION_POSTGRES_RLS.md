# Buddy Conversation PostgreSQL Row-Level Security

## Why this hardening exists

Buddy already derives an opaque owner key from the verified, unexpired Google or Apple OAuth session and scopes its conversation APIs and storage queries by that owner. This change adds a database-enforced tenant boundary so an omitted or accidentally weakened application filter cannot expose another user's transcripts.

## Enforcement

- `migrations/0004_buddy_conversation_owner.sql` adds nullable `conversations.owner_id`. Existing rows with NULL ownership are intentionally retained and remain unavailable through owner-scoped APIs.
- `migrations/0005_buddy_conversation_rls.sql` enables and forces PostgreSQL row-level security on both `conversations` and `messages`.
- The conversation policy permits rows only when `owner_id` matches the transaction-local `app.owner_id` value.
- The message policy authorizes access through the parent conversation. A user cannot read, insert, or delete a message belonging to another user's conversation.
- Every main conversation storage method opens a transaction, rejects malformed owner keys, verifies the effective database role is neither superuser nor `BYPASSRLS`, and sets `app.owner_id` with transaction-local `set_config(..., true)`.
- The optional chat adapter delegates to the same storage implementation so text, streaming, and voice paths share the same RLS context.
- The main chat APIs are rate limited and private conversation responses are marked `no-store`.

## Legacy transcript handling

Rows with `owner_id IS NULL` are not assigned to the first account that signs in, and the migration does not delete them. They remain inaccessible to normal authenticated owners. Any future recovery must use a separate, audited ownership-verification process.

## CI verification

The Repository Test Matrix starts a disposable PostgreSQL 16 service and runs `tests/conversation-owner-rls.integration.test.mjs`. The test creates:
- A non-superuser, non-`BYPASSRLS` application role
- A separate `BYPASSRLS` role to verify the runtime fail-closed guard
- Two independent OAuth-style owner IDs
- A legacy NULL-owner conversation

It verifies that the owners cannot see, append to, or delete one another's conversations, that message reads and writes inherit parent ownership, that a bypass role is rejected by the guard, and that legacy data remains present but hidden.

## Production release gates

CI integration evidence is necessary but not a production certification. Before deployment, verify the real application connection role has no superuser or `BYPASSRLS` privilege, apply migrations through the existing migration runner, verify OAuth and cookie configuration, and run a two-account smoke test against the deployed database. Do not mark Buddy production-ready until those checks are recorded against the deployed commit.
