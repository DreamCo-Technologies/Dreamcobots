"""Offline tests for side-hustle risk triage and free-resource cost disclosure."""
import importlib.util
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("hustle_freebie_scanner", ROOT / "stages/09_watchtower/hustle_freebie_scanner.py")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
Scanner = MODULE.HustleFreebieScanner

class HustleFreebieTests(unittest.TestCase):
    def base(self):
        return {"listing_id":"offer-1","title":"Example listing","source_id":"source-a",
                "source_url":"https://example.org/offer","observed_at":"2026-12-08T12:00:00Z"}

    def test_hustle_net_hourly_accounts_for_fees_and_costs(self):
        data=self.base() | {"gross_earnings_usd":120,"hours_required":5,
                            "other_costs_usd":10,"platform_fees_usd":10,
                            "payout_evidence_verified":True,"business_identity_verified":True,
                            "material_terms_disclosed":True}
        result=Scanner.assess_hustle(data)
        self.assertEqual(result.estimated_net_earnings,100)
        self.assertEqual(result.estimated_net_hourly,20)
        self.assertEqual(result.risk_level,"unverified")
        self.assertFalse(result.application_or_payment_automation_enabled)
        self.assertTrue(result.requires_human_review)

    def test_recruitment_and_pressure_are_high_risk(self):
        result=Scanner.assess_hustle(self.base() | {"recruitment_required":True,"pressure_tactics":True})
        self.assertEqual(result.risk_level,"high")
        self.assertIn("income_depends_on_recruiting",result.risk_flags)

    def test_guaranteed_income_and_upfront_fee_are_flagged(self):
        result=Scanner.assess_hustle(self.base() | {"upfront_fee_usd":99,"guaranteed_income_claim":True})
        self.assertEqual(result.risk_level,"elevated")
        self.assertIn("guaranteed_income_claim",result.risk_flags)

    def test_get_rich_quick_claim_is_flagged_as_elevated_risk(self):
        result=Scanner.assess_hustle(self.base() | {"get_rich_quick_claim":True,"unrealistic_return_claim":True})
        self.assertEqual(result.risk_level,"elevated")
        self.assertIn("get_rich_quick_or_effortless_wealth_claim",result.risk_flags)

    def test_missing_earnings_data_is_not_invented(self):
        result=Scanner.assess_hustle(self.base())
        self.assertIsNone(result.estimated_net_hourly)
        self.assertFalse(result.earnings_data_complete)
        self.assertIn("net_earnings_cannot_be_estimated_from_supplied_data",result.risk_flags)

    def test_invalid_or_insecure_source_is_rejected(self):
        for changes in ({"source_url":"http://example.org/x"},{"observed_at":"2026-12-08T12:00:00"}):
            with self.assertRaises(ValueError):
                Scanner.assess_hustle(self.base() | changes)

    def test_freebie_discloses_shipping_and_auto_renewal(self):
        result=Scanner.assess_freebie(self.base() | {"shipping_usd":4.99,"trial_auto_renews":True})
        self.assertFalse(result.genuinely_free_based_on_inputs)
        self.assertEqual(result.total_known_cost,4.99)
        self.assertIn("shipping_cost",result.hidden_cost_flags)
        self.assertIn("auto_renewing_trial",result.hidden_cost_flags)
        self.assertFalse(result.redemption_automation_enabled)

    def test_zero_cost_still_discloses_unverified_eligibility(self):
        result=Scanner.assess_freebie(self.base())
        self.assertTrue(result.genuinely_free_based_on_inputs)
        self.assertFalse(result.eligibility_known)
        self.assertIn("eligibility_not_verified",result.hidden_cost_flags)

    def test_personal_data_exchange_is_disclosed_as_a_cost(self):
        result=Scanner.assess_freebie(self.base() | {"personal_data_exchange_required":True})
        self.assertFalse(result.genuinely_free_based_on_inputs)
        self.assertIn("personal_data_required",result.hidden_cost_flags)

    def test_paid_membership_means_not_free(self):
        result=Scanner.assess_freebie(self.base() | {"required_membership_usd":12})
        self.assertFalse(result.genuinely_free_based_on_inputs)
        self.assertEqual(result.total_known_cost,12)

if __name__ == "__main__":
    unittest.main()
