# Buddy Capital, Funding and Human Resource Intelligence

## Ownership

The engine adds deterministic cost calculations and heuristic fit screening across 45 funding/support instruments with six high-risk financing/scam guardrails. Live funding and public-resource discovery continues to use the canonical Watchtower registry at config/watchtower/civic-opportunity-sources.json and its policy contracts. The current branch registry contains 83 curated sources, including Wisconsin funding/human-assistance, civil legal-aid and investor-verification directories. It does not create a competing source catalog or claim exhaustive coverage.

## Coverage

The instrument taxonomy includes public benefits and housing/disaster assistance; government, foundation and cooperative-agreement grants; scholarships and fellowships; workforce support; CDFI, microloan, public loan-guarantee, SBA, bank, credit-union, peer and personal lending, including distinct SBA 7(a), 504 and Microloan use restrictions; student and housing finance; business cards and vendor terms; receivables, asset-based, equipment, agriculture, rural and venture debt; revenue-based finance; customer pre-funding; procurement, subcontract/supplier awards, economic-development incentives and purchase-order finance; seller financing and earnouts; angel/venture and joint-venture capital; rewards and regulated crowdfunding; licensing and royalties; sponsorships, donations, prizes and fiscal sponsorship; tax incentives; owner bootstrapping; friends-and-family contributions; and in-kind support. Payday loans, vehicle-title loans, daily-debit merchant cash advances, advance-fee scams, fraudulent credit repair and unverified investment solicitations are explicitly flagged as high-risk patterns rather than promoted funding recommendations.

Human-resource search maps housing, food, utilities, healthcare, disability, veterans, education, employment, childcare, seniors, legal aid, emergencies, small business, nonprofits, agriculture, inventors, credit, transportation and disaster needs to the canonical civic policy lanes. It also reads config/buddy-211-source-adapters.json for USA.gov, federal/state/local/tribal and United Way 211 handoff routes. Adapter metadata is not a live service listing; the local operator, provider, service area and current availability must be verified for the user's jurisdiction.

## Proposal drafting and candidate training

The evidence-bound proposal generator is documented in docs/finance/FUNDING_PROPOSAL_GENERATOR.md. It supports grant, SBA/business-loan summary, B2B SOW and GovCon SOW drafts. It blocks missing facts, reconciles budget and milestone totals, labels evidence as caller-supplied and unverified, and never submits an application or bid.

The Q&A exporter is scripts/export_funding_advisory_lessons.py. It writes pending candidate records under data/training/candidates; no rights, privacy, human approval, division assignment, training permission or model mastery is inferred.

## Matching and costs

A fit score is a transparent heuristic, not approval probability, credit decision, eligibility determination, award or underwriting. Only profile fields explicitly listed in consented_fields affect matching. Missing facts remain unknown. Protected traits are not used. Agencies and lenders decide eligibility and approval.

Loan math assumes fixed-rate fully amortizing monthly payments and an upfront fee deducted from proceeds. It excludes late fees, insurance, taxes, variable rates, prepayment penalties and other contract terms. The annualized cost calculation includes the origination fee. Factor-rate financing has a separate lump-sum equivalent cost estimator that is explicitly not labeled APR because daily/weekly remittance timing, holdbacks and reconciliation terms change the true cash-flow yield. Equity dilution uses post-money ownership math, not a valuation opinion.

## API and safety

The funding router requires the host's real AuthenticatedPrincipal dependency. It rejects caller-supplied identity and has no anonymous singleton router. No application, hard inquiry, bid, grant submission, loan acceptance, signature, payment or contract is performed. The user reviews and submits, with action-specific authorization for external actions.

Catalog presence is not a live offer. Recheck source authority, service area, availability, deadlines, eligibility, APR, fees and terms before presenting them as current. Do not collect passwords, MFA codes, SSNs, bank credentials or full credit reports in chat.

## Verification

Run pytest -q tests/test_capital_funding_engine.py tests/test_human_resource_navigator.py. Also run tests/test_civic_opportunity_navigator.py and tests/test_global_civic_coverage_contract.py as adjacent regressions. Exact-head CI and security checks are release evidence; unit tests alone do not establish production readiness.


## Amount-fit evidence boundary

The matcher records the requested amount but does not claim that an instrument's typical range matches it unless a current, source-backed range is available. Each candidate therefore returns `amount_fit_status=not_assessed_no_verified_instrument_amount_range`. The user must verify current minimums, maximums, fees, uses and provider terms through the linked official directories or lender.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/finance/capital_funding_engine.py](buddy/finance/capital_funding_engine.py)
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_capital_funding_engine.py](tests/test_capital_funding_engine.py)
