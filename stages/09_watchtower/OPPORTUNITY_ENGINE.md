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
