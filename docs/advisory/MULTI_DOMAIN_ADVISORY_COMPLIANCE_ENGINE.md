# Buddy Multi-Domain Advisory and Compliance Engine

## Domains

Structured workflows cover legal research and document preparation, business and operations consulting, deal research and licensed-professional handoff, executive/career/founder mentorship, and adaptive teaching/curriculum delivery.

## Boundaries

- Legal: primary-source research, issue spotting and first drafts only; no legal advice, representation, privilege claim, signing or filing. Attorney review is required before reliance or submission.
- Consulting: operational analysis and scenarios only; no CPA attestations, regulated investment advice or professional certification.
- Deal facilitation: market research, diligence organization and licensed-professional handoff only. No regulated brokerage, securities transaction activity, transaction-based compensation, escrow or client funds. Licensing varies by jurisdiction and transaction.
- Mentorship: coaching and accountability, not clinical diagnosis or treatment.
- Teaching: educational support and proprietary learning evidence only; no accredited degree, diploma, school credential or professional license claims.

## Resource provenance

URLs in domain specifications are curated starting points, not live verification receipts. Recheck official domain, scope, current rules and jurisdiction before relying on them. Human-resource discovery reads the canonical Watchtower civic source registry rather than duplicating it.

## API and identity

The advisory router requires the host's real AuthenticatedPrincipal dependency. Do not mount anonymously or with caller-supplied identity or a shared admin token. Use the same trusted identity and tenant scope as existing authenticated Buddy routes.

## Approval and evidence

The engine returns a structured workflow and source bundle only. It performs no external action. Applications, filings, contracts, bids, signatures, regulated transactions and consequential commitments remain user-controlled and require action-specific authorization. API integration must be tested with the host identity provider before routes are mounted.

## Document generation

The companion builder is buddy/advisory/document_builder.py. It supports NDA, MSA, SOW, SOP, deal teaser and lesson-plan drafts in Markdown and DOCX. Required facts must be supplied; missing terms block generation. The DOCX renderer uses the standard library and represents Markdown tables as text. Legal and deal disclosures remain visible, and no document is signed, filed, sent or accepted.

The authenticated advisory router exposes /api/buddy/advisory/documents/build and /api/buddy/advisory/documents/docx when mounted through the host's trusted principal dependency.

## Verification

Run pytest -q tests/test_multi_domain_advisory_engine.py tests/test_buddy_advisory_api_factories.py. Exact-head CI and security checks are required before release.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/advisory/multi_domain_advisory_engine.py](buddy/advisory/multi_domain_advisory_engine.py)
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_multi_domain_advisory_engine.py](tests/test_multi_domain_advisory_engine.py)
