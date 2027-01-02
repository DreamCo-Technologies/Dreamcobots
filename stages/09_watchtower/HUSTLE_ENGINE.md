# Buddy Autonomous Hustle & Opportunity Engine

## Purpose
Buddy helps users find legitimate ways to earn income by evaluating evidence, unit economics, permissions, execution requirements, and downside risk. It does not promise income or autonomously transact.

## Four-actor routing
- **AI:** research, synthesis, drafting, coding assistance, data analysis, qualification, and scenario modelling.
- **Software/automation:** deterministic collection from permitted sources, scheduling, CRM updates, report generation, alerts, and deployment after authorization.
- **Robots:** physical inspection, scanning, sorting, handling, and delivery only when the exact hardware is registered and its safety envelope, emergency stop, and operator supervision are verified.
- **Humans:** strategy, client relationships, physical work without verified robots, legal representations, signatures, spending, publication, outreach, and final acceptance.

O*NET task and occupation information may inform task decomposition, but it is a taxonomy/reference—not proof that a task can legally or safely be automated. Each route must be checked against actual software permissions, hardware capabilities, training, licensing, and local law.

## Opportunity families
1. B2B lead research and micro-agency services.
2. Custom internal tools, dashboards, and workflow automation.
3. Public-source research and licensed data products.
4. Original digital media using consented voices/likenesses and properly licensed assets.
5. Deal monitoring and resale analysis, with human inspection and purchase approval.
6. Public procurement, grants, workforce training, benefits, and community support routes from the Civic Opportunity Navigator.
7. Inventor commercialization, prototype validation, licensing, and eligible R&D funding discovery.

## Evidence and unit economics
Each plan retains source URLs, verification flags, assumptions, and timestamped evidence. Revenue is never treated as guaranteed. When enough inputs exist, the router calculates net estimate, net per hour, ROI where startup cost is nonzero, and break-even revenue. Missing inputs remain unknown; Buddy must not invent conversion rates, demand, resale comps, fees, or earnings.

A legitimate status requires source evidence, business identity, customer-demand evidence, rights/permissions, and review of relevant terms/licensing. Missing proof yields `insufficient_evidence`; hard deception, pyramid/Ponzi models, fake reviews, recruitment-dependent compensation, fraud, or guaranteed-return pitches are rejected. A keyword screen is only a first-pass defense, not a fraud verdict.

## Approval and cost controls
- Plans are research and draft artifacts only. Purchases, bids, deposits, payments, contracts, applications, publishing, and prospect outreach remain disabled.
- Human approval is required for every external message, public release, account action, legal commitment, and expenditure.
- Software execution requires user-configured credentials, least privilege, rate limits, and a hard spending cap. Zero cap means local/offline work only.
- Robot execution requires registered hardware, verified safety controls and emergency stop, task-specific limits, and local operator supervision.
- When budget is $0, prefer local compute, open-source tools, free tiers, public resources, and eligible community support before paid services.
- Do not collect passwords, MFA codes, SSNs, EINs, bank credentials, or full credit reports in chat.

## Current implementation boundary
`stages/09_watchtower/hustle_router.py` is a deterministic offline planning library. It does not connect to live lead sources, scrape websites, send messages, use a CRM, publish media, submit bids, or call a Buddy API. It does not register or control robot hardware. The existing Watchtower scanners and civic navigator remain separate evidence inputs until concrete adapters are implemented and verified. A SHA-256 receipt detects payload changes; it does not authenticate a source or replace a digital signature.

Run the focused offline tests:
```bash
python -m unittest discover -s tests -p 'test_buddy_hustle_router.py' -v
```

## Buddy Hustler & R&D specialist extension

The specialized extension lives in `buddy/hustler_rnd/` and adds two modes without replacing this router:

- **Autonomous Revenue Engines:** micro-SaaS, B2B workflow, content and commerce discovery. Revenue plans are delegated to this existing `BuddyHustleRouter`; the extension does not create a second hustle planner.
- **R&D & Invention Pipelines:** source-linked literature synthesis, genomics discovery, TRIZ-inspired invention framing, simulation planning and prior-art query preparation. Hypotheses remain unvalidated until independent computational, expert and (where applicable) wet-lab testing.

The Scout, Builder, R&D Synthesizer and Risk/Compliance Gatekeeper are specialist agents. The async dispatcher records commercial plans in the existing `OpportunityLedger` `hustles` lane and research artifacts in its `inventor_support` lane. The existing Watchtower scheduler and Command Center feed remain the canonical integration points. The scheduler hook is still pending; no continuous polling is implied.

Read-only PubMed E-utilities, NCBI Gene, ChEMBL and YouTube Data API collectors require a trusted host-injected per-source authorization callback. API terms, quota, source provenance and reuse rights remain separate checks. Other named sources are catalog-only until their official APIs and terms are verified.

No bank/brokerage transactions, purchases, customer outreach, storefront publication, patent filings, clinical actions, lab operations or dataset training are enabled. A local product-page draft or R&D hypothesis is not a deployed product, revenue result, cure, validated invention or patentability opinion.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)
- [tools/buddy_learning_income_engine.py](tools/buddy_learning_income_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_learning_income_engine.py](tests/test_buddy_learning_income_engine.py)
