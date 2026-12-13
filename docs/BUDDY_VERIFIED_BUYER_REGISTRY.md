# Buddy Verified Buyer Registry

## Scope

The first implementation is an offline SQLite registry and deterministic buy-box matcher at `buddy.hustles.buyer_registry.BuyerRegistry`. It stores only tenant/user-scoped opaque buyer IDs, market and property criteria, evidence references, proof validity windows, terms-review state, and permission to receive deal summaries.

It intentionally does not store personal names, phone numbers, email addresses, skip-trace results, or sensitive personal narratives. The registry does not contact buyers, send deal packets, negotiate, reserve funds, or represent a buyer as committed.

## Verification gates

A buyer is eligible for matching only when all of the following are true:

- The record belongs to the requesting tenant and user.
- The buyer profile is active.
- An authorized operator has reviewed cash-capacity proof, recorded as `cash_capacity_proof_reviewed`, and attached a proof reference. The registry stores that review assertion; it does not independently validate document contents, balances, or funds availability.
- The proof verification timestamp is not in the future and the proof has not expired.
- Source/provider terms have been reviewed.
- The buyer has consented to receive deal summaries.
- State, ZIP prefix, property type, price, repair budget, and combined purchase-plus-repair LTV fit the buy box.

A match is a review candidate, not proof of funds currently available, an offer, an agreement, or a commitment to purchase. Humans must verify current proof and obtain transaction-specific approval before sharing any property packet.

## Underwriting binding

`apply_verified_buyer_matches` requires the expected tenant and user IDs and transfers only the registry's operator-reviewed buyer count, match count, evidence flag, and opaque buyer IDs into a copied underwriting lead. It rejects cross-tenant/user results and results that do not assert the privacy-minimized response contract.

The underwriting engine now requires a operator-reviewed, consented pre-matched buyer before any strategy can qualify for human review. Co-wholesale JV additionally requires a operator-verified JV partner, approved JV agreement, and verified contract assignability.

## Security and operational boundary

- SQLite rows are keyed by tenant, user, and opaque buyer ID.
- Reads are always filtered by tenant and user.
- No contact details are returned.
- No automatic external action is enabled.
- Registry and matching behavior currently run offline; no authenticated API, production database migration, live buyer intake, provider integration, or production access controls are claimed.
- Before deployment, add authenticated owner-scoped API routes, production database/RLS migration, audited proof review, consent revocation, data retention/deletion, rate limiting, monitoring, and integration tests.

## Validation

Unit tests cover tenant/user isolation, expired or unverified proof, buyer consent, market and underwriting fit, privacy-minimized output, and binding of verified matches into underwriting evidence.
