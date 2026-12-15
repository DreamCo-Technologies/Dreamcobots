# Buddy Data Sovereignty and Creator Economy

**Status:** initial implementation slice; not production-certified.

## Canonical ownership
- Data discovery and export must extend \`config/buddy-portable-vault-program.json\` and the existing connector registry.
- Persist user-selected content only through the canonical encrypted portable-vault writer. Do not add a second SQLite vault or store plaintext exports in Dream Brain.
- Workflow observation is per-user and per-app opt-in. Events must come from authorized integrations or explicit user actions; never scrape browser history, capture keystrokes, or decompile proprietary apps.
- Private workflow memories are not shared training data. Training permission defaults to false.
- Voice/likeness consent extends the existing Buddy identity and CAP-11 ConsentVault surfaces. The module accepts an authenticated identity-verification callback and a signing-key abstraction; production must use the canonical identity service and KMS-backed signing.
- Creator feed/publishing and payouts must be mounted in the existing API and commercial ledger. This slice does not create an independent payment processor or social-network backend.

## Rights protocol
An asset grant binds the exact content hash, owner, recipient, permitted tier, purpose, channel, territory, expiry, attribution, transformations, sublicensing, disclosure, price, and royalty rate. The owner sends an offer; the second verified Buddy account must explicitly accept. Every generation/publish request rechecks the current asset hash and active grant. Either party can revoke future use. A hash is integrity evidence, not identity proof; a signature must be verified with a protected signing key. The included HMAC is a local testable implementation and must be replaced by KMS-backed signing in production. Asset registration also requires an injected asset-rights verifier; the unit tests use a controlled fixture and do not constitute real-world identity or rights verification.

A synthetic-original label records declared provenance; it does not prove that generated media cannot resemble a real person. Similarity, impersonation, and prohibited-use review remain required.

## Data portability
- The source directory lists only registered adapters.
- Export requests are prepared for user review; provider submission must use documented APIs or official workflows and explicit user approval.
- Archive ingestion rejects path traversal and resource-exhaustion archives, computes digests, and streams bytes to an injected encrypted vault writer.
- Provider-side deletion and Buddy-copy deletion are separate actions and must report separate receipts.
- GDPR/CCPA applicability and response rights depend on jurisdiction and provider role; this code does not provide legal advice or automatically file requests.

## Creator monetization
The creator service checks rights for every asset before persisting a post. Revenue splitting uses integer cents and basis points; platform fees, taxes, refunds, chargebacks, payout settlement, and disputes remain the responsibility of the canonical commercial ledger. No creator earnings are guaranteed.

## Test
Run the focused test file with the repository's supported pytest environment:
\`pytest -q tests/test_buddy_sovereignty_creator_consent.py\`

A passing unit test is not proof of production readiness. Required next gates: canonical DB migration ownership, KMS signing integration, real authenticated identity integration, encrypted vault adapter integration, API/auth mounting, cross-tenant tests, malware scanning, media renderer receipts, payment-ledger integration, legal review, and exact-head CI.
