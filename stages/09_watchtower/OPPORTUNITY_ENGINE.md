# Universal Watchtower — Opportunity & Value Engine

This is an additive extension of Stage 09, not a second scheduler or orchestrator. The scanner modules and SQLite evidence store are implemented as offline components; the existing Watchtower scheduler hook has not yet been wired to invoke them, and no cron execution is enabled by this PR.

## Ownership and isolation

- Shopping: DreamDiscovery primary, DreamFinance collaborator.
- Sports odds analysis: DreamDiscovery primary, DreamFinance collaborator.
- DreamTrade remains responsible for trading research and separately authorized execution.
- The lanes have separate schemas, validation, policies and risk controls.
- SQLite receipts are lane-tagged. Bankroll, authorization and loss state are not shared.
- Use one SQLite database file per customer-owned Buddy instance. A shared multi-tenant database mode and tenant-level row isolation are not implemented in this offline slice.

## Shopping lane

The shopping scanner normalizes supported mass, volume, count and digital-storage units. It compares current prices with at least three prior observations on three distinct calendar days from the same retailer, item key, currency and base unit in a rolling 90-day window. The median is the discount reference so a single short-lived high-price observation cannot dominate the baseline; the mean is retained for transparency. Insufficient history cannot produce a verified deal.

Ingestion must use official retailer APIs, public RSS feeds or user-submitted exports. No login scraping, CAPTCHA bypass, unauthorized account access or automated checkout is supported. Cart ranking accepts supplied totals or estimates subtotal less only explicitly verified coupon/loyalty discounts plus fulfillment fees. Free-delivery thresholds are applied only when supplied. Unknown tax inclusion, coupon eligibility or inventory remains visible as an unverified assumption; no purchase is submitted.

## Sports odds lane

The odds scanner converts American odds, removes vig from a supplied two-way or multi-outcome market, and calculates expected value against timestamped sharp-market inputs. It rejects stale/future/naive timestamps, unknown or prohibited jurisdictions, inactive responsible-gaming controls, missing daily-loss or last-wager telemetry, breached limits, active cooldowns and RNG casino games.

Fractional Kelly is exposed only as a capped analytical ceiling, not a bet instruction. Arbitrage stake fractions are theoretical payout-balancing math, not executable instructions; line movement, void rules, limits, commissions and settlement differences can erase the apparent edge. No sportsbook account integration, bet slip, wager submission, deposit or withdrawal exists. Human review is always required and wagering_enabled is always false.

## Command Center snapshot

A local read-only JSON snapshot can be exported with:

    python -m stages.09_watchtower.opportunity_feed --db artifacts/telemetry/watchtower_opportunities.db --output command-center/data/opportunities.json

The existing Dreamcobots Pages fallback has an Opportunities tab that reads this file when it exists. It is a generated static snapshot, not a live feed or the authenticated DreamCo-Command-Center application. Do not publish private customer data in a public Pages artifact. No snapshot is committed by this PR.

## Evidence

Receipts use canonical JSON and SHA-256. A hash detects changes but does not authenticate a provider, prove a source truthful or constitute a digital signature.

A focused GitHub Actions contract workflow runs the offline shopping/odds tests, existing Watchtower regression tests, Python compilation, JSON validation and Command Center JavaScript syntax validation.

## Local tests

Run:
    python -m unittest discover -s tests -p 'test_opportunity_watchtower.py' -v
    python -m unittest discover -s tests -p 'test_watchtower_engine.py' -v

Tests use temporary SQLite databases and synthetic fixtures. They do not call retailers, sportsbooks, payment providers or live feeds.

## Not implemented or verified

- Live retailer and grocery adapters.
- Live odds-aggregator adapter or API credentials.
- Current authoritative jurisdiction resolver; the present bool gate requires an upstream verified result but does not itself establish legal eligibility.
- Account-level responsible-gaming integrations; the present gate requires upstream confirmation but does not itself establish account controls.
- Scheduled workflow and CI result.
- Authenticated Command Center alert endpoint/UI.
- Multi-store tax, fee, inventory and coupon eligibility verification.

These are explicit gaps, not production capability claims.

## User-selected provider architecture

Buddy is not tied to a single retailer, RSS publisher, sportsbook or odds aggregator. The provider catalog at `config/watchtower/opportunity-providers.json` is a provider-neutral template: a user may select multiple providers per lane, including combinations of official APIs, public RSS, public JSON feeds, user imports and custom adapters. Selection is per user and per lane; there is no implicit fallback to a source the user did not select.

The shared adapter contract requires `fetch`, `normalize`, `health_check` and `provenance`. Each provider is independently configured, authorized, health-checked and sandbox-verified. One provider failing must not silently suppress or corrupt another provider's results. Unsupported providers can be added through the custom-adapter contract rather than forcing a single-vendor integration.

**Important implementation boundary:** this PR adds the catalog, validation and selection contract, not live adapters for every provider on the internet. A provider is not considered connected merely because it appears in the catalog or a user selects it. Each concrete adapter needs implementation, provider terms/licensing review, credential references in a secret manager, explicit per-provider authorization, contract tests, sandbox verification and production evidence. Credentials themselves must never be stored in catalog JSON. No automatic purchasing or wagering is introduced.


## Side-hustle and earning-opportunity lane

The `hustles` lane evaluates user-selected opportunity sources and user-supplied listings. It calculates estimated net earnings and hourly earnings only when gross earnings, required hours, other costs and platform fees are supplied as valid numbers. It flags upfront payments, recruitment-dependent compensation, guaranteed-income claims, pressure tactics, unverified payout evidence or business identity, missing required licensing and undisclosed material terms. A high-risk flag is a conservative triage signal, not a legal finding or proof of fraud. Missing evidence remains unverified; Buddy must not turn marketing claims into expected income.

