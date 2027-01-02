# Buddy iOS + Android Messaging Bridge

## iPhone / iMessage / SMS
Use an owner-controlled Mac running an authorized BlueBubbles server as the iMessage relay. BlueBubbles webhooks do not support custom headers, so the local relay must authenticate the incoming BlueBubbles callback using the configured server password on a loopback-only listener, normalize the event, and then sign the forwarded Buddy webhook using the separate Buddy relay secret. Never expose the BlueBubbles password in logs or pass it to Buddy. The Mac relay forwards only owner-authorized inbound events to Buddy's signed webhook envelope. This adapter supports iMessage only (`messaging` channel). BlueBubbles' official FAQ says SMS is not supported; iPhone carrier SMS must use a separate, explicitly authorized SMS gateway and must not be routed through the BlueBubbles adapter. The relay must be paired to one registered device ID and owner account. See [BlueBubbles REST API and webhook documentation](https://docs.bluebubbles.app/server/developer-guides/rest-api-and-webhooks) and [BlueBubbles FAQ](https://bluebubbles.app/faq/).

## Android / SMS
Use an owner-installed Buddy Android companion or approved gateway. Grant only the OS permissions needed for the chosen feature. The initial Android contract supports SMS. Other app notifications require separate app-specific adapters and permissions; notification access is not blanket permission to read every conversation.

## Shared security contract
- HMAC-SHA256 signs `timestampSeconds.rawRequestBody`; reject stale signatures (five-minute default).
- Event IDs are replay-protected by an atomic PostgreSQL unique-key claim in the server route. The bounded in-memory store remains only for isolated unit tests and local development.
- Device ID, platform, provider, owner source consent, and owner/contact permissions are checked before Buddy receives message content. Provider contact IDs are HMAC-indexed and AES-256-GCM encrypted at rest, then resolved to Buddy contact IDs server-side; the webhook payload cannot nominate its own internal contact ID.
- Unknown and non-allowlisted contacts are denied.
- Inbound message bodies are processed in memory to create an owner-review draft and are never stored as raw message rows. Generated drafts are AES-256-GCM encrypted at rest and expire after seven days.
- Outbound messages reuse the communication-twin policy. Draft-only is the default; sends require explicit approval. Autonomous replies require allowlisted-routine mode, explicit contact permissions, and a low-stakes classification.
- High-impact financial, credential, contractual, medical, and legal content is blocked from autonomous replies.
- Transport is dependency-injected. The webhook transport sends only to configured HTTPS relay endpoints and uses secret references; it does not connect to a real phone until the native relay is installed, enrolled, and configured.
- Every outbound send requires a verified owner session, same-origin request, explicit approval, contact permission, and an idempotency key. An uncertain relay result is marked delivery_unknown and is not retried automatically.
- PostgreSQL owner RLS protects settings, devices, contact mappings, replay claims, drafts, audit events, and delivery receipts. Audit events are append-only for updates and contain no message body.

## Implemented backend routes and deployment requirements
- Owner-authenticated settings, device registration/revocation, contact mapping/revocation, draft listing/edit/reject, and explicit-approval send endpoints are implemented under /api/buddy.
- The inbound signed webhook route enforces a 32 KB body limit, per-IP rate limiting, HMAC timestamp verification, owner/device binding, contact permission checks, and durable replay claims.
- Apply migrations/0003_buddy_communication_twin.sql before using the database-backed routes.
- Configure BUDDY_COMMUNICATION_ENCRYPTION_KEY as a dedicated 32-byte base64url secret, plus BUDDY_IOS_RELAY_URL / BUDDY_ANDROID_RELAY_URL and their referenced 32-byte webhook secrets.

## Production integration gates still outstanding
1. Implement, sign, install, and security-review the iOS Mac relay and Android companion packages; complete device pairing and recovery UX.
2. Add participant-consent, opt-in/opt-out, and contact revocation UX; owner consent is not participant consent.
3. Add a scheduled cleanup job for expired drafts/replay records; owner export and explicit owner-wide deletion endpoints are implemented.
4. Implement encryption-key rotation and recovery; lost keys make contact mappings and drafts unreadable.
5. Add provider delivery-receipt callbacks and an owner reconciliation view for delivery_unknown outcomes.
6. Store relay secrets in a managed vault or OS keychain, rotate/revoke on unlink, and complete abuse monitoring and incident response.
7. Run staging end-to-end tests with dedicated owner-controlled devices and numbers before enabling production delivery.
8. Complete security review and owner acceptance. No autonomous reply, call answering, or voice cloning is enabled.

## Validation
```bash
node --import tsx --test tests/mobile-messaging-bridge.test.ts
npm run check
npm run test:governed
```

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_local_bridge.py](tools/buddy_local_bridge.py)
- [tools/buddy_research_benchmark_bridge.py](tools/buddy_research_benchmark_bridge.py)
- [server/mobile-messaging-bridge.ts](server/mobile-messaging-bridge.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/mobile-messaging-bridge.test.ts](tests/mobile-messaging-bridge.test.ts)
- [tests/test_buddy_local_bridge.py](tests/test_buddy_local_bridge.py)
