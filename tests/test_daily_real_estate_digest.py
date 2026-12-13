import tempfile
import unittest
from pathlib import Path

from buddy.gps.hustle_ledger import BuddyGPSLedger
from buddy.hustles.daily_real_estate_digest import build_daily_digest
from buddy.hustles.real_estate_flipper import ContractFlippingEngine


def lead(property_id, price=90000, observed="2026-12-12T10:00:00Z"):
    return {
        "deal_id": property_id, "property_id": property_id, "state": "WI",
        "zip_code": "53545", "arv_low": 200000, "arv_high": 215000,
        "repair_low": 12000, "repair_high": 18000,
        "seller_contract_price": price, "target_assignment_fee": 10000,
        "closing_holding_buffer": 3000, "buyer_discount": 0.70,
        "days_on_market": 75, "property_signal_tags": ["stale_listing"],
        "source_provenance_verified": True, "emd_required": 0,
        "inspection_period_days": 14, "no_unfunded_obligations_confirmed": True,
        "verified_cash_sales_1mi_90d": 3, "cash_sales_source_verified": True,
        "identified_vetted_buyers": 2, "verified_buyer_matches": 1,
        "buyer_match_evidence_verified": True,
        "jurisdiction_review_status": "APPROVED_FOR_THIS_WORKFLOW",
        "source_observed_at": observed,
    }


class DailyRealEstateDigestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = BuddyGPSLedger(Path(self.temp.name) / "gps.sqlite")
        self.engine = ContractFlippingEngine(self.ledger)

    def tearDown(self):
        self.temp.cleanup()

    def test_digest_is_capped_and_deduplicates_properties(self):
        leads = [lead(f"property-{i}") for i in range(8)]
        leads.append(lead("property-0", price=50000))
        result = build_daily_digest(
            engine=self.engine, tenant_id="t1", user_id="u1",
            leads=leads, generated_at="2026-12-13T08:00:00Z",
        )
        self.assertEqual(result["selected_count"], 5)
        self.assertEqual(result["duplicate_count"], 1)
        self.assertEqual(len(result["plans"]), 5)

    def test_digest_ranking_is_deterministic(self):
        leads = [lead("b", price=85000), lead("a", price=80000)]
        first = build_daily_digest(
            engine=self.engine, tenant_id="t1", user_id="u1", leads=leads,
            generated_at="2026-12-13T08:00:00Z",
        )
        second = build_daily_digest(
            engine=self.engine, tenant_id="t1", user_id="u1", leads=list(reversed(leads)),
            generated_at="2026-12-13T08:00:00Z",
        )
        self.assertEqual(
            [p["deal_id"] for p in first["plans"]],
            [p["deal_id"] for p in second["plans"]],
        )

    def test_unqualified_leads_are_held(self):
        bad = lead("held")
        bad["jurisdiction_review_status"] = "NOT_REVIEWED"
        result = build_daily_digest(
            engine=self.engine, tenant_id="t1", user_id="u1", leads=[bad],
        )
        self.assertEqual(result["selected_count"], 0)
        self.assertEqual(result["held_count"], 1)

    def test_stale_and_future_source_records_are_held_before_scoring(self):
        stale = lead("stale", observed="2026-11-01T10:00:00Z")
        future = lead("future", observed="2026-12-14T10:00:00Z")
        result = build_daily_digest(
            engine=self.engine, tenant_id="t1", user_id="u1",
            leads=[stale, future], generated_at="2026-12-13T08:00:00Z",
        )
        self.assertEqual(result["selected_count"], 0)
        self.assertEqual(result["stale_source_count"], 2)
        self.assertEqual(result["held_count"], 2)

    def test_repeated_digest_reads_do_not_append_gps_events(self):
        leads = [lead("repeat")]
        for _ in range(2):
            build_daily_digest(
                engine=self.engine, tenant_id="t1", user_id="u1",
                leads=leads, generated_at="2026-12-13T08:00:00Z",
            )
        with self.ledger._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM gps_hustle_events").fetchone()[0]
        self.assertEqual(count, 0)
    def test_digest_requires_tenant_and_user_scope(self):
        with self.assertRaises(ValueError):
            build_daily_digest(engine=self.engine, tenant_id="", user_id="u1", leads=[])


if __name__ == "__main__":
    unittest.main()
