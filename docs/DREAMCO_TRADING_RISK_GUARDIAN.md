# DreamCo Trading Risk Guardian — Paper-Only Implementation

**Status:** Implemented in local paper-trading code; runtime integration and production certification remain blocked.

## Purpose

The Risk Guardian is a deterministic, model-independent pre-trade policy evaluator. It does not generate signals, recommend securities, fetch market data, or submit orders. A strategy or language model cannot change its policy or override a veto.

## Default internal policy

| Control | Default |
|---|---:|
| Daily loss stop | 1.5% |
| High-watermark drawdown stop | 3.0% |
| Maximum order notional | $5,000 |
| Maximum position notional | $5,000 |
| Gross exposure / equity | 1.0x |
| Single-position concentration / equity | 25% |
| Order rate | 5 per 60 seconds |
| Maximum quote age | 30 seconds |
| Future quote tolerance | 2 seconds |
| Price collar from current mark | 5% |
| Short selling | Disabled |

These are conservative internal simulation defaults, not a guarantee against losses or a recommendation for any live account. A risk-reducing exit may pass loss/exposure thresholds; kill switch, stale quote, market halt, duplicate order, price collar, and unreconciled account checks still fail closed.

## Order boundary

- RiskGuardian.evaluate_order returns a decision object with policy version, reason code, metrics, and SHA-256 evidence digest.
- PaperBroker.submit_guarded_market_order calls the guardian before creating a simulated fill, includes estimated slippage in the risk check, and rejects duplicate order IDs.
- The low-level PaperBroker.submit_market_order remains for isolated tests and educational fixtures. Runtime/order-router code must use the guarded method.
- The SHA-256 digest is an integrity fingerprint, not a digital signature. The authenticated host runtime must persist the decision receipt in the existing evidence store.
- No provider adapter, network client, live order endpoint, account credential, or external execution permission is introduced.

## Required next integration gates

1. Connect the guarded method to the single existing Buddy OS order-routing boundary; prohibit direct strategy/LLM access to low-level broker methods in production routes.
2. Add multi-symbol portfolio simulation, order lifecycle, margin/exposure accounting, partial fills, and realistic transaction costs using the existing PaperBroker rather than a second simulator.
3. Add point-in-time licensed market-data adapters and freshness/quality checks; synthetic fixtures must remain visibly synthetic.
4. Add walk-forward, out-of-sample, holdout, benchmark, leakage, survivorship-bias, and transaction-cost stress tests.
5. Add adversarial tests for policy tampering, replay, duplicate orders, stale data, partial outages, race conditions, reconciliation failure, and kill-switch behavior.
6. Keep all live broker execution disabled until separate legal, provider, security, human-approval, rollback, and operational certification.

A passing unit test or paper simulation is not proof of strategy profitability, a live broker connection, a funded prop program, or production readiness.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/trading/risk_guardian.py](buddy/trading/risk_guardian.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_trading_risk_guardian.py](tests/test_trading_risk_guardian.py)
