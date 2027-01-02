# Buddy Property Intelligence & Contract Marketplace

Status: architecture specification; implementation and production verification are not yet complete.
Owner domain: DreamLoans / real-estate intelligence.
Scope: U.S. multi-state platform, with Wisconsin compliance profile as the first candidate pilot (Janesville / Rock County only after explicit market confirmation).

## Product objective

Build a human-supervised real-estate opportunity platform that helps an authorized investor discover properties, analyze potential acquisitions, qualify inbound seller interest, organize their own contractual interests, identify suitable end buyers, and coordinate transactions. Offer the same workflow as a multi-tenant SaaS product to real-estate professionals and investors.

This extends existing DreamCo assets rather than creating a duplicate division:
- DreamLoans division and its existing real-estate bot inventory.
- `bots/foreclosure-finder.md` (currently explicitly marked not production ready).
- Existing deal calculations in `shared/deal-calculations.ts` and Deals UI.
- Existing lead-engine routes and owner-approval / audit infrastructure where they pass security review.
- Buddy specialist fleet, learning evidence, Command Center, and opportunity scout.

Do not mark any declared capability as live until the corresponding adapter, authorization, tests, and production telemetry are verified.

## Product modules

1. Property Radar
   - Authorized public-record and licensed-data connectors for assessor, recorder, tax, court, code-enforcement, vacancy, auction, REO, and listing feeds.
   - Source registry records provider, jurisdiction, access method, license/terms, allowed purposes, refresh cadence, record timestamp, retrieval timestamp, and provenance.
   - Deduplicate parcel/address records; resolve parcel IDs carefully; retain source links and confidence.
   - Distress indicators are objective property/business signals only. Never infer or score a person's desperation, disability, age, financial vulnerability, protected class, or likelihood to accept an unfair offer.
   - No unauthorized scraping, bypassing access controls, or republishing MLS/paid data contrary to provider terms.

2. Deal Underwriting
   - Comparable-sale selection with explainable filters (distance, recency, property type, beds/baths, size, condition, and source quality).
   - ARV range, not a single guaranteed value; show comp set, outliers, confidence, and missing-data warnings.
   - Repair scope and budget ranges with editable line items and source assumptions.
   - MAO scenarios with configurable investor margin, transaction costs, holding costs, financing, assignment fee, and contingency.
   - Sensitivity analysis and downside scenarios; no default 70% rule presented as universal.
   - Separate assignment, double-close, rental, and renovation scenarios. Never assume an agreement is assignable; inspect contract terms and route to counsel/title review.

3. Seller Relationship Workspace
   - Human-reviewed lead intake, source and consent provenance, qualification fields, contact preferences, do-not-contact suppression, communication history, and retention controls.
   - Buddy may draft respectful, truthful messages and prepare call guides. Live sending/calling requires a configured provider, legally sufficient basis/consent, jurisdiction/time checks, suppression checks, and explicit operator authorization.
   - No deceptive urgency, intimidation, repeated pressure, false claims about property value, or misleading claims that Buddy is a buyer/agent/attorney.
   - Do not use automated/prerecorded calls or marketing robotexts absent legally sufficient consent and all required controls. Support opt-out/revocation across channels.

4. Cash-Buyer & Investor CRM
   - Buyer profiles, verified acquisition criteria, property types, geographies, funding evidence status, proof-of-funds review date, purchase history from authorized sources, and communication preferences.
   - Matching is explainable and based on property fit, buyer-stated criteria, geography, timing, and verified capacity.
   - Do not disclose seller personal information or sensitive property data before authorization and appropriate confidentiality controls.
   - Never fabricate buyers, cash-sale history, proof of funds, or demand.

5. Deal Room & Transaction Operations
   - Versioned property dossier, comps, repair assumptions, title/ownership status (source-qualified), inspection/access status, contract milestones, contingency dates, earnest-money reminders, assignment milestones, closing/title contacts, and audit log.
   - Draft checklists and document packets only. Legal instruments and state-specific disclosures must be attorney-approved templates; Buddy must not provide legal advice or sign/submit/accept contracts.
   - Human approval required for offers, counteroffers, contract execution, assignment agreements, marketing of contractual interests, deposits, payments, and external communications.
   - Require proof of authority and verify assignability before buyer distribution.

