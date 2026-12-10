from __future__ import annotations

import unittest

from buddy.trading.paper_broker import PaperBroker, RiskLimitError
from buddy.trading.risk_guardian import (
    OrderIntent,
    RiskContext,
    RiskGuardian,
    RiskPolicy,
)


NOW = "2026-12-10T12:00:00+00:00"


def intent(
    *,
    order_id: str = "order-1",
    symbol: str = "XYZ",
    side: str = "buy",
    quantity: float = 5,
    price: float = 100,
    timestamp: str = NOW,
    quote_timestamp: str = NOW,
) -> OrderIntent:
    return OrderIntent(order_id, symbol, side, quantity, price, timestamp, quote_timestamp)


def context(**overrides) -> RiskContext:
    values = {
        "cash": 10_000.0,
        "positions": {},
        "mark_prices": {"XYZ": 100.0},
        "session_start_equity": 10_000.0,
        "high_watermark": 10_000.0,
        "recent_order_timestamps": (),
        "known_order_ids": (),
        "market_open": True,
        "account_reconciled": True,
        "kill_switch": False,
    }
    values.update(overrides)
    return RiskContext(**values)


class RiskGuardianTests(unittest.TestCase):
    def setUp(self) -> None:
        self.guardian = RiskGuardian()

    def test_allows_a_small_fresh_order_and_returns_hash_receipt(self):
        decision = self.guardian.evaluate_order(intent(), context())
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.reason_code, "allow")
        self.assertEqual(decision.policy_version, "dreamco.risk-policy.v1")
        self.assertEqual(len(decision.evidence_sha256), 64)
        self.assertEqual(decision.evidence_sha256, decision.evidence_sha256.lower())

    def test_stale_quote_is_vetoed(self):
        decision = self.guardian.evaluate_order(
            intent(quote_timestamp="2026-12-10T11:58:00+00:00"),
            context(),
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "stale_market_quote")

    def test_future_quote_and_timezone_naive_timestamps_fail_closed(self):
        future = self.guardian.evaluate_order(
            intent(quote_timestamp="2026-12-10T12:01:00+00:00"),
            context(),
        )
        naive = self.guardian.evaluate_order(
            intent(timestamp="2026-12-10T12:00:00", quote_timestamp="2026-12-10T12:00:00"),
            context(),
        )
        self.assertFalse(future.allowed)
        self.assertEqual(future.reason_code, "future_quote_timestamp")
        self.assertFalse(naive.allowed)
        self.assertEqual(naive.reason_code, "invalid_or_timezone_naive_timestamp")

    def test_daily_loss_and_total_drawdown_limits_veto_new_risk(self):
        daily = self.guardian.evaluate_order(
            intent(),
            context(cash=9_800.0),
        )
        drawdown = self.guardian.evaluate_order(
            intent(),
            context(cash=9_700.0, session_start_equity=9_700.0),
        )
        self.assertFalse(daily.allowed)
        self.assertEqual(daily.reason_code, "daily_loss_limit_reached")
        self.assertFalse(drawdown.allowed)
        self.assertEqual(drawdown.reason_code, "total_drawdown_limit_reached")

    def test_risk_reducing_exit_is_allowed_after_a_loss_limit_breach(self):
        decision = self.guardian.evaluate_order(
            intent(side="sell", quantity=5),
            context(cash=0.0, positions={"XYZ": 10.0}),
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.reason_code, "allow_risk_reducing_exit")
        self.assertTrue(decision.metrics["risk_reducing_exit"])

    def test_kill_switch_market_closed_and_unreconciled_state_veto(self):
        cases = [
            (context(kill_switch=True), "kill_switch_active"),
            (context(market_open=False), "market_closed_or_halted"),
            (context(account_reconciled=False), "account_state_unreconciled"),
        ]
        for ctx, expected in cases:
            with self.subTest(expected=expected):
                decision = self.guardian.evaluate_order(intent(), ctx)
                self.assertFalse(decision.allowed)
                self.assertEqual(decision.reason_code, expected)

    def test_order_and_position_notional_limits_veto(self):
        order = self.guardian.evaluate_order(intent(quantity=60), context())
        position = self.guardian.evaluate_order(intent(quantity=30), context())
        self.assertEqual(order.reason_code, "max_order_notional_exceeded")
        self.assertEqual(position.reason_code, "single_position_concentration_exceeded")

    def test_gross_exposure_and_price_collar_veto(self):
        exposure = self.guardian.evaluate_order(
            intent(quantity=20),
            context(
                cash=1_000.0,
                positions={"ABC": 90.0},
                mark_prices={"ABC": 100.0, "XYZ": 100.0},
            ),
        )
        collar = self.guardian.evaluate_order(intent(price=110.0), context())
        self.assertFalse(exposure.allowed)
        self.assertEqual(exposure.reason_code, "gross_exposure_limit_exceeded")
        self.assertFalse(collar.allowed)
        self.assertEqual(collar.reason_code, "price_outside_collar")

    def test_order_rate_limit_and_duplicate_order_id_veto(self):
        policy = RiskPolicy(max_orders_per_window=2)
        guardian = RiskGuardian(policy)
        rate = guardian.evaluate_order(
            intent(),
            context(recent_order_timestamps=(
                "2026-12-10T11:59:30+00:00",
                "2026-12-10T11:59:45+00:00",
            )),
        )
        duplicate = guardian.evaluate_order(
            intent(),
            context(known_order_ids=("order-1",)),
        )
        self.assertEqual(rate.reason_code, "order_rate_limit_exceeded")
        self.assertEqual(duplicate.reason_code, "duplicate_order_id")

    def test_guarded_paper_broker_vetoes_without_recording_a_fill(self):
        broker = PaperBroker(10_000.0)
        guardian = RiskGuardian()
        stale = intent(quote_timestamp="2026-12-10T11:58:00+00:00")
        with self.assertRaisesRegex(RiskLimitError, "stale_market_quote"):
            broker.submit_guarded_market_order(stale, guardian, context())
        self.assertEqual(broker.fills, [])
        self.assertEqual(broker.positions, {})

    def test_guarded_paper_broker_records_only_approved_orders_and_blocks_replay(self):
        broker = PaperBroker(10_000.0)
        guardian = RiskGuardian()
        fill, decision = broker.submit_guarded_market_order(intent(), guardian, context())
        self.assertTrue(decision.allowed)
        self.assertEqual(fill.symbol, "XYZ")
        self.assertEqual(len(broker.fills), 1)
        with self.assertRaisesRegex(RiskLimitError, "duplicate_order_id"):
            broker.submit_guarded_market_order(intent(), guardian, context())
        self.assertEqual(len(broker.fills), 1)

    def test_invalid_policy_limits_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "risk fractions"):
            RiskPolicy(max_daily_loss_fraction=1.0)
        with self.assertRaisesRegex(ValueError, "max_order_notional"):
            RiskPolicy(max_order_notional=0)


if __name__ == "__main__":
    unittest.main()
