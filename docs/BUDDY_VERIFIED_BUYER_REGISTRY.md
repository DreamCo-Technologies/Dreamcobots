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


## Authenticated application integration

The repository now also includes a PostgreSQL-backed application path:

- \`shared/schema.ts\`: owner-scoped \`real_estate_buyer_buyboxes\` Drizzle table.
- \`migrations/20261213_buddy_real_estate_buyer_registry.sql\`: table constraints, owner index, forced row-level security, and transaction-local owner policy.
- \`server/real-estate-buyer-storage.ts\`: owner-scoped persistence, buy-box validation, proof freshness checks, and server-side deterministic matching.
- \`server/routes.ts\`: authenticated routes:
  - \`GET /api/buddy/real-estate/buyers\`
  - \`PUT /api/buddy/real-estate/buyers\`
  - \`POST /api/buddy/real-estate/buyers/match\`

The API derives the owner from the verified OAuth session; it does not accept an owner or tenant ID from request JSON. Write routes require same-origin requests. Buyer proof freshness uses the server clock, so callers cannot backdate an expired proof. The API returns opaque buyer IDs and evidence flags only, not contact details. It does not send buyer packets or outreach.

The cash-capacity flag is explicitly an operator-reviewed assertion plus a proof reference. The application does not inspect bank documents or independently verify balances. Humans must re-check current proof and approve each transaction-specific disclosure or offer.

### Deployment boundary

The migration is committed but is not evidence that it has been applied to the production database. The API and migration require exact-head CI, deployment migration execution, authenticated integration tests, and a live owner-isolation verification before being marked production-verified.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_buddy_category_system_registry.py](tools/generate_buddy_category_system_registry.py)
- [tools/promote_buddy_verified_incident.py](tools/promote_buddy_verified_incident.py)
- [tools/validate_buddy_adapter_registry.py](tools/validate_buddy_adapter_registry.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_promote_buddy_verified_incident.py](tests/test_promote_buddy_verified_incident.py)
