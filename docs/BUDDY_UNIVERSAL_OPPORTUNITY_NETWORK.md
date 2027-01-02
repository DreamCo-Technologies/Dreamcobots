# Buddy Universal Opportunity Network

The network unifies government and municipal surplus auctions, vehicle/equipment auctions, estate and business liquidations, procurement, Meetup-style communities, event discovery, trade shows, expos, conferences, conventions, convention-center calendars, festivals, workshops, professional association events and online/hybrid events.

## Implemented local runtime
The first implementation slice provides a provider-neutral opportunity model, strict HTTPS and timestamp validation, deterministic identities, duplicate-aware SQLite persistence, offline search/filtering, explainable ranking, a 50-state coverage matrix, and import adapters for authorized JSON and iCalendar feeds. The parsers make no network requests and retain feed provenance.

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
The local SQLite catalog supports search, filtering and saved records without network access. JSON and iCalendar import adapters parse already-downloaded, authorized feeds offline. Live discovery, current bids, event changes and external registrations require connectivity. Approved adapters synchronize records into the same local catalog.

## Google boundary
Google Custom Search remains an optional, sunset-sensitive discovery provider. Google results remain discovery-only; the original publisher and reuse rights must be reviewed independently. The optional Vertex AI Search adapter queries only an owner-configured data store/corpus; it is not general web search and requires a short-lived Google Cloud access token. Provider quota, deprecation and health must be visible rather than hidden by fabricated results.

## Commands
    python tools/buddy_opportunity_catalog.py coverage
    python tools/buddy_opportunity_catalog.py --db ./buddy-opportunities.sqlite3 search --state WI --kind auction

## Evidence
Source code and deterministic tests establish implementation. Production verification additionally requires actual authorized source integrations, deployment, monitoring and failure/recovery tests.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/validate_buddy_universal_opportunity_contract.py](tools/validate_buddy_universal_opportunity_contract.py)
- [tools/buddy_opportunity_catalog.py](tools/buddy_opportunity_catalog.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_opportunity_catalog.py](tests/test_buddy_opportunity_catalog.py)
