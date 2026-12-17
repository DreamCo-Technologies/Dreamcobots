# Buddy Capital, Human Resource and Advisory Integration Map

## Capability ownership

| Capability | Implementation | Canonical evidence/source |
|---|---|---|
| Capital taxonomy and fit screening | buddy/finance/capital_funding_engine.py | Funding instrument definitions; no approval claims |
| Proposal drafting | buddy/finance/proposal_generator.py | Caller-supplied facts and evidence refs; grant, loan and SOW drafts only |
| Advisory documents | buddy/advisory/document_builder.py | NDA/MSA/SOW/SOP/deal teaser/lesson-plan facts; Markdown and DOCX draft output |
| Candidate lesson export | scripts/export_funding_advisory_lessons.py | Repository taxonomy only; candidate records are not approved or training-eligible |
| Loan and equity cost calculations | buddy/finance/capital_funding_engine.py | Explicit calculation assumptions and tests |
| Human-resource discovery | buddy/resources/human_resource_navigator.py | config/watchtower/civic-opportunity-sources.json |
| Funding/resource policy | Existing Watchtower contracts | config/watchtower/civic-opportunity-policy.json |
| 211 and government service source adapters | Existing civic navigator | config/buddy-211-source-adapters.json and config/buddy-211-government-service-navigator.json |
| Legal/consulting/deal/mentor/teacher workflows | buddy/advisory/multi_domain_advisory_engine.py | Domain disclosures, prohibited acts and curated source URLs |
| Funding API | buddy/api/funding_router.py | Injected AuthenticatedPrincipal dependency |
| Advisory API | buddy/api/advisory_router.py | Injected AuthenticatedPrincipal dependency; includes Markdown/DOCX document routes |
| Proposal API | buddy/api/funding_router.py | Injected AuthenticatedPrincipal dependency; includes proposal draft route |

## Avoiding duplicate systems

The repository already has a canonical 211, government-service and funding-discovery system in Watchtower and its civic source registry. This addition deliberately reuses that registry instead of creating another scheduler, opportunity store, or source catalog. The existing global intelligence work is a separate reviewable layer; this PR does not claim that its international discovery adapters are live or exhaustive.

The existing civic registry contains 70 curated source records at the time of this implementation. That number is a catalog count, not a coverage percentage, proof of current availability, or evidence that every jurisdiction has been connected. The resource facade also reads config/buddy-211-source-adapters.json for handoff pathways; a listed adapter may be planned or require jurisdiction-specific integration and is never represented as a live local service directory.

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

    app.include_router(create_funding_router(principal_dependency=trusted_principal_dependency))
    app.include_router(create_advisory_router(principal_dependency=trusted_principal_dependency))

The current Buddy OS host app does not expose that trusted principal dependency as an importable application contract. Therefore these factories are intentionally not mounted by this PR. Do not substitute the platform admin token, a shared secret masquerading as a person, or a caller-provided user ID. Host identity integration and authenticated route tests are release prerequisites.

## Approval boundaries

No grant/benefit application, loan or credit application, hard inquiry, contract, bid, legal filing, signature, payment, money movement or regulated transaction is submitted or accepted by these modules. User review and action-specific authorization remain mandatory. Sensitive credentials and full identity/credit records must not be requested in chat.

## Verification map

- tests/test_capital_funding_engine.py
- tests/test_human_resource_navigator.py
- tests/test_multi_domain_advisory_engine.py
- tests/test_buddy_advisory_api_factories.py
- tests/test_funding_proposal_generator.py
- tests/test_advisory_document_builder.py
- tests/test_funding_advisory_exporter.py
- Existing adjacent regressions: tests/test_civic_opportunity_navigator.py and tests/test_global_civic_coverage_contract.py

A test pass on an earlier commit does not verify a later commit. Record the exact PR head SHA and completed CI/security results before changing the draft status or claiming test readiness.

## Proposal, document and training-candidate boundaries

The proposal generator reconciles grant budgets and contract payment milestones and labels applicant evidence as unverified until independently checked. The document builder produces Markdown and minimal DOCX files; Markdown is canonical and tables are represented as text in the DOCX conversion. Neither builder signs, files, submits, negotiates or accepts any document.

The lesson exporter writes only to data/training/candidates and marks all records pending review, privacy not reviewed, rights unverified, training permission false, and training eligible false. It does not add records to the authorized training manifest or update any model weights. Promotion must use the existing dataset family compiler and training authorization gates.
