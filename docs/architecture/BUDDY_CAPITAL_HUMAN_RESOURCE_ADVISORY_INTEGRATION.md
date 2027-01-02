# Buddy Capital, Human Resource and Advisory Integration Map

## Capability ownership

| Capability | Implementation | Canonical evidence/source |
|---|---|---|
| Capital taxonomy and fit screening | buddy/finance/capital_funding_engine.py | Funding instrument definitions; no approval claims |
| Loan and equity cost calculations | buddy/finance/capital_funding_engine.py | Explicit calculation assumptions and tests |
| Human-resource discovery | buddy/resources/human_resource_navigator.py | config/watchtower/civic-opportunity-sources.json |
| Funding/resource policy | Existing Watchtower contracts | config/watchtower/civic-opportunity-policy.json |
| 211 and government service source adapters | Existing civic navigator | config/buddy-211-source-adapters.json and config/buddy-211-government-service-navigator.json |
| Legal/consulting/deal/mentor/teacher workflows | buddy/advisory/multi_domain_advisory_engine.py | Domain disclosures, prohibited acts and curated source URLs |
| Funding API | buddy/api/funding_router.py | Injected AuthenticatedPrincipal dependency; optional injected Global Intelligence Hub for combined funding discovery |
| Advisory API | buddy/api/advisory_router.py | Injected AuthenticatedPrincipal dependency |

## Avoiding duplicate systems

The repository already has a canonical 211, government-service and funding-discovery system in Watchtower and its civic source registry. This addition deliberately reuses that registry instead of creating another scheduler, opportunity store, or source catalog. The existing global intelligence work is a separate reviewable layer; this PR does not claim that its international discovery adapters are live or exhaustive.

The civic registry contained 70 curated source records at the initial funding/advisory implementation. The current follow-up branch adds three source-verified Wisconsin entries (WEDC's all-programs directory, Wisconsin DEHCR assistance, and Rock County's 2026 community/senior directory), bringing the branch catalog to 83 records, including a national LSC civil legal-aid directory, Wisconsin Court System and State Law Library legal-help directories, SEC Regulation Crowdfunding guidance, Investor.gov professional verification, FINRA BrokerCheck, SEC IAPD, SAMHSA crisis/treatment helplines, HealthCare.gov and Wisconsin BadgerCare Plus. These are catalog counts, not coverage percentages, proof of current availability, or evidence that every jurisdiction has been connected. The resource facade also reads config/buddy-211-source-adapters.json for handoff pathways; a listed adapter may be planned or require jurisdiction-specific integration and is never represented as a live local service directory.

## Human-resource coverage map

The resource facade maps common needs including housing, rent, food, utilities, healthcare, disability, veterans, education, employment, childcare, seniors, legal aid, emergencies, small business, nonprofit support, agriculture, invention, credit, housing finance, transportation and disaster recovery to existing source lanes. Natural-language keyword routing is a convenience layer, not a guarantee that every possible phrasing or local provider is indexed.

Janesville/Rock County/Wisconsin lookups must use exact jurisdiction evidence from the canonical civic registry and 211 coverage map. Do not infer local provider availability from a national source or neighboring county. The present registry and adapter contracts are US-first; international country-specific program coverage is not established by this implementation and must be added with jurisdiction-specific official sources and verification before it can be claimed.

## Advisory workflow and licensing boundaries

- Legal mode prepares research and drafts for licensed attorney review; it does not advise as counsel, represent, sign or file.
- Consulting mode supports operational planning; it does not perform CPA attestations or regulated investment advisory.
- Deal mode organizes research and handoff material; it does not broker, negotiate regulated transactions, accept transaction-based compensation or hold escrow/client funds.
- Mentor mode provides non-clinical coaching, not diagnosis or treatment.
- Teacher mode delivers education and proprietary progress evidence, not accredited degrees or professional licenses.

The disclosure is included in each advisory session response. A consuming UI must display it before presenting the associated work product.

## Host API integration

The FastAPI router factories require the same trusted per-user/per-tenant identity dependency used by Buddy's authenticated persona and creator routes:

    from buddy.api.funding_router import create_funding_router
    from buddy.api.advisory_router import create_advisory_router

    app.include_router(create_funding_router(
        principal_dependency=trusted_principal_dependency,
        global_hub_dependency=trusted_global_hub_dependency,
    ))
    app.include_router(create_advisory_router(principal_dependency=trusted_principal_dependency))

The current Buddy OS host app does not expose that trusted principal dependency as an importable application contract. Therefore these factories are intentionally not mounted by this PR. Do not substitute the platform admin token, a shared secret masquerading as a person, or a caller-provided user ID. Host identity integration and authenticated route tests are release prerequisites.

## Proposal, document and training-candidate layers

