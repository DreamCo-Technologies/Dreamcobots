# Buddy vs Pivex — Competitive Product and Production Plan

**Owner:** DreamCo Technologies  
**Canonical repo:** DreamCo-Technologies/Dreamcobots  
**Status:** Product specification and implementation gates; not a production certification.

## 1. Product intent

Buddy is intended to compete with Pivex as a complete trading-intelligence and prop-evaluation ecosystem, not merely as a Pivex compliance checker.

Two product lines share Buddy OS, Dream Brain, the existing DreamTrade division, and evidence infrastructure:

1. **Buddy Trading Intelligence:** customer-owned market research, strategy development, portfolio analytics, education, backtesting, paper trading, and separately authorized execution through compatible providers where legally permitted.
2. **Buddy Prop Evaluation:** DreamCo-owned simulated trader challenges, transparent scoring, risk monitoring, Academy, performance reviews, and a future separately approved funded/rewards program.

The Pivex Compliance Companion is a narrow supporting feature for customers who manually use Pivex. It is not the product strategy.

## 2. Public Pivex competitive baseline

Based on Pivex public marketing, help, and legal pages reviewed on 2026-12-09:
- Pivex advertises a one-step evaluation with a 10% target, 4% daily loss limit, 6% static maximum loss, minimum five trading days, and a 50% best-day consistency rule.
- It advertises simulated account sizes up to $100,000 and an 80% performance reward split.
- Its markets include forex, commodities, indices, crypto, and stock CFDs.
- Its platform uses Match-Trader with TradingView charts.
- Its public feature set includes an AI assistant, statistics, news calendar, daily loss protection, membership, loyalty rewards, and a trading academy.
- Pivex's published rules prohibit EAs/trading bots and API/webhook automation on its Challenge and funded accounts. Buddy must not route automated trades into Pivex accounts.

Sources:
- https://pivex.com/
- https://pivex.com/features
- https://pivex.com/trading
- https://help.pivex.com/en/support/solutions/articles/156000322627
- https://legal.pivex.com/en/terms

These are dated product observations, not a guarantee that every rule applies to every product, country, add-on, or future account. Recheck official current rules before each compatibility evaluation. Use only public materials for high-level competitive research; do not scrape, reverse-engineer, circumvent access controls, or harvest Pivex platform data.

## 3. Existing DreamCo foundation and honest gap

The repository currently contains:
- `buddy/trading/paper_broker.py`: deterministic local paper broker; `LIVE_TRADING_ENABLED = False`; no network or live broker adapter; long-only by default; local cash/position ledger; fee, slippage, and notional limits.
- `buddy/trading/backtest.py`: deterministic, single-symbol, long/flat backtest with next-bar execution.
- `buddy/trading/momentum.py`: synthetic-universe momentum ranking.
- `tests/test_paper_trading_sandbox.py` and `docs/DREAMTRADE_PAPER_TRADING_SANDBOX.md`.

This is a useful safe foundation, not a commercial multi-asset trading product. The current backtest is not proof of strategy profitability. Synthetic data must never be displayed as live market data.

## 4. Target capability matrix

| Product area | Buddy target | Current evidence/gap |
|---|---|---|
| AI trader copilot | Explainable research, signals, strategy plans, journal, risk context | Not verified as integrated trading product |
| Market workspace | Watchlists, charts, multi-timeframe context, news/macro calendar, alerts | Provider/data licensing and freshness work required |
| Portfolio intelligence | Positions, P&L, fees, exposure, concentration, reconciliation | No verified production multi-provider portfolio |
| Strategy lab | Multi-asset backtests, realistic costs, walk-forward and holdout tests | Current paper broker/backtest is local and single-symbol |
| Risk Guardian | Independent deterministic pre-trade veto and kill switch | Must be implemented and adversarially tested |
| Paper trading | Multi-symbol portfolio simulation and order lifecycle | Existing broker is a minimal local foundation |
| Provider integrations | Read-only first; execution scopes separate | No verified live broker integration claimed |
| Prop evaluation | DreamCo-owned challenge rules, dashboard, immutable ledger, review/appeals | Not implemented as a complete service |
| Academy | Personalized lessons, quizzes, skill assessments, certifications | Needs product integration and evidence |
| Rewards/funding | Future separately approved funded program | Not approved, capitalized, or operationally verified |

