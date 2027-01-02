# Universal Watchtower — Stage 09

The Watchtower is a policy-first monitoring pipeline. It separates collection,
normalization, matching, scoring, deduplication, and alert persistence.

## Current implementation boundary

- JSON rule catalog with strict validation.
- Provider-neutral normalized observations.
- Deterministic keyword/price/currency filters and scoring.
- Fingerprint-based duplicate suppression.
- Atomic JSON state and alert output.
- Optional public HTTPS JSON-feed adapter with strict SSRF protections,
  response-size limits, timeouts, content-type checks, and redirects disabled.

This first slice does **not** scrape authenticated websites, bypass CAPTCHAs,
access sportsbook accounts, execute trades, bid at auctions, or send external
notifications. Those require separately reviewed provider adapters, user
credentials stored in a secret manager, explicit permissions, and live tests.

## Rule example

\`\`\`json
[
  {
    "rule_id": "grocery-deals",
    "name": "Grocery public feed",
    "adapter": "json_feed",
    "target": "https://example.org/public/deals.json",
    "enabled": true,
    "interval_seconds": 900,
    "min_score": 50,
    "include_any": ["eggs", "milk", "chicken"],
    "exclude": ["expired"],
    "max_price": 8.0,
    "currency": "USD",
    "cooldown_seconds": 3600,
    "max_items": 100
  }
]
\`\`\`

Targets must be public HTTPS endpoints. Private IPs, local hosts, non-standard
ports, redirects, credentials embedded in URLs, and oversized responses are
rejected.

## CLI

Validate a catalog:

\`\`\`bash
python -m stages.09_watchtower.cli validate --rules config/watchtower/rules.json
\`\`\`

Evaluate fixture observations:

\`\`\`bash
python -m stages.09_watchtower.cli evaluate \\
  --rules config/watchtower/rules.json \\
  --observations config/watchtower/observations.example.json \\
  --state .dreamco/watchtower-state.json \\
  --output reports/watchtower-alerts.json
\`\`\`

Use a scheduler or a separately permissioned job runner to invoke collection.
Do not put API keys in rule files or fixture JSON.


## Opportunity & Value Engine

The additive shopping, sports-odds, side-hustle and free-resource lanes are documented in `OPPORTUNITY_ENGINE.md` and registered in `config/watchtower/opportunity-engine.json`. They add a lane-tagged SQLite evidence ledger inside this stage and are designed for a future hook into the existing scheduler; that hook and cron execution are not yet wired. They do not add another orchestrator. Shopping checkout, sportsbook wager placement, job applications, payments and freebie redemption are disabled. Provider connections and the authenticated Command Center integration are not verified. The existing static Pages fallback has a read-only snapshot tab; export with the opportunity_feed CLI and do not publish private customer data. Run the offline contracts with `python -m unittest discover -s tests -p 'test_opportunity_watchtower.py' -v`, `python -m unittest discover -s tests -p 'test_hustle_freebie_watchtower.py' -v` and `python -m unittest discover -s tests -p 'test_civic_opportunity_navigator.py' -v`.


## Civic, public-benefit, workforce, funding and inventor navigation

The civic navigator adds source-backed paths for public benefits, local 211 referrals, American Job Centers/WIOA training, government contracting, grants and loans, credit education, and inventor commercialization. Curated sources are in `config/watchtower/civic-opportunity-sources.json`; behavioral limits are in `config/watchtower/civic-opportunity-policy.json`.

The navigator generates checklists and structured next steps; it does not log in, apply, register an entity, submit a bid, dispute credit, or accept a loan for a user. A user must review and submit every application. Buddy must never collect passwords, MFA codes, Social Security numbers, EINs, bank credentials or full credit reports in chat. Use secure, user-controlled document storage and redact data in conversations.

Funding must be classified accurately: benefits, training assistance, grants, loans, guarantees, procurement contracts, subcontracts, tax credits, investments, crowdfunding, prizes and in-kind support are not interchangeable. Most federal grants are not direct personal cash; every notice controls applicant eligibility. SBA states it does not provide ordinary grants to start or expand a small business; specific R&D, export and intermediary programs have their own criteria.

Credit guidance is limited to lawful education and genuine report-error disputes. Never recommend disputing accurate information, identity manipulation, CPNs, tradelines-for-sale or guaranteed score repair. No score outcome or timeline is promised. Credit-card matching compares issuer APRs, fees, promotional terms, rewards restrictions and repayment costs using only consented facts. CFPB agreement and semiannual terms-survey datasets are disclosure context, not live personalized offers. No hard inquiry, card application or acceptance without separate informed approval.

Inventor workflows protect unpublished invention details, identify appropriate patent and trademark resources, investigate SBIR/STTR and commercialization support, and refer legal decisions to qualified patent counsel. Do not encourage public disclosure before an inventor has considered IP protection with counsel.

The source list is a curated starting catalog, not a claim that every federal, state, tribal, county, municipal or private program is indexed. Buddy must refresh deadlines, eligibility, local availability and source status before presenting an opportunity as current.


## Consent-aware opportunity matching and 211 coverage

`government_opportunity_matcher.py` ranks supplied, source-backed opportunities using only profile fields the user explicitly consented to use. Known applicant-type, jurisdiction and stated eligibility conflicts are surfaced as blockers; missing consent or facts remain unknown. Scores are fit indicators, not probabilities or eligibility decisions. Source freshness is reported separately. The matcher does not submit applications, perform credit inquiries, or guarantee awards.

`211_coverage_registry.py` validates local operator records and reports coverage only for explicitly catalogued counties and requested service categories. Every coverage area needs a verification source and a dated status. Stale, partial or missing records are not counted as verified coverage. No county, statewide or nationwide completeness claim is inferred.

The registry file is `config/watchtower/211-coverage-registry.json`. Its first verified state map assigns all 72 Wisconsin counties to the seven regional/collaborative centers explicitly listed by the official [211 Wisconsin locations directory](https://211wisconsin.communityos.org/locations). County-to-operator routing is mapped; per-county service-category coverage is intentionally left empty until independently verified. Do not treat county coverage as proof that every service category or ZIP code has a provider.

A local-first read-only API is exposed through `buddy_os/server/civic_navigator_api.py`:
- `GET /api/civic/coverage/{state_code}/{county_name}` returns explicit county coverage, source freshness and public contact details.
- `GET /api/civic/211/{state_code}/{county_name}/checklist` builds a county-specific referral checklist and returns not-found when the county is not explicitly catalogued.
- `GET /api/civic/jurisdiction/{jurisdiction_id}/checklist?lane={lane}` builds a checklist only from sources assigned to that exact jurisdiction and lane.
- `GET /api/civic/hierarchy/checklist?jurisdiction_ids=...&lane={lane}` combines only the exact local-to-global jurisdiction IDs supplied by the caller and reports uncovered levels.
- `GET /api/civic/portal` serves the read-only Buddy Civic Navigator page.

These endpoints read curated repository catalogs only. They do not store personal profiles, contact agencies, authenticate to external portals, submit forms, make payments, or perform credit inquiries.


## Global jurisdiction discovery seed

`global_jurisdiction_seed.py` fetches the fixed official UN Statistics Division M49 overview page over bounded HTTPS, refuses redirects and non-HTML/external-host responses, parses the country-or-area table, and normalizes stable M49/ISO discovery records. It preserves country-or-area names and statistical region fields, but keeps row kind unclassified unless the source explicitly provides that classification. It never infers sovereignty, recognition, government portals, legal authority, program eligibility or service coverage. Population of the current full M49 table and country-by-country official portal discovery remain separate implementation steps.

## Buddy Hustler & R&D extension

The optional specialist-agent extension is in `buddy/hustler_rnd/`. It reuses the canonical Stage 09 revenue router, shopping/hustle/inventor-support lanes, SQLite `OpportunityLedger`, and read-only Command Center snapshot. It does not add a second scheduler or evidence store.

Read-only source adapters require host-verified per-source authorization and bounded quotas. The scheduler hook remains pending. No revenue, provider connection, clinical result, patentability, live storefront publication, or training run is inferred from a plan or catalog entry.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
