# Buddy Personal Communication Twin

## Purpose

Buddy Personal Communication Twin is a governed communications capability inside Buddy OS. It can learn owner-approved writing preferences, retrieve authorized conversation context, prepare drafts, and operate approved communication workflows. It is not a human impersonation system.

## Existing capabilities to reuse

- `server/communication-behavior.ts` and `config/buddy-communication-behavior.json` remain the canonical writing-style and communication-preference layer.
- Existing Buddy memory, autonomy, connection, secret-intake, approval-notification, and provider-integration systems remain the integration boundaries.
- This feature must not introduce a second identity store, credential vault, vector database, or outbound dispatcher.

## Initial code-backed scope

- Typed channel, relationship, contact-permission, and autonomy contracts.
- Fail-closed authorization decisions for read, draft, send, routine auto-reply, call answering, and owner-voice synthesis.
- Source ingestion requires both owner authorization and explicit source consent.
- Raw message retention is disabled in the ingestion result contract.
- Communication content is never included in the audit event contract.
- High-impact content is blocked from autonomous send/reply paths.
- Voice workflows require owner voice consent where applicable, AI disclosure, and human takeover availability.
- Training eligibility is explicitly not granted by ingestion.

## Autonomy defaults

1. `draft_only` is the default.
2. Sending requires per-action owner approval.
3. Routine auto-replies require `allowlisted_routine`, contact-level send and auto-reply permission, and an explicit low-stakes classification.
4. Unknown contacts are denied.
5. Financial, credential, contractual, medical, and legal content is blocked from autonomous handling.
6. AI disclosure and a human takeover path are mandatory for voice workflows.

## Implemented server workflow

The backend now includes owner-authenticated settings and device-management routes, a durable PostgreSQL replay store, encrypted provider-contact mappings, encrypted generated drafts, and a generic signed HTTPS relay adapter.

1. Authenticate the owner with the existing verified OAuth session.
2. Save owner communication permissions and the approved communication-style profile.
3. Register an iOS or Android relay with an environment-variable secret reference; the secret value is never stored in the database.
4. Map provider contact IDs to Buddy contact IDs. Provider IDs are HMAC-indexed and AES-256-GCM encrypted at rest.
5. Verify the signed raw webhook body, timestamp, owner/device registration, source consent, contact permissions, and atomic replay claim.
6. Process the inbound body in memory to generate a draft using the owner's communication profile. The raw inbound body is not persisted or used for model training.
7. Store only the generated draft, encrypted at rest, with a seven-day expiry.
8. Require a separate authenticated, same-origin owner action for every outbound send. Sends use an idempotency key; uncertain relay outcomes are marked delivery_unknown and are never retried automatically.
9. Record content-free audit events and provider acceptance receipts.

### Implemented API surface

- GET/PUT /api/buddy/communication-twin/settings
- GET/POST /api/buddy/mobile-bridge/registrations
- DELETE /api/buddy/mobile-bridge/registrations/:deviceId
- POST /api/buddy/mobile-bridge/registrations/:deviceId/contact-mappings
- DELETE /api/buddy/mobile-bridge/registrations/:deviceId/contact-mappings/:contactId
- GET /api/buddy/mobile-bridge/readiness
- POST /api/buddy/mobile-bridge/:ownerId/:deviceId/webhook
- GET/PATCH /api/buddy/mobile-bridge/drafts
- POST /api/buddy/mobile-bridge/drafts/:draftId/reject
- POST /api/buddy/mobile-bridge/drafts/:draftId/send

Management routes require verified OAuth identity and same-origin mutations. The inbound webhook is unauthenticated at the session layer but requires the registered device's HMAC signature and a durable replay claim.

### Required deployment configuration

- Apply migrations/0003_buddy_communication_twin.sql before enabling the routes.
- Set BUDDY_COMMUNICATION_ENCRYPTION_KEY to a dedicated 32-byte base64url secret. It encrypts provider contact IDs and generated drafts using purpose-derived AES-256-GCM keys.
- Set BUDDY_IOS_RELAY_URL and/or BUDDY_ANDROID_RELAY_URL to owner-controlled HTTPS relay endpoints.
- Configure the matching BUDDY_IOS_RELAY_SECRET / BUDDY_ANDROID_RELAY_SECRET (or another approved environment reference) with at least 32 random bytes.
- Keep AUTH_SESSION_SECRET and DATABASE_URL configured. Never place secret values in browser storage, request bodies, or the database.

The generic relay adapter is implemented, but no native iOS Mac relay, Android companion package, Gmail adapter, Microsoft Graph adapter, carrier-SMS gateway, or voice provider is bundled or automatically connected by this backend.

## Data and privacy rules

- Import only sources explicitly authorized by the owner and covered by applicable participant consent.
- Do not ingest third-party conversations merely because a device export is available.
- Minimize content, redact secrets, and prefer derived preference summaries over raw transcript retention.
- Do not use communication data for model training or fine-tuning without a separate, source-specific rights and owner authorization workflow.
- Support export, correction, revocation, and deletion through the existing privacy controls.
- Encrypt provider contact identifiers and generated draft bodies at rest; store only secret references, never provider secret values.
- Raw inbound message bodies are processed ephemerally and are not written to database rows or audit logs.
- Generated drafts expire after seven days and are hidden from normal listing after expiry. Expired drafts are physically removed when the owner lists drafts or a new inbound draft is created. An independent scheduled cleanup job remains outstanding. Owner export and explicit owner-wide deletion endpoints are implemented.
- Keep encryption keys in a managed secret store, restrict access, and plan an explicit key-rotation procedure.

## Production gates still outstanding

- Apply and verify the PostgreSQL migration in a staging database with RLS tests under the actual application database role.
- Build, sign, install, and security-review the owner-controlled BlueBubbles Mac relay and Android companion packages; complete device pairing and recovery UX.
- Add participant consent, contact opt-in/opt-out, and revocation UX. Owner consent alone is not proof of participant consent.
- Add a scheduled cleanup job for expired drafts/replay events; owner export and explicit owner-wide deletion endpoints are implemented.
- Implement key rotation and recovery for BUDDY_COMMUNICATION_ENCRYPTION_KEY; a lost key makes encrypted contact mappings and drafts unreadable.
- Add provider delivery-receipt callbacks and an owner reconciliation screen for delivery_unknown outcomes.
- Add abuse monitoring, per-device quotas, operational alerting, incident response, and privacy/security review.
- Run staging end-to-end tests with dedicated owner-controlled devices and numbers.
- Obtain owner acceptance before enabling any production device or external send.

No autonomous reply, call answering, voice cloning, or background send is enabled by these routes.

## Validation

Run:

```bash
node --import tsx --test tests/communication-twin.test.ts tests/communication-twin-storage-contract.test.mjs
npm run check
```

The tests exercise the policy engine only. They do not prove provider connectivity, account ownership, production delivery, call handling, or legal compliance.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/communication-behavior.test.ts](tests/communication-behavior.test.ts)