## 5. Buddy Trading Intelligence requirements

### AI trader workspace
- Natural-language trading copilot with clear separation of facts, hypotheses, signals, and recommendations.
- Market overview, watchlists, charting, technical/fundamental research, earnings/macro calendar, news context, and alerts.
- Multi-timeframe analysis with source timestamps, stale-data warnings, provenance, and uncertainty.
- Explainable strategy builder and user-owned trading journal.
- Portfolio dashboard with positions, exposure, realized/unrealized P&L, fees, risk, concentration, and reconciliation.
- Behavioral analytics and post-session performance review.
- No guaranteed-return or guaranteed-income claims.

### Strategy laboratory
- Extend existing PaperBroker/backtest code; do not create a second broker simulator.
- Multi-symbol portfolio simulation, cash/margin/exposure accounting, dividends, splits, corporate actions, borrow/funding costs, spreads, commissions, market impact, partial fills, limit/stop orders, and order lifecycle.
- Licensed historical data adapters, quality checks, point-in-time datasets, survivorship-bias controls, corporate-action normalization, and reproducible data snapshots.
- Walk-forward and out-of-sample evaluation, time-series leakage controls, benchmark comparisons, regime analysis, parameter sensitivity, transaction-cost stress, Monte Carlo analysis, and overfit detection.
- Separate training, validation, test, and sealed holdout data; never tune on holdout.
- Report drawdown, volatility, risk-adjusted metrics with limitations, turnover, exposure, expectancy, tail risk, capacity, and confidence intervals.
- Record strategy version, code hash, data snapshot, parameters, environment, seed, fills, and evaluation evidence.

## 6. Independent Risk Guardian

Preserve the previously approved independent deterministic Risk Guardian and initial conservative internal guardrails of 1.5% daily loss and 3% total drawdown. These are platform risk controls, not a promise that losses cannot exceed them.

The guardian must:
- Run immediately before every proposed order and remain independent from the LLM/strategy process.
- Enforce order notional, leverage, margin, position, concentration, correlated exposure, daily loss, total drawdown, open-order count, and order-rate caps.
- Veto stale/invalid prices, market halts/closed markets, price collars, duplicate orders, and unreconciled account state.
- Provide emergency stop, user kill switch, idempotency, reconciliation, fail-closed behavior, and immutable allow/reject evidence.
- Never allow prompts, models, strategy code, or user requests to bypass the policy.
- Version policies and require review for any change.

## 7. Provider connectivity and execution boundary

- Read-only account/holdings access is distinct from trade permissions.
- Provider adapters use capability contracts, scoped OAuth/API permissions, tenant isolation, secret management, rotation, revocation, and terms review.
- Begin with read-only connections and provider sandboxes.
- Live execution is disabled by default and requires separate opt-in, broker permission, legal/jurisdiction review, provider approval, security assessment, risk certification, explicit human approval, rollback, reconciliation, and tested kill switch.
- No custody, pooled customer funds, credential collection in chat, withdrawal automation, or cross-account copy trading.
- No automated orders to Pivex accounts; its published rules require manual trades.

## 8. DreamCo Prop Evaluation

Build an original DreamCo-owned simulated challenge engine; do not copy Pivex branding, code, proprietary content, or platform behavior.

- Configurable one-step and multi-stage challenge templates.
- Targets, daily/overall drawdown, static/trailing limits, consistency, minimum trading days, news windows, allowed instruments, leverage/margin caps, inactivity, and versioned rules.
- Live dashboard, immutable trade ledger, deterministic scoring, reason-coded breaches, review/appeal workflow, and reproducible evidence.
- Trader profiles, learning plans, Academy lessons, quizzes, skill assessments, certificates, and responsible trading prompts.
- Label all simulated balances as notional virtual balances with no cash value.

