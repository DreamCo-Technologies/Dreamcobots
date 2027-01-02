# DreamPayments

DreamPayments is Buddy's processor-neutral payment orchestration layer. DreamCo may offer the core software at $0/month while regulated payment-rail, processor, interchange, acquiring, network, banking, payout, chargeback, and compliance costs remain explicit and are never represented as free unless they actually are.

## Product goal

Compete on software capability with Stripe, Square, and bank merchant-processing platforms while differentiating through Buddy AI orchestration, processor routing, statement auditing, dispute assistance, revenue recovery, and unified DreamCo workflows.

## Core principles

- Never store raw CVV in DreamCo databases.
- Prefer tokenized payment-method references from PCI-compliant providers.
- Require merchant configuration and approval for routing and pricing policies.
- Never claim 0% processing unless all underlying payment costs are genuinely covered by a lawful, disclosed model.
- Treat cash discount, dual pricing, convenience fees, and surcharges as distinct programs.
- Require authorization and audit logs for refunds, payout destination changes, dispute submissions, and live routing-policy changes.

## Initial components

- `gateway.py` processor-neutral interface and sandbox adapter.
- `router.py` merchant-controlled routing policy engine.
- `fee_auditor.py` effective-rate and fee analysis.
- `benchmark.py` 30-capability competitive benchmark model.
- `pricing.py` $0/month core software policy.
- `SECURITY.md` live-payment security baseline.

## Buddy workflow

DreamSalesPro -> invoice/payment request -> DreamPayments -> provider adapter -> settlement/reconciliation -> DreamFinance -> DreamData -> Buddy recommendations.

## Public-sector connection

DreamPayments may support authorized government payment collection, invoicing, grant administration, procurement payments, fees, and reconciliation as part of Buddy Public Development. It must not bypass public-finance controls, procurement rules, authorization requirements, or applicable law.

## Go-live rule

Real-money capability requires an approved processor/acquirer/PayFac partner, compliant merchant onboarding, tokenization, secrets management, PCI-scoped architecture, authorization controls, audit logging, monitoring, dispute/refund procedures, and successful sandbox/live certification where applicable.

## Governed merchant sales workflow

The initial sales-packet contract is `contracts/sales-action-packet.schema.json`; runtime validation and digest-bound approval live in `server/sales-processing-policy.ts`.

- `POST /api/sales/packets/preview` requires the owner billing token and stores a pending preview. It does not call a payment provider.
- `POST /api/sales/packets/:packetId/approve-and-send` requires the same owner authentication plus the exact preview digest. The first live adapter currently supports Stripe payment links only.
- `GET /api/sales/ledger` returns owner-authenticated packet and settlement state.
- A signed Stripe webhook can mark a packet settled only when the provider-reported amount and currency match the stored packet. A browser redirect is never settlement evidence.
- Processor fee amounts are merchant-configured estimates with an explicit basis; they are not represented as guaranteed final processor fees.
- Quotes, invoice creation, manual sale recording, refunds, and Square execution remain preview-only / not implemented until their separate adapters, persistence rules, and tests are added.

Run focused contract tests with `npm run test:sales-processing`. Apply the additive migration `migrations/20261130_sales_processing.sql` through the existing migration runner before enabling the API routes.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [server/sales-processing-policy.ts](../server/sales-processing-policy.ts); focused test: [tests/sales-processing-policy.test.ts](../tests/sales-processing-policy.test.ts).