- `buddy/finance/proposal_generator.py` builds grant, SBA/business-loan summary, B2B SOW and GovCon SOW drafts from complete caller-supplied facts. Missing facts block output; grant budgets and contract payment milestones must reconcile exactly.
- `buddy/advisory/document_builder.py` builds unilateral and mutual NDA, MSA, SOW, SOP, deal teaser and lesson-plan Markdown drafts and renders minimal DOCX packages using the standard library. The `nda` schema is one-way; use `mutual_nda` for reciprocal party obligations.
- When the host injects its configured `BuddyGlobalIntelligenceHub`, `POST /api/buddy/funding/resources/funding-discovery` combines Janesville/Wisconsin and other jurisdiction-scoped civic registry leads with the Global Hub's official US funding directories. The response explicitly says eligibility and current funding are not verified.
- `scripts/export_funding_advisory_lessons.py` emits candidate Q&A from the canonical funding and advisory engines. Candidate rows remain pending human review, privacy not reviewed, rights unverified, training permission false and training eligible false.
- Proposal/document routes are part of the authenticated router factories. The factories remain unmounted until the host exposes the trusted per-user identity dependency.
- Candidate Q&A is not added to an approved manifest and does not update model weights or mastery.

## Approval boundaries

No grant/benefit application, loan or credit application, hard inquiry, contract, bid, legal filing, signature, payment, money movement or regulated transaction is submitted or accepted by these modules. User review and action-specific authorization remain mandatory. Sensitive credentials and full identity/credit records must not be requested in chat.

## Verification map

- tests/test_capital_funding_engine.py
- tests/test_human_resource_navigator.py
- tests/test_multi_domain_advisory_engine.py
- tests/test_buddy_advisory_api_factories.py — HTTP-level authenticated and unauthenticated route behavior, proposal/document responses and DOCX download
- tests/test_funding_proposal_generator.py
- tests/test_advisory_document_builder.py
- tests/test_funding_advisory_exporter.py
- Existing adjacent regressions: tests/test_civic_opportunity_navigator.py and tests/test_global_civic_coverage_contract.py

A test pass on an earlier commit does not verify a later commit. Record the exact PR head SHA and completed CI/security results before changing the draft status or claiming test readiness.


## Follow-up hardening

- Mutual and unilateral NDA templates are separate document types; do not label a one-way template as mutual.
- DOCX text sanitation uses the XML 1.0 permitted character ranges before XML serialization.
- Proposal monetary fields reject non-finite, negative (where prohibited), out-of-range and precision-overflow values rather than returning an uncontrolled server error.
- Router factory tests exercise real FastAPI requests using an `AuthenticatedPrincipal` and assert missing principals receive 401. This does not mount the factories in the production host; the host's trusted identity dependency remains a separately evidenced integration prerequisite.


## Combined funding-resource discovery endpoint

The funding router optionally registers `POST /api/buddy/funding/resources/funding-discovery` only when the host injects a real `BuddyGlobalIntelligenceHub` dependency. The endpoint combines the local Watchtower/211 source registry with the Global Hub's government and small-business directory entry points. If no hub dependency is supplied, the endpoint is not registered; it does not return a fake or placeholder success response.

The US directory stack includes Grants.gov, USA.gov benefits, SBA funding programs and Lender Match, SCORE mentoring, SEC adviser disclosure and SBA SBDC resources. The Global Hub currently provides discovery directories, not live offers. Non-US results are explicitly unverified discovery leads; international country-specific official-source coverage remains unestablished.


The navigator's need-to-lane routing is constrained to the seven lanes that actually exist in the authoritative 70-source registry. Tests reject phantom/unregistered lanes and verify that education searches surface Federal Student Aid/WIOA while housing-finance searches surface HUD counseling and USDA Rural Housing. The source catalog remains a curated lead set, not an exhaustive provider inventory.


The legal-aid lane includes the Legal Services Corporation's national locator, Wisconsin Court System Self-Help Law Center, and Wisconsin State Law Library legal-assistance directory. These are referral and self-help resources; they do not establish representation, case acceptance, legal eligibility, or an attorney-client relationship.


## Country-scoped discovery boundary

Resource search accepts a two-letter `country_code`. For the United States it returns the US federal/state/territorial/tribal/local registry and the relevant US 211 adapters. For non-US country codes it returns only sources explicitly tagged as multi-country or with an exact matching country code; it does not leak US-only grants, SBA programs, state benefits or US 211 adapters into international results. Country-specific non-US coverage remains unestablished unless an exact country source is present in the registry. The Global Hub's non-US web search is labeled as an unverified discovery lead.


The funding and credit lanes also include official securities-crowdfunding issuer guidance and investor-professional verification through Investor.gov, FINRA BrokerCheck and SEC IAPD. Buddy may explain how to verify an intermediary and point to official disclosures; it does not recommend securities, evaluate investment suitability or solicit investments.


Healthcare and emergency need routing includes the SAMHSA helpline directory, HealthCare.gov and Wisconsin BadgerCare Plus. These sources provide official information and referral/application routes; Buddy does not diagnose, determine benefit eligibility, enroll the person or replace emergency services.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/advisory/document_builder.py](../../buddy/advisory/document_builder.py); focused test: [tests/test_advisory_document_builder.py](../../tests/test_advisory_document_builder.py).
- Component: [buddy/finance/proposal_generator.py](../../buddy/finance/proposal_generator.py); focused test: [tests/test_funding_proposal_generator.py](../../tests/test_funding_proposal_generator.py).
