# Industry parity with DreamRealEstate

DreamRealEstate is the benchmark. Every industry in `buddy/industries/specs.py` is scored against `config/industry-parity-checklist.json`. The machine-readable result is `config/industry-parity-scorecard.json`.

## Checklist

The required pieces are the bot catalog, fleet pack, capability tests, curriculum, markdown profiles, industry capabilities, source register, offline analyzer, signal normalizer, digest, review workflow, docs, Pages workspace, tests, nav/sitemap discovery, truth flags, and funding coverage for federal grants, state grants, foundation grants, SBA loans, industry loans, SAM.gov contracts, private RFPs, and the funding workspace.

Division Superbot manifests stay optional because the official generator owns that set.

## Funding rules

- Link to official sources. Do not copy restricted directory data.
- Do not invent program names, amounts, or deadlines.
- Foundation opportunities and private RFPs stay unverified until a public source is recorded.
- SAM.gov API keys stay with the user. None are committed.

## Commands

```bash
python3 tools/generate_industry_parity.py --write
python3 tools/check_industry_parity.py --write
python3 -m pytest -q tests/test_industry_parity.py
```

## Remaining gaps

- Government is an owner-added industry and is not in the 55-division fleet catalog.
- Foundation opportunities stay unverified until the foundation's own site is checked.
- Private RFPs stay unverified. There is no national private-RFP API in this pack.
- Industry-specific loan pages are linked only where an official agency page was verified.
- SAM.gov API calls still need a user-owned key.
- No industry is production-ready, claimable, or mastered.

## Truth

A passing score means the repository contains the named artifacts. It does not mean a model is trained, an API is live, or an industry is production-ready.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/industries/specs.py](../buddy/industries/specs.py); focused test: [tests/test_industries_engine_funding_specs.py](../tests/test_industries_engine_funding_specs.py).
