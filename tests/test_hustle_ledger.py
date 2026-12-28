import tempfile
import unittest
from pathlib import Path

from buddy.gps.hustle_ledger import BuddyGPSLedger


class BuddyGPSLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = BuddyGPSLedger(Path(self.temp.name) / "gps.sqlite")

    def tearDown(self):
        self.temp.cleanup()

    def log(self, tenant="tenant-a", user="user-a", deal="deal-a", projected=1000):
        return self.ledger.log_event(
            tenant_id=tenant, user_id=user, hustle_domain="REAL_ESTATE_CONTRACT_FLIPPING",
            deal_id=deal, stage="UNDERWRITTEN", actor="BUDDY_TEST",
            projected_profit=projected, metadata={"test": True},
        )

    def test_receipts_form_hash_chain(self):
        first = self.log()
        second = self.log(deal="deal-b")
        self.assertEqual(second["previous_receipt_hash"], first["receipt_hash"])

    def test_summary_is_tenant_and_user_scoped(self):
        self.log(projected=1000)
        self.log(tenant="tenant-b", projected=9000)
        self.log(user="user-b", projected=5000)
        summary = self.ledger.get_summary(tenant_id="tenant-a", user_id="user-a")
        self.assertEqual(summary["domains"][0]["projected_pipeline_usd"], 1000)

    def test_latest_deal_state_does_not_double_count_pipeline(self):
        self.log(projected=1000)
        self.log(projected=0)
        summary = self.ledger.get_summary(tenant_id="tenant-a", user_id="user-a")
        self.assertEqual(summary["domains"][0]["tracked_deals"], 1)
        self.assertEqual(summary["domains"][0]["projected_pipeline_usd"], 0)

    def test_rejects_nonfinite_values(self):
        with self.assertRaises(ValueError):
            self.ledger.log_event(
                tenant_id="tenant-a", user_id="user-a", hustle_domain="TEST",
                deal_id="deal", stage="X", actor="TEST", projected_profit=float("nan"),
            )


if __name__ == "__main__":
    unittest.main()
