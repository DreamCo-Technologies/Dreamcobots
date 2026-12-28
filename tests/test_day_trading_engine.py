import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path
from buddy.revenue_engine.day_trading import OrderRequest, PaperTradingEngine, Quote, RiskPolicy, TradingGuardError, evaluate_order

NOW=datetime(2026,12,16,18,0,tzinfo=timezone.utc)
def req(**changes):
    data=dict(symbol="AAPL",side="BUY",quantity=D("100"),entry_price=D("100"),stop_price=D("99"),equity=D("10000"),daily_realized_pnl=D("0"),open_positions=0,quote=Quote("AAPL",D("99.99"),D("100.01"),NOW,"fixture"),idempotency_key="paper-test-key-00001")
    data.update(changes)
    return OrderRequest(**data)

class RiskTests(unittest.TestCase):
    def test_size_is_capped_by_risk_and_notional(self):
        result=evaluate_order(req(),RiskPolicy(),NOW)
        self.assertTrue(result.approved)
        self.assertEqual(result.approved_quantity,D("20"))
        self.assertLessEqual(result.risk_amount,D("100"))
    def test_daily_loss_halts(self):
        self.assertEqual(evaluate_order(req(daily_realized_pnl=D("-200")),RiskPolicy(),NOW).reason,"daily_loss_limit")
    def test_stale_quote_rejected(self):
        q=Quote("AAPL",D("99.99"),D("100.01"),NOW-timedelta(seconds=31),"fixture")
        self.assertEqual(evaluate_order(req(quote=q),RiskPolicy(),NOW).reason,"stale_or_future_quote")
    def test_wide_spread_rejected(self):
        q=Quote("AAPL",D("99"),D("101"),NOW,"fixture")
        self.assertEqual(evaluate_order(req(quote=q),RiskPolicy(),NOW).reason,"spread_limit")
    def test_open_position_cap(self):
        self.assertEqual(evaluate_order(req(open_positions=5),RiskPolicy(),NOW).reason,"open_position_limit")
    def test_invalid_stop_and_nonfinite_values_fail_closed(self):
        with self.assertRaises(TradingGuardError): evaluate_order(req(stop_price=D("101")),RiskPolicy(),NOW)
        with self.assertRaises(TradingGuardError): evaluate_order(req(quantity=D("NaN")),RiskPolicy(),NOW)
    def test_live_mode_cannot_be_enabled(self):
        with self.assertRaises(TradingGuardError): RiskPolicy(live_execution_enabled=True)
        with self.assertRaises(PermissionError): PaperTradingEngine().live_execution("BUY")

class LedgerTests(unittest.TestCase):
    def test_idempotent_paper_lifecycle_and_hash_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine=PaperTradingEngine(Path(tmp)/"paper.sqlite")
            placed=engine.submit_paper_order(req(),NOW)
            duplicate=engine.submit_paper_order(req(),NOW)
            self.assertEqual(placed["order_id"],duplicate["order_id"])
            self.assertTrue(duplicate["duplicate"])
            engine.record_paper_fill(placed["order_id"],D("100.10"),"simulated-fill",NOW)
            closed=engine.close_paper_position(placed["order_id"],D("101.10"),"simulated-exit",NOW+timedelta(minutes=1))
            self.assertEqual(D(closed["realized_pnl"]),D("20.00"))
            self.assertTrue(engine.verify_event_chain())
            self.assertEqual(engine.event_count(),3)
            engine.close()
    def test_ledger_not_caller_controls_daily_loss_halt(self):
        engine=PaperTradingEngine()
        placed=engine.submit_paper_order(req(idempotency_key="loss-seed-order-00001"),NOW)
        engine.record_paper_fill(placed["order_id"],D("100"),"fixture",NOW)
        engine.close_paper_position(placed["order_id"],D("89"),"fixture",NOW+timedelta(minutes=1))
        result=engine.submit_paper_order(req(idempotency_key="after-loss-order-00002"),NOW+timedelta(minutes=2))
        self.assertEqual(result["status"],"HALTED")
        self.assertEqual(result["reason"],"daily_loss_limit")
        self.assertTrue(engine.verify_event_chain())
        engine.close()
    def test_unknown_and_repeated_fill_rejected(self):
        engine=PaperTradingEngine()
        with self.assertRaises(TradingGuardError): engine.record_paper_fill("missing",D("10"),"fixture",NOW)
        placed=engine.submit_paper_order(req(),NOW)
        engine.record_paper_fill(placed["order_id"],D("100"),"fixture",NOW)
        with self.assertRaises(TradingGuardError): engine.record_paper_fill(placed["order_id"],D("100"),"fixture",NOW)
        engine.close()

if __name__=="__main__": unittest.main()
