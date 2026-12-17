# Opportunity Engine

This package is the deterministic evidence gate for Money OS offer cards. It is intentionally separate from source transport and from the existing Node.js source-discovery runtime.

## Contract

- `scout_opportunities(adapters)` accepts explicitly injected read-only adapters exposing `source_id` and `discover()`. It normalizes source-backed signals and never upgrades them beyond `signal`.
- `evaluate_opportunity(card)` returns a copy with a status derived from evidence; caller-provided status and autonomy labels are not trusted.
- A user-facing offer requires a specific buyer and workflow, valid evidence URLs, concrete adapter names, and at least 80% declared adapter coverage. A deterministic 0–100 evidence/fit score is a ranking aid, never a revenue assertion.
- `demand_evidenced` additionally requires documented pain, a positive existing paid-market price anchor with its own evidence URL, a current workaround, a deadline/kill rule, and a zero-build smoke test with measurable clicks, replies, or deposits plus an evidence URL.
- `buyer_committed` requires a verified signed LOI or paid pilot artifact. A casual reply is not a commitment.
- `revenue_verified` requires the paid-customer threshold to be met by distinct, verified, settled payment receipts with provider event IDs. The trusted payment adapter must perform provider signature verification and reconciliation before setting `verified: true`.
- An expired commitment window with fewer than the target number of verified paid customers yields `archived_no_wtp`.

## Run tests

```bash
python -m unittest discover -s tests -p 'test_opportunity_engine.py' -v
```

The module does not send outreach, publish content, execute client work, sign agreements, spend money, create invoices, or initiate payouts. All external actions remain supervised and must be implemented through separately authorized adapters.


## Free-resource zero-trap gate

- `free_resource_scout.py` evaluates provider records and exposes `resolve_official_endpoint` for a bounded read-only HTTP check. The adapter must call that resolver before scoring/display. It checks the provider's official information page, the terms page, and the actual `api_base_url` when present, each with a successful response and final same-domain destination. Records must include those resolution receipts, explicit card/shipping/auto-renewal disclosures, eligibility tags, deadline/status, and freshness timestamps.
- The provider-domain registry is an allowlist, not a self-asserted hostname. The resolver rejects final destinations outside the reviewed provider domain. Shorteners, affiliate redirect parameters, unreviewed domains, stale records (older than seven days), closed cohorts, and records with incomplete disclosures are hidden.
- Eligibility is an exact all-required-tags match. When user eligibility is unknown, the gate returns no personalized results rather than assuming qualification.
- `is_truly_free` is computed, never trusted from source data. Card-required trials, paid auto-renewals, or nonzero shipping are never labelled 100% free. A free trial is a separate category.
- `resource_feed_sections` separates free software/API credits, card-required trials, active non-dilutive grants, and verified $0 samples. A sample is only in the $0 feed if shipping is explicitly zero and the other zero-cost checks pass.
- The resolver independently checks the official information page, actual API endpoint when provided, and terms page. The built-in Money OS worker refreshes the reviewed registry daily under a PostgreSQL lease; a timestamp older than seven days is hidden.

## Travel savings and package economics

- `travel.py` compares at least two quotes only when they share a `comparison_key`, have recent timestamps, direct HTTPS supplier sources, a complete explicit all-in cost breakdown, and sourced current FX conversion where needed. Unknown fees or stale quotes make a quote non-comparable.
- All-in components include base fare, taxes, baggage, seat selection, resort/destination fees, local transit, FX spread, booking fees, and mandatory add-ons. Savings are only the difference between supplied comparable quotes, not guaranteed savings.
- Package economics supports fixed-fee, markup-percent, and commission-percent models, estimates payment fees and net margin, and requires persona, season, supplier links, cancellation policy, and disclosures before a proposal is ready.
- Digital itineraries, affiliate referrals, hosted bookings, and commissioned packages have separate approval gates. Hosted/commissioned bookings require verified licensing, host-agency agreement, seller-of-travel applicability, supplier terms, user approval, and separate payment authorization. Even a passed gate does not execute a booking.
- Live fare feeds, schedule-change monitoring, reprice hooks, visa/entry checks, insurance comparisons, loyalty/points optimization, and booking integrations are not implemented by these deterministic calculation modules. They require authorized provider adapters and jurisdiction-specific verification.

## Verification

Run the three focused suites from the repository root:

```bash
PYTHONPATH=. python -m unittest discover -s tests -p 'test_opportunity_engine.py' -v
PYTHONPATH=. python -m unittest discover -s tests -p 'test_free_resource_scout.py' -v
PYTHONPATH=. python -m unittest discover -s tests -p 'test_travel_savings.py' -v
```


## Earning-role taxonomy

