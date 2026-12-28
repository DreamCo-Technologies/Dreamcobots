import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "buddy" / "universal-assistance-catalog.json"

class UniversalAssistanceCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding="utf-8"))

    def test_audiences_cover_personal_work_and_business_users(self):
        audiences = set(self.data["audiences"])
        for expected in ("individuals_and_families", "employees_and_independent_workers",
                         "licensed_professionals", "small_business_owners",
                         "enterprise_teams", "entrepreneurs_and_inventors"):
            self.assertIn(expected, audiences)

    def test_money_domains_include_personal_finance_debt_income_and_funding(self):
        domains = {item["id"] for item in self.data["domains"]}
        self.assertTrue({"personal_finance", "debt_and_credit", "income_and_work",
                         "funding_and_procurement", "entrepreneurship"}.issubset(domains))

    def test_all_four_actors_are_defined(self):
        self.assertEqual(set(self.data["actor_policy"]), {"ai", "software", "robot", "human"})

    def test_external_and_consequential_actions_fail_closed(self):
        gates = set(self.data["approval_gates"]["always_require_human_approval"])
        self.assertTrue({"spending_or_purchase", "payments_or_transfers",
                         "external_messages_or_sales_outreach",
                         "benefit_or_grant_submissions",
                         "government_bids_or_contract_signatures"}.issubset(gates))
        self.assertIn("fail_closed", self.data["approval_gates"])

    def test_income_outcomes_are_not_misrepresented(self):
        labels = set(self.data["recommendation_policy"]["income_labels"])
        self.assertTrue({"verified_payment_received", "estimated_revenue",
                         "unverified_projection"}.issubset(labels))

    def test_privacy_controls_prohibit_credential_collection(self):
        prohibited = set(self.data["privacy_policy"]["never_request"])
        self.assertTrue({"passwords", "one_time_codes", "bank_login_credentials"}.issubset(prohibited))

if __name__ == "__main__":
    unittest.main()
