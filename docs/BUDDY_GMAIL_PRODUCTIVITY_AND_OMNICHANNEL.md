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
Use the narrowest scope for each feature. The live OAuth flow requests only gmail.readonly. The backend rejects draft and label write-consent flags until a separate owner-approval workflow is implemented and verified. Google classifies gmail.compose and gmail.modify as restricted scopes; both can authorize sending through Gmail API methods. Those scopes are not requested by the live integration. A public release also requires Google verification and, where applicable, a security assessment.

users.watch requires a pre-created Pub/Sub topic and Gmail publisher grant. Its response
includes a history cursor and expiration timestamp; renew before expiry. Push events are
wake-up signals, not source of truth: deduplicate, fetch changes from Gmail history,
paginate, and persist the cursor only after successful processing. Expired history cursors fail closed;
a bounded full-resynchronization workflow is not yet implemented. Validate Pub/Sub push identity, audience, issuer,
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

## OAuth, consent, and push foundation added in the follow-up implementation
- OAuth start is authenticated and same-origin; state is random, stored as a hash, expires after ten minutes, and is consumed once.
- The owner must explicitly consent to content processing. Draft and label write grants are rejected by the live API until the owner-approval workflow exists.
- The live token requests only gmail.readonly; the API rejects requests for gmail.compose and gmail.modify.
- Refresh tokens are encrypted with AES-256-GCM and owner-bound authenticated data; browser APIs never return credentials.
- Pub/Sub push JWTs are checked against Google's rotating JWKS, expected audience, service-account email, verified-email claim, issuer, subject, and time bounds.
- Push messages are deduplicated into a durable owner-scoped queue. Bounded leases, retries, watch renewal, and history pagination/cursor primitives are present.
- A separately supervised Python worker now consumes the queue, invokes the read-only analyzer/triage engine, and writes durable user-visible triage results. It is implemented but has not yet been deployed against a live mailbox; a worker file or queued event is not evidence that messages have been synchronized.

## Persistent Gmail worker deployment

The API and worker are separate processes. The API owns OAuth, encrypted refresh credentials, RLS, and approval authority. The Python worker owns polling, history reconciliation, read-only analysis, and minimized result submission.

### Runtime configuration (never commit secret values)
API process:
- `BUDDY_GMAIL_CLIENT_ID`
- `BUDDY_GMAIL_CLIENT_SECRET`
- `BUDDY_GMAIL_REDIRECT_URI` — exact registered URL ending in `/api/integrations/gmail/oauth/callback`
- `BUDDY_GMAIL_TOKEN_ENCRYPTION_KEY` — 32 random bytes encoded as unpadded base64url
- `BUDDY_GMAIL_PUBSUB_TOPIC` — fully-qualified `projects/<project>/topics/<topic>`
- `BUDDY_GMAIL_PUBSUB_SUBSCRIPTION` — exact fully-qualified subscription resource name
- `BUDDY_GMAIL_PUBSUB_AUDIENCE` — exact HTTPS push endpoint audience configured in Pub/Sub
- `BUDDY_GMAIL_PUBSUB_SERVICE_ACCOUNT_EMAIL` — the Pub/Sub push-auth service account email
- `BUDDY_GMAIL_WORKER_SHARED_SECRET` — 32+ random bytes encoded as base64url

Worker process:
- `BUDDY_GMAIL_WORKER_API_URL` — HTTPS API origin, or loopback HTTP when co-located
- `BUDDY_GMAIL_WORKER_SHARED_SECRET` — same secret as API process
- `BUDDY_GMAIL_ANALYZER_URL` — OpenAI-compatible chat-completions endpoint; defaults to local Ollama at `http://127.0.0.1:11434/v1/chat/completions`
- `BUDDY_GMAIL_ANALYZER_MODEL` — defaults to `qwen2.5-coder:7b`
- `BUDDY_GMAIL_ANALYZER_API_KEY` — optional, only when the analyzer endpoint requires it
- `BUDDY_GMAIL_WORKER_POLL_SECONDS` — defaults to 15 seconds

Generate secrets locally, store them in the platform's secret manager or a root-readable environment file, and never paste them into GitHub issues, PRs, logs, or the browser. Run the SQL migration before enabling OAuth. Configure Google Pub/Sub push OIDC to use the configured audience and service account; grant the Gmail push publisher identity permission to publish to the topic.

### Run and supervise

For a local test after the Node API is listening:
```bash
BUDDY_GMAIL_WORKER_API_URL=http://127.0.0.1:5000 \
BUDDY_GMAIL_WORKER_SHARED_SECRET='<generated-base64url-secret>' \
BUDDY_GMAIL_ANALYZER_URL=http://127.0.0.1:11434/v1/chat/completions \
BUDDY_GMAIL_ANALYZER_MODEL=qwen2.5-coder:7b \
python3 -m buddy.comms.gmail_sync_worker
```

Production must run the worker as a supervised, separate service (systemd/container/process supervisor), with automatic restart and secret injection. A sample hardened systemd unit is in `deploy/buddy-gmail-worker.service`. Do not run it as a GitHub Actions job or a short-lived request handler.

### Current worker safety boundary
- Only `gmail.readonly` is requested by the live Command Center flow.
- The worker has no draft, label, archive, delete, mark-read, or send capability.
- It processes message-added history, stores minimized summaries/action items/confidence/audit hash encrypted with AES-256-GCM, applies 90-day triage-result retention and 30-day processed-event retention, and advances the history cursor only after encrypted result persistence succeeds.
- The worker serializes sync per mailbox with database leases and heartbeats; expired history cursors fail closed and require a separately verified resynchronization path.
- The analyzer treats message text as untrusted input and receives no authority to execute actions. Message bodies and attachments are not logged or persisted by Buddy. The configured analyzer receives message text; the default is local Ollama, but a cloud endpoint receives the content if configured. Review that provider's data-use and retention terms. Message content is excluded from Buddy's own training datasets.
- Draft creation and other writes remain disabled until a separate one-time owner approval workflow is implemented and verified. Google documents that the broader Gmail compose/modify scopes can send email; they are intentionally not requested in this launch path.

### External release gates
Google classifies Gmail read-only as a restricted scope. Public release requires the applicable Google OAuth verification and security assessment, plus a published privacy policy/data-retention statement. Confirm the OAuth consent screen, authorized domains, exact redirect URI, Pub/Sub IAM and push-auth configuration, secret rotation/recovery, database restore, and a real staging mailbox test before calling this production-ready.
