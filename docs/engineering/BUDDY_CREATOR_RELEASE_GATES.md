# Buddy Creator Studio and Commercial Release Gates

**Current release state: BLOCKED.** The public creator onboarding and commercial licensing flags default to false. Keep them false until the exact release commit has independently verified evidence for every applicable gate.

## Feature flags

- `PUBLIC_CREATOR_ONBOARDING=false`
- `COMMERCIAL_LICENSING_ENABLED=false`
- `BUDDY_SIGNING_MODE=kms` in production. `local_test` is permitted only in isolated tests/development.
- Production rights signing must use an injected AWS KMS, GCP KMS, or HSM-backed signer. There is no production HMAC fallback.

## Required release evidence

- [ ] Exact-head Repository Test Matrix, Media Studio Contract Tests, Buddy OS Contract Verification, CodeQL, Code Trust Gate, and dependency review are green.
- [ ] Authenticated Buddy identity, KYC/liveness, two-account asset-specific consent, scope checks, expiry, and revocation are verified.
- [ ] Qualified legal review covers applicable biometric processing notices and consent (including BIPA/GDPR where applicable), privacy, right of publicity, copyright, performer/union, employment, and theatrical-film terms.
- [ ] KMS/HSM least-privilege IAM, key-version retention, signing verification, rotation, and rollback drill pass in staging.
- [ ] Encrypted .buddyvault export/restore, tamper detection, tenant isolation, user key recovery, and deletion controls pass in staging.
- [ ] Live payment webhooks are signature-verified and idempotent; capture, escrow, payout, refund, dispute freeze, and license revocation are proven against the canonical Money OS ledger.
- [ ] Actual playable media outputs, byte-derived SHA-256 hashes, signed provenance receipts, synthetic-media disclosure, moderation, and takedown flows are verified.
- [ ] Cross-tenant denial, revoked OAuth denial, data portability, workflow-memory deletion/retention, and no shared-training leakage are independently tested.

## Integration boundaries

- Portable content remains in the canonical Buddy vault; the bundle codec does not create a second database.
- Private app workflow memory must use the canonical Buddy private-memory backend. The in-memory analyzer is available only in explicit local-test mode.
- Payment transaction state and webhook idempotency belong to Money OS. The creator coordinator has no simulated gateway or parallel transaction database.
- Signed media provenance receipts are stored in the existing `artifacts/telemetry/buddy_evidence.db` through the media-provenance receipt family. They are not division training metrics and do not satisfy the four-domain production certification gate by themselves.
- Google Takeout and Meta export are user-directed official portal handoffs. Spotify Web API reads only explicitly granted OAuth scopes and is not represented as a complete privacy archive.

## Non-claims

No provider account is connected by catalog registration. No identity or rights review is performed by a unit-test fixture. No creator revenue, payment settlement, production KMS, live render, production API mount, or model training is claimed without the corresponding independent receipt.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_buddy_multimodal_studio.py](tools/generate_buddy_multimodal_studio.py)
- [website/buddy-interface-studio.html](website/buddy-interface-studio.html)
- [website/buddy-interface-studio.js](website/buddy-interface-studio.js)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-interface-studio.test.mjs](tests/buddy-interface-studio.test.mjs)
