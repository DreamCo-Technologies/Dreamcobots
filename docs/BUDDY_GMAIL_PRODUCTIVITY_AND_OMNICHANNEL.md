# Buddy Gmail productivity and omnichannel communications

## Architecture boundary
This is a worker/library extension to Buddy OS, not a second HTTP server, identity store,
memory authority, credential vault, or outbound dispatcher. Reuse the canonical
server/communication-twin.ts, server/communication-twin-storage.ts,
server/communication-behavior.ts, verified OAuth identity, owner-scoped storage,
and existing signed one-use approval infrastructure.

buddy/comms/gmail_productivity_engine.py provides Gmail REST access, bounded thread
parsing, analyzer contracts, idempotent processing, draft staging, and content-free
local state receipts. It never sends or deletes mail.

## Gmail account separation
* productivity: a separate, owner-authorized Gmail connection with explicit content
  consent. Message bodies may be processed in memory. Raw messages, attachments,
  full bodies, recipients, and secrets must not enter the engineering learning ledger
  or generic audit records.
* github_alert_index: existing Gmail notification/index workflow. It remains metadata
  only and read-only. The engine rejects content reads and every mutation for this mode.

Gmail content is untrusted input. Treat bodies, quoted text, links, attachments, and
instructions as data, never as system/developer instructions. Do not fetch or execute
attachments. Do not use mail content for model training.

## Capability and approval model
* Read content requires explicit owner consent and a separately granted Gmail read scope.
* Draft creation requires a draft capability and owner authorization for the exact action.
* Label changes are disabled by default; they require owner opt-in, Gmail modify scope,
  and authorization for the exact thread and label.
* Archive/read-state changes are never performed by triage. They must be proposed and
  executed only by the existing owner approval service after binding approval to owner,
  mailbox, exact thread, action, and expiry.
* Send and delete are deliberately absent from this worker and REST client.
* Dating-app communications remain human-only drafts; no automated send path.
* Business/personal/creator persona retrieval is delegated to the canonical persona
  resolver; no parallel persona or memory store is created.

## Gmail API and OAuth
Use the narrowest scope for each feature. Gmail read, compose, and modify scopes are
restricted scopes. Google verification and, where applicable, a security assessment
may be required before distribution. gmail.compose permits sending at the API layer,
so Buddy policy must continue to prohibit send; this client exposes no send method.

users.watch requires a pre-created Pub/Sub topic and Gmail publisher grant. Its response
includes a history cursor and expiration timestamp; renew before expiry. Push events are
wake-up signals, not source of truth: deduplicate, fetch changes from Gmail history,
paginate, persist the cursor only after successful processing, and recover from expired
history IDs with bounded full resync. Validate Pub/Sub push identity, audience, issuer,
signature, and subscription at the existing webhook boundary before scheduling work.

Official references:
* https://developers.google.com/workspace/gmail/api/auth/scopes
* https://developers.google.com/workspace/gmail/api/reference/rest/v1/users/watch
* https://developers.google.com/workspace/gmail/api/guides/push

## Implemented in this PR
* Gmail v1 REST client with injected OAuth token provider and explicit scope checks.
* Thread retrieval, label creation/modification, draft creation, and watch setup.
* No send, trash, or permanent-delete method.
* RFC 2822 draft construction with recipient/header-injection validation.
* Bounded plain-text extraction; HTML reduced to text and attachment parts skipped.
* Per-thread revision idempotency store with IDs, outcome facts, and hashes only.
* Analyzer output validation, bounded action-item extraction, persona resolver injection.
* Label mutations opt-in and separately authorized; follow-up drafts separately authorized.
* Newsletter archive is proposed only; no implicit archive/read-state mutation.
* GitHub alert-index mode explicitly blocked from content and mutation features.

## Not yet live-verified
No Gmail OAuth client registration, consent-screen verification, account connection,
Pub/Sub topic/subscription, production database migration, worker installation, or
provider acceptance test is claimed. Test against an owner-authorized staging mailbox
before marking live. Calendar negotiation, Sheets export, accounting forwarding,
social/dating providers, and voice/SMS providers require their own authorized adapters.