Buddy should surface lawful, practical options such as local gigs, freelance work, resale, tutoring, task work, creator services and small service businesses when supported by selected sources. It should compare startup costs, time, skills, location/eligibility, payment timing, fees, taxes and licensing where evidence is available. No job application, referral, purchase, deposit, payment or business registration is automated.

## Free resources and no-cost offers lane

The `free_resources` lane covers genuinely free goods, samples, public benefits, education, community programs, events, trials and digital resources. It exposes item price, shipping, handling, required membership, card requirement, auto-renewal, personal-data exchange, eligibility and expiration. An offer is only described as free based on supplied cost inputs; missing terms or eligibility are disclosed. A $0 item with shipping, a paid membership, card requirement or auto-renewing trial must not be marketed as unconditionally free.

## Provider selection and trust

The provider catalog supports multiple user-selected sources independently for all eleven lanes: shopping, sports EV analysis, hustles, free resources, public benefits, community support, workforce, government contracts, grants and funding, credit education and inventor support. Provider selection is not consent, connection or authorization. Each concrete adapter still requires implementation, licensing/terms review, explicit authorization, contract tests, sandbox verification and production evidence. No source is silently substituted when a selected provider fails. Scam-risk flags are not a substitute for legal review or independent verification.


## Public benefits, 211-style support, workforce and entrepreneurship

The civic navigator adds seven lanes: `public_benefits`, `community_support`, `workforce`, `government_contracts`, `grants_and_funding`, `credit` and `inventor_support`. It starts with curated federal sources plus Wisconsin ACCESS, Wisconsin WIOA and Wisconsin eSupplier. The source catalog is a starting directory, not an exhaustive index.

The navigator builds user-controlled checklists for federal entity registration and grant registration. It explains that SAM.gov entity registration is free, distinguishes a UEI from an active registration, and directs users to APEX Accelerators for contracting assistance. It keeps federal grants separate from contracts and ordinary business loans. A grant notice controls who may apply; most federal grants are not direct personal cash. SBA's own guidance says it does not provide ordinary grants to start or expand a small business, while certain R&D, export and intermediary programs have narrower eligibility.

The benefits and community-support lanes combine USA.gov benefit discovery with 211 local referrals and state/tribal/county program sources. The workforce lane includes American Job Centers and WIOA training routes. The funding lane classifies grants, loans, microloans, loan guarantees, procurement revenue, subcontracting, tax incentives, investment, crowdfunding, prizes, and in-kind support separately.

The credit lane creates an educational action sequence: obtain official reports, inspect for genuine errors, dispute inaccuracies with evidence, maintain realistic payment habits, understand balances and avoid credit-repair scams. It does not promise a score or recommend false disputes. The inventor lane adds patent pro bono and SBIR/STTR discovery, protects unpublished details, and routes legal decisions to qualified IP counsel.

Buddy can prepare a document checklist, opportunity comparison, business capability statement, grant narrative outline, contract bid/no-bid checklist, lender questions, and inventor commercialization roadmap. It must not submit an application, sign a representation, create an account, accept debt, file a patent or bid on a contract without the user's explicit review and approval. Never collect passwords, MFA codes, SSNs, EINs, bank credentials or full credit reports in chat.


## Public-service and funding coverage

The civic source catalog is a curated starter set, not an exhaustive claim. Buddy uses USA.gov's Benefit Finder and state social-services directory, 211 local referral routes, American Job Centers/CareerOneStop and WIOA guidance, SAM.gov and APEX contracting support, Grants.gov, SBA, Treasury CDFI Fund, USDA Rural Development and Wisconsin Economic Development Corporation funding/counseling, CFPB/AnnualCreditReport credit education, USPTO inventor resources and SBIR/STTR. Wisconsin examples include ACCESS benefits, WIOA training, eSupplier and VendorNet.

The read-only feed includes ten guided playbooks: federal benefit discovery, federal contracting registration, federal grant registration, credit improvement, Wisconsin benefit access, 211 community referrals, American Job Center/WIOA support, Wisconsin vendor registration, business launch foundations and inventor commercialization. Funding strategy candidates are unranked and conditional on user-supplied business needs; no eligibility or approval is determined.

## Buddy Hustler & R&D specialist extension

The specialist agent package at `buddy/hustler_rnd/` extends the existing Watchtower lanes and does not add a second scheduler, orchestrator, or evidence ledger:

- Revenue plans delegate to `stages/09_watchtower/hustle_router.py` and are recorded in the existing `hustles` lane.
- Commerce and price-gap discovery reuse the existing `shopping` lane.
- Biomedical, genomics, TRIZ and prior-art research records reuse the existing `inventor_support` lane.
- The shared SQLite store remains `stages/09_watchtower/opportunity_engine.py`; the existing Command Center snapshot remains `opportunity_feed.py`.

The extension supplies Scout, Builder, R&D Synthesizer and Risk/Compliance Gatekeeper agents, read-only PubMed/NCBI Gene/ChEMBL/YouTube collectors, structured LLM synthesis through existing approved provider adapters, and TRIZ-inspired query preparation. Live source calls require trusted per-source authorization. The Watchtower scheduler hook is still pending and scheduled execution remains disabled.

Capital movement, brokerage execution, purchases, paid calls, outbound messages, storefront writes, legal filings, clinical/lab actions and training remain approval-gated or disabled. Scientific hypotheses, prior-art searches and revenue projections are not verified outcomes.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/validate_buddy_universal_opportunity_contract.py](tools/validate_buddy_universal_opportunity_contract.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