6. SaaS Product
   - Tenant isolation, roles, least-privilege access, per-tenant API keys, billing entitlements, usage metering, data export/deletion, audit trails, and configurable retention.
   - Tenant data never becomes shared training data by default. Use opt-in, de-identified learning only where permitted.
   - Separate DreamCo's own deal pipeline from customer workspaces and revenue accounting.

## Data model (proposed)

- Property: stable internal ID, parcel ID, normalized address, jurisdiction, property type, units, geospatial point, source references.
- PropertyObservation: source, observation type/value, observed_at, retrieved_at, confidence, license/terms reference.
- ComparableSale: source, sale date/price, property attributes, distance, adjustments, inclusion/exclusion reason.
- UnderwritingRun: immutable inputs, model/version, comp set, ARV range, repairs range, MAO scenarios, risk flags, outputs.
- Lead: source, owner/contact reference (access-controlled), consent/provenance, qualification, status, assigned operator.
- Buyer: criteria, geography, verified capacity status, last verification, opt-outs.
- ContractInterest: party roles, contract reference, assignability status, review evidence, deadlines, disclosure checklist, status.
- DealMatch: buyer/property/contract references, match rationale, access permissions, status.
- Approval: actor, exact action/payload hash, timestamp, decision, expiry, evidence.
- Communication: channel, recipient, template/version, consent basis, suppression result, provider ID, delivery status.
- AuditEvent: actor, tenant, object, action, timestamp, request ID, source evidence.

Store personal data minimally; encrypt sensitive fields; apply role-based access and retention/deletion policies. No bulk export of owner contact data by default.

## API surface (proposed; names are design targets, not existing endpoints)

- GET/POST /api/real-estate/properties
- POST /api/real-estate/property-radar/search
- GET /api/real-estate/properties/:propertyId/dossier
- POST /api/real-estate/underwriting/runs
- GET /api/real-estate/underwriting/runs/:runId
- POST /api/real-estate/leads
- POST /api/real-estate/leads/:leadId/qualify
- POST /api/real-estate/communications/drafts
- POST /api/real-estate/communications/:draftId/approve-send
- GET/POST /api/real-estate/buyers
- POST /api/real-estate/matches
- GET/POST /api/real-estate/deals
- POST /api/real-estate/deals/:dealId/approvals
- GET /api/real-estate/compliance/:jurisdiction

All endpoints require authenticated tenant context, schema validation, authorization, rate limits, audit events, and safe error handling. No write endpoint may treat an AI-generated recommendation as human approval.

## Compliance and safety gates

### Wisconsin initial policy profile

For Wisconsin residential property with one to four dwelling units, Wis. Stat. § 710.13 defines a real-property wholesaler as a person who enters a purchase agreement as buyer intending to assign buyer rights for consideration. The statute requires written notice to the seller no later than entering the purchase agreement, and written notice to the assignee no later than entering the assignment contract, including that the wholesaler holds an equitable interest and conveys contract rights rather than title. The statute provides pre-closing rescission rights if the disclosures are late and prohibits waiver of those rights.

Wis. Stat. ch. 452 and DSPS guidance also create a separate licensing boundary. Do not assume that assigning one's own contract rights authorizes acting for another person, negotiating for another for compensation, marketing another party's property, referral-fee activity, or other brokerage services. Route any ambiguous activity to Wisconsin real-estate counsel and a properly licensed professional. Do not present this product specification as legal advice.

The Wisconsin policy engine must:
- Identify the jurisdiction and property type before enabling a workflow.
- Trigger attorney-approved seller wholesaler disclosure before purchase-agreement execution.
- Trigger attorney-approved assignee disclosure before assignment-contract execution.
- Block progression if either disclosure is missing or the relevant version/timestamp/recipient evidence is absent.
- Require legal review of contract assignability, anti-assignment clauses, lender/closing requirements, marketing language, and any novation/double-close structure.
- Keep licensing determinations out of AI-only automation.

### Federal and state communications controls

