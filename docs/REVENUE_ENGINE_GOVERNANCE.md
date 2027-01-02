# DreamCo Autonomous Revenue Engine — Governance Contract

## Scope
The revenue engine covers eight separately measured verticals: Amazon/Alibaba commerce, Shopify, Fiverr/services, real estate, equities/bonds, penny stocks, sports betting research, and day trading. Each opportunity uses a versioned ticket with source receipts, timestamps, cost accounting, evidence hashes, expiry, idempotency, and an explicit execution mode.

## Autonomy boundary
Buddy may research authorized sources, normalize data, calculate economics, rank opportunities, draft listings/proposals, build deliverables in isolation, run tests, backtest, paper trade, monitor, and report. A connector is not live merely because it is catalogued. Prohibited scraping, rate-limit evasion, and access-control bypass are disallowed.

Spending, supplier orders, live store publication, refunds, payout changes, client submissions, contracts, property offers, deposits, live brokerage orders, and real-money wagers are denied by default. portal-gateway must verify a signed, unexpired, unrevoked, one-use approval bound to the exact canonical action hash, account, destination, amount, currency, limits, and ticket. Approval never overrides law, provider terms, account permissions, or risk controls. This change does not implement a live broker connector.

## Day-trading states
1. RESEARCH_ONLY: authorized market-data research and screening.
2. BACKTEST: reproducible historical tests with data provenance, corporate-action handling, fees, spread, slippage, and strict out-of-sample separation.
3. PAPER_TRADE: simulated orders only; no broker endpoint or live order route exists in this paper engine.
4. LIVE_GATED: reserved for a separately reviewed integration; disabled and unsupported here.

Day trading is high risk and can lose capital rapidly. An in-sample backtest is not evidence of live profitability. Require walk-forward and out-of-sample evaluation, realistic costs, liquidity/spread controls, stale-data rejection, drawdown and daily-loss halts, and independent division-evaluator review before even proposing a live integration. The default 1% per-trade risk ceiling and 2% daily realized-loss halt are software guardrails, not guarantees against loss.

## Evidence and accounting
Keep projected, backtested, paper-realized, and live-realized results separate. Record gross proceeds, commissions, fees, spread, slippage, borrow costs, financing, taxes/reserves, and net result separately. Source receipts need timestamps and content hashes. The paper order lifecycle is persisted in SQLite with a SHA-256 event chain. This is tamper-evident, not a substitute for protected backups, access controls, signing, or independent anchoring.

## Release gates
- Unit and adversarial tests pass on the exact PR head.
- CodeQL, secret scanning, dependency review, and repository trust gates pass.
- Market-data adapters are authorized, scoped, rate-limited, and freshness-tested.
- Backtests are reproducible and account for costs, corporate actions, survivorship/look-ahead bias, and untouched holdout periods.
- Paper receipts demonstrate idempotency, risk sizing, daily-loss halts, and P&L reconciliation.
- Approval-service tests prove signature validation, exact-action binding, expiry, revocation, replay rejection, and circuit-breaker precedence.
- Broker integration is a separate reviewed change; this paper engine remains incapable of live execution.
- All 120 model identities remain independent; training status changes only on actual dataset, update, checkpoint-hash, and evaluation evidence.

## Integration boundary
This PR provides a deterministic day-trading risk gate, SQLite paper ledger, tests, and the eight-vertical ticket schema. It does not yet connect the Buddy runtime, 19-repository fleet, 120 training targets, live market-data vendor, scheduler, division-evaluator, sandbox-executor, portal-gateway, or Command Center. Those are distinct integration workstreams and are not claimed complete by this package.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/dreamco_benchmark_v2_engine.py](tools/dreamco_benchmark_v2_engine.py)
- [tools/test_pr_recovery_engine_contract.py](tools/test_pr_recovery_engine_contract.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_benchmark_v2_engine.py](tests/test_dreamco_benchmark_v2_engine.py)
