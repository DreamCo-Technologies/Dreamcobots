# Buddy Hustler & R&D Discovery

## Mission

Buddy has two separate operating modes:

1. **Autonomous Revenue Engines** discover and validate commercial opportunities, then stage micro-SaaS, commerce, content and sales assets for owner review.
2. **R&D & Invention Pipelines** organize literature, identify research gaps, structure hypotheses, prepare simulation plans and stage prior-art reviews.

The term autonomous describes research, planning and sandbox preparation. It does not grant autonomous access to capital, customer accounts, legal filing systems, production storefronts, clinical workflows or physical laboratories.

## Canonical integration

The existing `stages/09_watchtower/hustle_router.py` remains the revenue-plan authority, and `stages/09_watchtower/opportunity_engine.py` remains the shared SQLite evidence store. Existing Watchtower lanes are reused: `hustles` for micro-SaaS, B2B and content opportunities; `shopping` for product/price-gap research; and `inventor_support` for scientific and invention research. The specialist dispatcher is a bounded extension point, not a second scheduler. The Watchtower scheduler hook is still pending and no scheduled polling is enabled.

## Components

- `config/buddy_hustler_curriculum.json`: five curriculum modules, source status, agent roles and non-negotiable policies.
- `buddy/hustler_rnd/collectors.py`: explicit, read-only PubMed E-utilities (search and bounded abstract fetch), NCBI Gene, ChEMBL molecule/assay and YouTube Data API search adapters.
- `buddy/hustler_rnd/agents.py`: Scout, Builder, R&D Synthesizer and Risk/Compliance Gatekeeper.
- `buddy/hustler_rnd/risk_gate.py`: one-action/one-digest approval checks. The default approval verifier rejects all approvals until a trusted host verifier is injected.
- `stages/09_watchtower/opportunity_engine.py`: the canonical SQLite opportunity evidence ledger; no second ledger is introduced.
- `buddy/hustler_rnd/llm_client.py`: reuses existing DreamCo OpenAI and Anthropic adapters and loopback-only Ollama; no API keys are stored in source.
- `buddy/hustler_rnd/dispatcher.py`: async specialist-agent dispatcher that delegates revenue plans to `stages/09_watchtower/hustle_router.py` and records them in the existing Watchtower ledger. It is not a second scheduler or orchestrator.

## Source boundaries

PubMed E-utilities requires `NCBI_EMAIL`; an NCBI API key is optional. ChEMBL is queried through its public JSON web service. YouTube search requires `YOUTUBE_API_KEY`; the collector enforces a persistent UTC-day request budget (`YOUTUBE_SEARCH_DAILY_BUDGET`, default 50, maximum 100) stored in `YOUTUBE_QUOTA_DB` (default `.dreamco/hustler-rnd/youtube_quota.sqlite3`). Each collector is explicit-call only, requires a trusted host-injected per-source authorization callback, and enforces bounded query/result sizes. Revenue and R&D dispatch also require a separate host-injected `rights_verifier`; LLM synthesis requires a host-injected `finding_authorizer`. All three default to deny. Returned records remain `REVIEW_REQUIRED` and are never automatically eligible for model training.

Other sources in the curriculum remain metadata contracts until their official APIs, terms, credentials, quota policies and retention requirements are individually verified. The system does not scrape websites, bypass rate limits, or assume unofficial Google Trends or social-network endpoints.

## Approval and scientific integrity

- Brokerage trades, bank transfers, purchases, paid APIs, storefront publication, outbound customer messages, legal/patent filings, clinical actions, lab actions, external account writes and dataset training require a trusted, scoped, expiring approval.
- The gatekeeper blocks autonomous diagnosis and prescription.
- A generated research hypothesis is not a validated treatment, cure, binding result, biomarker, invention or patentability opinion. LLM research synthesis requires a host-injected finding authorizer and public data classification.
- Biomedical and materials hypotheses require literature replication, appropriate expert review, computational simulation and, where applicable, institutional and wet-lab validation.
- Patent drafts and prior-art analyses are research artifacts only; qualified counsel must review them before any filing.
- Revenue estimates are hypotheses until measured sales, refunds, costs, CAC, retention and cash receipts are reconciled.

## Dispatch a local batch

From the repository root, provide a JSON array of opportunity records. The CLI only stages records in the canonical Watchtower ledger; it does not poll sources or perform external writes. Because the CLI does not install host authorization callbacks, its default behavior is to record evidence gaps rather than approve commercial or scientific reuse.

```bash
python -m buddy.hustler_rnd.main_orchestrator --mode autonomous_revenue --input ./opportunities.json
python -m buddy.hustler_rnd.main_orchestrator --mode rnd_invention --input ./research-opportunities.json
```

Use `category: "commerce"` (or `ecommerce`, `shopping`, `product_arbitrage`) to route a revenue opportunity into the Watchtower `shopping` lane. Other revenue categories use the existing `hustles` router. R&D records use `inventor_support`.

## Run tests

```bash
python -m unittest discover -s tests -p 'test_buddy_hustler_*.py' -v
```

No source polling, provider calls, storefront writes, outreach, purchases, trades, filings, lab actions or training jobs are started by importing the package or running its unit tests. The CLI consumes a user-supplied local JSON batch and stages records in the canonical Watchtower SQLite evidence ledger. The existing Watchtower scheduler hook remains the only intended scheduling integration point; it is not yet wired to invoke these specialist agents.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/hustler_rnd/collectors.py](../buddy/hustler_rnd/collectors.py); focused test: [tests/test_buddy_hustler_collectors.py](../tests/test_buddy_hustler_collectors.py).
