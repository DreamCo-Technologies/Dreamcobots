"""Offline tests for Buddy's four-actor income opportunity router."""
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / "stages" / "09_watchtower" / "hustle_router.py"
SPEC = importlib.util.spec_from_file_location("dreamco_hustle_router_test_module", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
import sys
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

class BuddyHustleRouterTests(unittest.TestCase):
    def setUp(self):
        self.router = MODULE.BuddyHustleRouter()

    def build(self, **overrides):
        data = dict(
            opportunity_id="test-001", title="Local workflow automation service",
            category="software_automation", pitch="Build a booking and quote dashboard for a local business.",
            evidence_urls=["https://example.org/customer-interview"],
            controls={"source_evidence_verified": True, "business_identity_verified": True,
                      "customer_demand_evidence": True, "rights_and_permissions_verified": True,
                      "terms_of_service_reviewed": True, "required_license_verified": True},
            economics={"expected_revenue_usd": 900, "startup_cost_usd": 0,
                       "variable_cost_usd": 80, "platform_fees_usd": 20, "hours_required": 10},
            budget_usd=0, software_credentials_configured=False, software_spending_cap_usd=0,
        )
        data.update(overrides)
        return self.router.build_execution_plan(**data)

    def test_verified_opportunity_is_review_required_not_auto_executed(self):
        plan = self.build()
        self.assertEqual(plan.status, "review_required")
        self.assertTrue(plan.legitimate)
        self.assertFalse(plan.external_actions_enabled)
        self.assertFalse(plan.spending_enabled)
        self.assertTrue(plan.zero_budget_first)
        self.assertEqual(plan.economics["estimated_net_usd"], 800)
        self.assertEqual(plan.economics["estimated_net_hourly_usd"], 80)
        self.assertEqual(len(plan.evidence_sha256), 64)

    def test_pyramid_and_guaranteed_income_are_rejected(self):
        for pitch in ("Join our pyramid scheme", "guaranteed returns with no risk"):
            plan = self.build(pitch=pitch)
            self.assertEqual(plan.status, "rejected")
            self.assertFalse(plan.legitimate)
            self.assertFalse(plan.steps)

    def test_recruitment_compensation_is_rejected(self):
        plan = self.build(controls={"recruitment_compensation": True})
        self.assertEqual(plan.status, "rejected")

    def test_missing_demand_and_source_verification_never_claim_legitimacy(self):
        plan = self.build(controls={"business_identity_verified": True})
        self.assertEqual(plan.status, "insufficient_evidence")
        self.assertIsNone(plan.legitimate)

    def test_no_source_urls_is_insufficient_evidence(self):
        plan = self.build(evidence_urls=[])
        self.assertEqual(plan.status, "insufficient_evidence")
        self.assertIsNone(plan.legitimate)

    def test_unverified_robot_routes_physical_work_to_human(self):
        plan = self.build(needs_physical_labor=True, robot_registered=True, robot_safety_verified=False)
        self.assertTrue(any(s.actor == "human" and "physical" in s.description.lower() for s in plan.steps))
        self.assertTrue(any("robot safety" in f for f in plan.operational_constraints))

    def test_robot_requires_both_registration_and_safety_verification(self):
        plan = self.build(needs_physical_labor=True, robot_registered=True, robot_safety_verified=True)
        self.assertTrue(any(s.actor == "robot" and s.requires_human_approval for s in plan.steps))
        self.assertFalse(plan.spending_enabled)

    def test_invalid_evidence_urls_are_rejected(self):
        for url in ("http://example.org", "https://user:pass@example.org/path"):
            with self.assertRaises(ValueError):
                self.build(evidence_urls=[url])

    def test_costs_reject_nan_negative_and_boolean_values(self):
        for value in (float("nan"), -1, True):
            with self.assertRaises(ValueError):
                self.build(economics={"expected_revenue_usd": value})

    def test_hash_changes_when_approval_relevant_evidence_changes(self):
        first = self.build()
        second = self.build(controls={"source_evidence_verified": True, "business_identity_verified": True,
                                      "customer_demand_evidence": True, "rights_and_permissions_verified": True,
                                      "terms_of_service_reviewed": True, "required_license_verified": True,
                                      "deceptive_or_fake_engagement": True})
        self.assertNotEqual(first.evidence_sha256, second.evidence_sha256)

if __name__ == "__main__":
    unittest.main()
