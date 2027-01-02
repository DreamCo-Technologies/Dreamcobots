# Authorized Watchtower Source Ingestion

## Purpose
This module is the controlled boundary between curated civic source definitions and the opportunity evidence ledger. It is intentionally adapter-driven: the host application supplies a source-specific adapter, and the user must explicitly authorize that source before its adapter runs.

## Lifecycle
1. A source is present in the curated catalog.
2. A provider adapter is implemented and independently tested.
3. The user selects and explicitly authorizes that exact source.
4. The adapter returns records; the ingestor validates bounded fields and evidence URLs against the catalog domain.
5. The normalized observation is written to the lane-specific SQLite ledger with source ID, source URL, evidence URL, check time, and a canonical SHA-256 observation receipt.
6. Repeated observations with the same source ID, external ID, evidence URL, and title are deduplicated across checks. Adapter failures are isolated and reported without exposing exception details.\n7. Downstream Hustle Router evaluation still decides whether evidence is sufficient. Ingestion never means the business, program, eligibility, customer demand, or earnings are verified.

## Security boundaries
- Catalog membership is not connection, consent, or authorization.
- This module performs no network requests. It cannot be used as an arbitrary URL fetcher or SSRF proxy.
- Each adapter must be reviewed for source terms, rate limits, authentication, pagination, freshness, and data minimization.
- Credentials must remain in a secret manager and never enter source catalogs or observation payloads.
- Observations from authoritative sites are not automatically marked source-verified; the flag remains false pending source-specific verification.
- The adapter cannot trigger purchases, bids, applications, outreach, publishing, payments, or robot actions.

## Current status
The module and offline contract tests are implemented. The curated civic catalog has no production adapters registered by this PR. Live government, 211, workforce, grant, and local business ingestion remains unconnected until each source adapter is implemented and authorized.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/knowledge/authorized_web_ingestion.py](buddy/knowledge/authorized_web_ingestion.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_authorized_web_ingestion.py](tests/test_authorized_web_ingestion.py)