`money_os/config/earning_roles.catalog.json` contains 95 role archetypes spanning employment, contract/gig work, paid AI evaluation, service delivery, creator monetization, digital commerce, grants, and asset businesses. It is a role ontology, not a job board. Each role requires a current source-backed opening before Buddy can call it available; all roles start as `catalogued_not_a_live_opening` and `not_realized`. Research-only roles cannot be converted into execution permissions by a score or recommendation.


## Runtime integration and production controls

- `money_os/backend/src/opportunity-bridge.js` invokes the Python evidence engine as a bounded subprocess from the repository root. The bridge has a timeout, output cap, no shell, and no arbitrary operation execution.
- The Node API exposes authenticated role, role-match, reviewed-resource, opportunity evaluation, travel estimate, and travel proposal endpoints. Discovered opportunity records are tagged with similarity matches to the role ontology; a match is not a live job or qualification. Evaluations are persisted to the configured data volume.
- `MONEY_OS_VERIFIED_ELIGIBILITY_TAGS` is server-side single-tenant configuration. Request callers cannot claim student, nonprofit, startup, or geography eligibility. A multi-user deployment must replace this with identity-bound verified profiles.
- `refresh_free_resources.py` only checks URLs from the reviewed registry. It never infers card, auto-renewal, shipping, or eligibility terms from HTTP status; `terms_reviewed_at` is a separate review timestamp and expires after seven days. The reviewed registry currently contains only the National Weather Service API and Open-Meteo; additional providers must be independently reviewed and added explicitly.
- The Money OS API reads only live-mode, signed Stripe `payment_intent.succeeded` settlement events from the existing DreamPayments Postgres ledger. A restricted read-only Stripe key audits that the exact configured webhook endpoint subscribes to both `payment_intent.succeeded` and `charge.refunded`; unresolved live reconciliation exceptions block readiness. Sales packets carry an optional `opportunityId`; the Stripe webhook copies that ID into immutable evidence. Refund webhook records are reconciled using the cumulative refunded amount per packet so refunded customers do not count as paid demand.
- A sale preview is forwarded to the existing owner-authenticated DreamPayments preview endpoint. It creates only a pending preview; payment-link creation still requires the existing digest-bound owner approval. Money OS does not create a payment link, charge a customer, issue refunds, or alter payout destinations.
- Configure Stripe webhook subscriptions for `payment_intent.succeeded` and `charge.refunded` (plus existing checkout/invoice events) and apply both `migrations/20261130_sales_processing.sql` and `migrations/20261217_sales_action_reconciliation_exceptions.sql`. Sandbox events are deliberately excluded from realized revenue.
- Production `/ready` fails closed unless auth, a persistent writable volume, the worker lease, approved discovery sources, a verified eligibility profile, Python bridge, Buddy session proxy, DreamPayments ledger and live webhook configuration, and at least one currently verified commercially usable $0 resource are available. Duffel flight search is a separate fare-only integration; hotels, transfers, insurance, loyalty, all-in repricing, and hosted-booking legal checks remain blockers.

### API routes

- `GET /health`: liveness only.
- `GET /ready`: production readiness and blocker report.
- `GET /api/opportunities`, `GET /api/opportunities/evaluated`: discovered and evidence-evaluated records.
- `GET /api/roles`: 95-role earning-role taxonomy; not a job board.
- `POST /api/roles/match`: match a description to role archetypes; not a job/eligibility decision.
- `GET /api/resources`: currently reviewed resource feed filtered by server-configured eligibility.
- `POST /api/run`: run authorized discovery and resource refresh.
- `POST /api/opportunities/evaluate`: evidence evaluation and persistence. The public bridge strips all caller-supplied demand/commitment/payment proof, so it cannot promote beyond `signal` until independent proof adapters are connected.
- `POST /api/opportunities/:ideaId/sales-preview`: create a pending, owner-reviewable DreamPayments sales packet. A `signal` requires explicit `operator_confirmation: "preview_only"`; this is not a demand or revenue claim.
- `POST /api/travel/flights/search`: live Duffel flight offers with expiry, operating-carrier names, baggage allowance and separately priced available services. Search only; no booking.
- `GET /api/travel/flights/offers/:offerId/refresh`: re-fetch current offer and optional services before a traveler decides; no booking.
- `POST /api/travel/compare`: compare caller-supplied estimates; Duffel fare-only offers are not eligible for all-in comparison until baggage, seat, payment, transfer, hotel, and other trip costs are priced.
- `POST /api/travel/proposals`: calculate a draft package; never books or charges.

### Production environment

See `money_os/backend/.env.example` and `money_os/deployment.env.example`. The Buddy dashboard is served at `/money-os` through the OAuth owner-email allowlist and same-origin server proxy. Never commit secrets or expose the internal bearer token in browser code. Production requires `MONEY_OS_API_TOKEN`, a persistent volume, `MONEY_OS_WORKER_ENABLED=true`, `DATABASE_URL`, approved source credentials, and the DreamPayments owner billing token/base URL for sale previews. Do not mark the service production-ready while `/ready` reports blockers.