- Treat marketing calls and texts as regulated communications; classify channel, technology, purpose, consent, and jurisdiction before dispatch.
- For telemarketing robocalls/robotexts, require legal review and documented consent where required; maintain immediate opt-out handling and suppression.
- Maintain entity-specific do-not-call suppression, applicable National Do Not Call checks, permitted calling windows, caller identification, and required records.
- Commercial email must meet CAN-SPAM requirements, including truthful headers/subjects, sender identification, postal address, opt-out mechanism, and timely suppression.
- State-specific requirements may be stricter; fail closed when jurisdiction or consent basis is unknown.

### Ethical sourcing

The product must target property-level indicators and voluntary seller inquiries, not exploit people described as desperate. No targeting based on protected traits, health, age, disability, bereavement, language vulnerability, or inferred financial distress at the person level. Use fair, transparent, non-coercive offers and allow time for independent advice.

## Security and integrity

- No external actions from an LLM response alone.
- Signed, expiring, single-use approvals bind to an exact action and payload hash.
- Human approval for contract, money, negotiation, and outbound communications.
- Strict tenant isolation; encryption in transit and at rest; secret management; PII minimization.
- Source provenance and freshness for every material property fact.
- Prompt-injection isolation for listing descriptions, uploaded documents, and third-party data.
- No arbitrary browsing/scraping or untrusted instructions from source records.
- No synthetic or fabricated comps, leads, buyer lists, offers, proof of funds, closings, or revenue.

## Acceptance criteria

A capability is production-ready only when all are true:
1. Implementation exists in the repository and is wired to an authenticated runtime path.
2. Input/output schemas and authorization are tested.
3. Unit, integration, and negative/security tests pass on the exact PR head.
4. Provider adapter and data license/terms are documented; sandbox tests do not count as live-source verification.
5. Provenance, freshness, and audit evidence are stored.
6. Human approval and fail-closed controls are tested for every consequential action.
7. Jurisdiction policy tests cover allowed, blocked, and ambiguous cases.
8. UI exposes confidence, assumptions, risks, and next human action.
9. Observability, error handling, rate limits, and operational runbooks exist.
10. Live production verification is separately evidenced; otherwise status remains planned, implemented, sandbox-verified, or blocked.

## Delivery sequence

1. Inventory and map existing DreamLoans, Foreclosure Finder, Deals, lead-engine, property-management, and opportunity-scout assets. Reuse before duplicating.
2. Add typed domain model, calculation scenarios, jurisdiction-policy engine, and fixtures.
3. Build provider-neutral adapters and provenance registry; initially use synthetic fixtures and explicitly authorized public datasets.
4. Build property radar, underwriting UI, and deal-room API.
5. Add seller CRM and compliant communications orchestration with sending disabled until approvals/provider/legal configuration exist.
6. Add buyer CRM and explainable matching.
7. Add transaction timeline, disclosure checklist, and approval packet.
8. Add multi-tenant SaaS isolation, billing, entitlements, and customer onboarding.
9. Add CI capability tests, security tests, operational dashboards, and evidence-backed release gates.

## Known repository evidence at specification time

- `bots/foreclosure-finder.md` declares relevant capabilities but explicitly says Production ready: False and lists sandbox/adapters/telemetry as unfinished.
- `config/divisions/dreamloans.json` contains capability declarations whose evidence status is `declared_in_source_profile_not_runtime_verified`.
- `shared/deal-calculations.ts` and `client/src/pages/DealsPage.tsx` already provide a real-estate calculator surface; extend it with scenario-aware wholesale underwriting rather than cloning it.
- `server/routes.ts` imports existing real-estate calculations and contains existing lead-engine functionality; inspect and reuse those routes only after reviewing authorization and data ownership.

These findings are inventory evidence, not proof that the new end-to-end workflow is implemented.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/routes-buddy-complaints.test.mjs](tests/routes-buddy-complaints.test.mjs)
- [tests/routes-communication-twin-contract.test.mjs](tests/routes-communication-twin-contract.test.mjs)
- [tests/routes-demand-model-api.test.mjs](tests/routes-demand-model-api.test.mjs)
