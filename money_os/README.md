# DreamCo Money OS

A revenue-opportunity discovery layer for DreamCo. It combines deal/price-drop discovery, coupon stacking, receipt analysis, resale/flip analysis, settlement/class-action discovery, grants/contracts, lead generation, jobs/gigs, creator research and revenue tracking.

## Safety and accuracy
- No fabricated live deals, payouts, lawsuits, prices, or earnings are bundled.
- External sources must be connected through approved APIs, feeds, affiliate programs, or compliant browser integrations.
- Receipt and settlement submissions require user confirmation unless a source explicitly provides an authorized API and permits automation.
- Profit is an estimate until price, fees, inventory, eligibility, and payout are verified.
- Never store payment credentials, claim passwords, or secrets in Git.

## Components
- \`backend/\` — Node.js opportunity engine and REST API.
- \`config/bot_registry.json\` — revenue lanes for existing DreamCo bots.
- \`config/opportunity_sources.runtime.json\` — disabled-by-default authorized source adapters.
- \`config/monetization_matrix.json\` — revenue recognition requirements.
- \`docs/REVENUE_CAPABILITY_RESEARCH.md\` — Corey/Odetta capability inventory and resource sources.
- \`automation/workflows.json\` — scheduler/event contract.
- \`docs/launch.md\` — governance and launch requirements.

## Run locally
\`\`\`bash
cd money_os/backend
npm install
npm test
npm run scan
npm start
\`\`\`

Configure authorized sources in \`money_os/config/opportunity_sources.runtime.json\`. Supported source types are RSS/Atom, mapped JSON, SAM.gov, Grants.gov, USAJOBS and YouTube public channel metadata. Set the documented environment credentials; never commit them. The public Grants.gov source is enabled by default; SAM.gov, USAJOBS, and YouTube remain disabled until credentials, terms, and eligibility rules are configured and reviewed. The YouTube adapter reads public metadata, not transcripts or private account data.

\`POST /api/run\` runs one read-only scan; \`GET /api/opportunities\` returns persisted discoveries. Set \`MONEY_OS_API_TOKEN\` for bearer authentication; production refuses discovery runs without it. A persistent scheduler/worker is still required for recurring scans; this API does not claim to run continuously.

Discovery results are unverified leads, not earnings. No external submission, outreach, publication, spending, investment, contract, or payout is performed.


## Paid work and income-role taxonomy

`money_os/config/earning_roles.catalog.json` is a structured taxonomy of 95 role archetypes across employment, gigs, AI/data work, implementation services, creator monetization, digital products, ecommerce, grants, and asset businesses. These are not live vacancies or income guarantees. Buddy must discover a current employer/program/supplier source before describing an opening as available. The catalog distinguishes application support, supervised service delivery, user-approved publishing, and research-only activity. Capital, property, fleet, wholesale, and other high-risk roles remain research-only until legal, insurance, licensing, and unit-economics checks pass.

## Free-resource and travel modules

The Python opportunity engine now includes a zero-trap free-resource verifier and travel quote/package calculations. See `services/opportunity_engine/README.md` for the exact official-domain, cost, freshness, eligibility, all-in quote, margin, and booking approval contracts. The free-resource registry is refreshed by the built-in worker. Duffel provides live flight fare search and offer refresh when configured; fares are not all-in and there is no hotel/transfer/insurance/loyalty repricing or booking integration.


## Runtime API and governed sales

The Money OS Node service now invokes the Python opportunity engine through a bounded subprocess bridge, persists evaluations on the configured data volume, refreshes only manually reviewed free-resource records, and reads realized sales evidence from DreamPayments' signed Stripe webhook ledger. A sales preview is forwarded to the existing owner-authenticated DreamPayments preview route and remains pending until separately approved. Refund events are netted before a customer counts as a paid commitment.

See `services/opportunity_engine/README.md` for API routes, environment variables, exact trust boundaries, and the production readiness blockers. The reviewed free-resource registry currently includes the National Weather Service API for commercial use with User-Agent/rate-limit disclosures and Open-Meteo only for non-commercial personal use; Buddy excludes the latter from paid client fulfillment. Duffel search-only live flight search is available when configured, but its offers are fare-only and do not include all optional baggage/seat, hotel, transfer, insurance, FX, or card costs. Full travel-package production readiness remains blocked until those additional supplier adapters and complete repricing are implemented.


## Buddy dashboard and secure service proxy

The user-facing Money OS page is served at `/money-os` by the main Buddy application. It uses the existing verified Google/Apple OAuth session and a server-side owner-email allowlist (`MONEY_OS_OWNER_EMAILS`). Browser requests go to same-origin `/api/money-os/*` proxy routes; the internal Money OS bearer token is never sent to the browser. Configure `MONEY_OS_INTERNAL_BASE_URL` and `MONEY_OS_INTERNAL_API_TOKEN` on the main Buddy app, and set `MONEY_OS_BUDDY_PROXY_CONFIGURED=true` on the Money OS service only after verifying the proxy in deployment. The dashboard displays readiness blockers, source-backed opportunities, the verified free-resource feed, the paid-role catalog, and Duffel fare-only flight offers.

## Ranking supplied opportunities
`POST /api/opportunities/rank` takes `{"opportunities": [...]}` (1 to 100 items) with the same API token as the other endpoints. It returns the valid items ranked by score, each with its estimated economics and the registry bot that should handle it, plus the rejected items and the reasons. It stores nothing, contacts nobody and spends nothing.

- Each item needs `id`, `source`, `title` and `category`, and either price details (`price`, `coupon`, `cashback`, `fees`, `shipping`, `resale`) or an expected `netProfit`.
- `confidence` and `freshness` run from 0 to 1, and `effort` from 0 to 10.
- Return on investment counts fees and shipping as money spent. It is `null` when nothing is spent.
- Legal items are rejected unless `eligibilityVerified` is `true`. Losing deals and duplicate ids are rejected.
- Every figure is an estimate based on the caller's numbers, never confirmed revenue.
