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
