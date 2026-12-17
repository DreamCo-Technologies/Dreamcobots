# Buddy Capital, Funding and Human Resource Intelligence

## Ownership

The engine adds deterministic cost calculations and heuristic fit screening. Live funding and public-resource discovery continues to use the canonical Watchtower registry at config/watchtower/civic-opportunity-sources.json and its policy contracts. It does not create a competing source catalog or claim exhaustive coverage.

## Coverage

The instrument taxonomy includes public benefits, restricted government and foundation grants, workforce support, CDFI and SBA-backed finance, bank credit, business cards, vendor terms, receivables finance, revenue-based finance, customer pre-funding, government/commercial contracts, purchase-order finance, equity, crowdfunding, tax incentives and in-kind support.

Human-resource search maps housing, food, utilities, healthcare, disability, veterans, education, employment, childcare, seniors, legal aid, emergencies, small business, nonprofits, agriculture, inventors, credit, transportation and disaster needs to existing civic source lanes.

## Matching and costs

A fit score is a transparent heuristic, not approval probability, credit decision, eligibility determination, award or underwriting. Only profile fields explicitly listed in consented_fields affect matching. Missing facts remain unknown. Protected traits are not used. Agencies and lenders decide eligibility and approval.

Loan math assumes fixed-rate fully amortizing monthly payments and an upfront fee deducted from proceeds. It excludes late fees, insurance, taxes, variable rates, prepayment penalties and other contract terms. The annualized cost calculation includes the origination fee. Equity dilution uses post-money ownership math, not a valuation opinion.

## API and safety

The funding router requires the host's real AuthenticatedPrincipal dependency. It rejects caller-supplied identity and has no anonymous singleton router. No application, hard inquiry, bid, grant submission, loan acceptance, signature, payment or contract is performed. The user reviews and submits, with action-specific authorization for external actions.

Catalog presence is not a live offer. Recheck source authority, service area, availability, deadlines, eligibility, APR, fees and terms before presenting them as current. Do not collect passwords, MFA codes, SSNs, bank credentials or full credit reports in chat.

## Verification

Run pytest -q tests/test_capital_funding_engine.py tests/test_human_resource_navigator.py. Also run tests/test_civic_opportunity_navigator.py and tests/test_global_civic_coverage_contract.py as adjacent regressions. Exact-head CI and security checks are release evidence; unit tests alone do not establish production readiness.