A funded/rewards product is a separate future release. It requires jurisdiction-specific legal review, contest/evaluation and consumer-protection analysis, tax review, KYC/AML/sanctions processes where applicable, payment operations, eligibility controls, adequate capital, audited payout reserves, dispute handling, and counsel signoff. Never advertise funding, payout speed, reward splits, or guaranteed rewards until funded, legally approved, and operationally verified.

## 9. AI and research advantage

- Benchmark models by task for market-data interpretation, coding, research, strategy explanation, and tool execution.
- Keep numeric calculations, ledger accounting, and risk decisions deterministic and independently tested.
- LLMs can explain and assist but cannot invent prices, bypass risk controls, or authorize orders.
- Detect stale news, hallucinated symbols/prices, look-ahead bias, data leakage, and unsupported performance claims.
- Preserve benchmark suites, model versions, evaluation artifacts, and regression gates.

## 10. Commercial readiness

Before public launch, deliver customer onboarding, jurisdiction eligibility, required disclosures, subscription/pricing and cancellation/refund flows, support, account recovery, privacy/export/deletion, incident response, status page, accessible mobile/web experience, vendor contracts, licensing, insurance assessment, regulatory analysis, and customer support operations.

Separate product tiers clearly:
- Research-only
- Paper trading
- Simulated challenge/evaluation
- Separately authorized broker execution

No financial outcome or trading income guarantees.

## 11. Delivery sequence and production acceptance

1. Inventory current code, APIs, division ownership, tests, CI, providers, data rights, and security controls.
2. Correct and test existing paper broker/backtest before extending.
3. Deliver multi-symbol portfolio simulation and market-data contracts.
4. Deliver strategy validation, benchmark, and evidence pipeline.
5. Deliver Risk Guardian and adversarial bypass/failure tests.
6. Deliver read-only provider integrations and reconciliation.
7. Deliver DreamCo challenge/evaluation service and dashboard.
8. Deliver Academy, onboarding, billing, and support in test mode.
9. Submit live execution and funded/reward programs for separate approval only after legal and operational readiness.
10. Run focused tests, full CI, security/dependency scans, privacy/tenant isolation, threat modeling, provider contract tests, load/chaos tests, accessibility, deployment rehearsal, rollback, and live smoke tests.

Production certification requires all applicable evidence on the exact release candidate: code ownership, API contracts, tests, CI, rights/licensing, security/privacy review, tenant isolation, provider authorization, sandbox verification, integration verification, protected deployment, telemetry, rollback, support and incident response. A catalog entry, demo, synthetic dataset, unit test, or passing PR is not by itself production evidence.

## 12. Non-negotiable controls

- Preserve Buddy OS as the single orchestrator and the existing Watchtower scheduler; no duplicate orchestration.
- Preserve the existing DreamCo divisions and specialist ownership.
- Owner retains GitHub merge approval.
- No automatic betting, purchases, funding applications, withdrawals, or external financial actions without explicit authorization and provider permission.
- No fake training, live data, broker connections, performance claims, or production status.
- No live trading or customer funds in the initial product release.


## 13. Risk Guardian implementation status (2026-12-10)

A first paper-only Risk Guardian implementation now exists in buddy/trading/risk_guardian.py, with a guarded submission path in the existing PaperBroker. It provides deterministic pre-trade vetoes for daily loss, total drawdown, order/position notional, gross exposure, single-position concentration, order rate, quote freshness, price collars, duplicate IDs, market state, reconciliation state, and the kill switch. The default internal thresholds are 1.5% daily loss and 3% high-watermark drawdown.

This is a local simulation milestone only. The current single-symbol backtest has not yet been upgraded to multi-symbol portfolio simulation; no authenticated Buddy OS order route is connected; no licensed live market-data provider or broker adapter is verified; and no live execution, customer funds, funded/rewards program, or strategy profitability is claimed. See docs/DREAMCO_TRADING_RISK_GUARDIAN.md for the exact contract and remaining gates.
