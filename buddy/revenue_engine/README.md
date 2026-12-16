# Governed Revenue Engine

This package adds an eight-vertical opportunity-ticket contract and a paper-only intraday trading risk/ledger component. It does not connect to brokers, execute live orders, scrape restricted platforms, or guarantee revenue.

- ../../schemas/opportunity-ticket.schema.json: eight-vertical ticket contract.
- day_trading.py: Decimal sizing, stale/wide quote rejection, daily-loss and open-position gates, idempotent SQLite paper orders, lifecycle receipts, and SHA-256 event chain.
- ../../tests/test_day_trading_engine.py: standard-library safety tests.
- ../../docs/REVENUE_ENGINE_GOVERNANCE.md: system boundaries and acceptance gates.

Run from repository root: python -m unittest discover -s tests -p test_day_trading_engine.py -v

Default simulation controls: 1% maximum planned per-trade risk, 2% daily realized-loss halt, 20% per-position notional, 25-basis-point maximum spread, 30-second quote freshness, and five open positions. These are not guarantees against loss. Live execution is unsupported.
