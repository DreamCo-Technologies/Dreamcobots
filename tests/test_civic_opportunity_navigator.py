"""Offline tests for official-source civic opportunity navigation."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "stages/09_watchtower/civic_opportunity_navigator.py"
SPEC = importlib.util.spec_from_file_location("civic_opportunity_navigator", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

class CivicOpportunityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((ROOT / "config/watchtower/civic-opportunity-sources.json").read_text())

    def test_curated_catalog_has_unique_official_https_sources(self):
        sources = MODULE.validate_source_catalog(self.catalog)
        self.assertGreaterEqual(len(sources), 15)
        self.assertEqual(len({s["source_id"] for s in sources}), len(sources))
        self.assertTrue(all(s["authoritative"] for s in sources))

    def test_catalog_rejects_non_https_source(self):
        catalog = json.loads(json.dumps(self.catalog))
        catalog["sources"][0]["url"] = "http://example.org"
        with self.assertRaises(ValueError):
            MODULE.validate_source_catalog(catalog)

    def test_federal_benefit_checklist_covers_benefit_finder_and_state_agencies(self):
        path = MODULE.build_federal_benefit_checklist()
        self.assertEqual(path.lane, "public_benefits")
        self.assertGreaterEqual(len(path.steps), 5)
        self.assertIn("211-local", path.source_ids)

    def test_federal_contracting_registration_checklist(self):
        path = MODULE.build_registration_checklist("federal_contracting")
        self.assertEqual(path.lane, "government_contracts")
        self.assertGreaterEqual(len(path.steps), 5)
        self.assertFalse(path.application_submitted)
        self.assertIn("SAM.gov registration is free; never pay an unofficial service to obtain a UEI.", path.cautions)

    def test_federal_grant_checklist_explains_applicant_eligibility(self):
        path = MODULE.build_registration_checklist("federal_grants")
        self.assertEqual(path.lane, "grants_and_funding")
        self.assertIn("Most federal grants are not personal cash grants. Applicant type and program rules control.", path.cautions)

    def test_credit_plan_limits_disputes_to_genuine_errors(self):
        path = MODULE.credit_improvement_steps()
        self.assertEqual(path.lane, "credit")
        self.assertTrue(any("genuine" in c.lower() for c in path.cautions))
        self.assertFalse(path.eligibility_determined)

    def test_every_checklist_step_has_https_destination(self):
        for path in (MODULE.build_registration_checklist("federal_contracting"),
                     MODULE.build_registration_checklist("federal_grants"),
                     MODULE.credit_improvement_steps()):
            for step in path.steps:
                self.assertTrue(step.official_url.startswith("https://"))


    def test_wisconsin_benefit_path_uses_state_portal(self):
        path = MODULE.build_state_benefit_checklist("wi", self.catalog)
        self.assertEqual(path.lane, "public_benefits")
        self.assertIn("wi-access", path.source_ids)
        self.assertTrue(all(step.official_url.startswith("https://") for step in path.steps))

    def test_state_code_is_validated(self):
        with self.assertRaises(ValueError):
            MODULE.build_state_benefit_checklist("Wisconsin", self.catalog)

    def test_funding_strategy_covers_multiple_capital_paths_without_ranking(self):
        paths = MODULE.funding_strategy_candidates({
            "uses_of_funds":["prototype","equipment","training"],
            "research_and_development":True,"repayment_capacity":True,
            "willing_to_share_equity":True,"has_audience_or_customer_community":True,
            "seeking_contract_revenue":True,"state_code":"WI"
        })
        categories = {p["category"] for p in paths}
        self.assertIn("competitive_research_grants", categories)
        self.assertIn("loans_and_microloans", categories)
        self.assertIn("government_contracts_and_subcontracts", categories)
        self.assertIn("equity_investment", categories)
        self.assertIn("community_development_finance", categories)
        self.assertIn("wisconsin_economic_development", categories)
        self.assertTrue(all(p["eligibility_determined"] is False for p in paths))
        self.assertTrue(all(p["approval_or_award_guaranteed"] is False for p in paths))

    def test_inventor_and_business_launch_roadmaps_are_actionable(self):
        inventor = MODULE.inventor_commercialization_roadmap()
        business = MODULE.business_launch_checklist()
        self.assertEqual(inventor.lane, "inventor_support")
        self.assertGreaterEqual(len(inventor.steps), 5)
        self.assertEqual(business.lane, "grants_and_funding")
        self.assertGreaterEqual(len(business.steps), 5)


    def test_211_workforce_and_wisconsin_procurement_playbooks(self):
        community = MODULE.build_community_support_checklist()
        workforce = MODULE.build_workforce_support_checklist()
        procurement = MODULE.build_wisconsin_vendor_checklist(self.catalog)
        self.assertEqual(community.lane, "community_support")
        self.assertEqual(workforce.lane, "workforce")
        self.assertEqual(procurement.lane, "government_contracts")
        self.assertTrue(any("WIOA" in step.description for step in workforce.steps))
        self.assertTrue(any("NIGP" in step.description for step in procurement.steps))

    def test_unknown_registration_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            MODULE.build_registration_checklist("unknown")

if __name__ == "__main__":
    unittest.main()
