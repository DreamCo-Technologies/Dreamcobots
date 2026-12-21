# Buddy Universal Opportunity Network

The network unifies government and municipal surplus auctions, vehicle/equipment auctions, estate and business liquidations, procurement, Meetup-style communities, event discovery, trade shows, expos, conferences, conventions, convention-center calendars, festivals, workshops, professional association events and online/hybrid events.

## Implemented local runtime
The first implementation slice provides a provider-neutral opportunity model, strict HTTPS and timestamp validation, deterministic identities, duplicate-aware SQLite persistence, offline search/filtering, explainable ranking and a 50-state coverage matrix.

## Source and accuracy policy
- The 50-state matrix is a coverage target, not proof of 50-state live-feed coverage.
- Each connected source must record owner, jurisdiction, access method, terms, allowed purposes, refresh cadence, retrieval time, verification time and provenance.
- Prefer official government and organizer sources, licensed feeds, public RSS/ICS/JSON feeds and authorized APIs.
- Do not bypass CAPTCHAs, authentication, paywalls, access controls, rate limits or terms.
- Search results are discovery metadata, not permission to republish or train on source content.
- Preserve source links, timestamps and provider identifiers.
- Ranking is not a valuation. A verified bargain requires comparable evidence, condition, fees, taxes, title/eligibility, transport and inspection costs.
- Bids, purchases, registrations, payments, publication and outbound messages require explicit authorization.

## Offline contract
The local SQLite catalog supports search, filtering and saved records without network access. Live discovery, current bids, event changes and external registrations require connectivity. Approved adapters synchronize records into the same local catalog.

## Google boundary
Google Search remains an optional discovery provider. Google results remain discovery-only; the original publisher and reuse rights must be reviewed independently. Provider quota, deprecation and health must be visible rather than hidden by fabricated results.

## Commands
    python tools/buddy_opportunity_catalog.py coverage
    python tools/buddy_opportunity_catalog.py --db ./buddy-opportunities.sqlite3 search --state WI --kind auction

## Evidence
Source code and deterministic tests establish implementation. Production verification additionally requires live authorized source integrations, deployment, monitoring and failure/recovery tests.
