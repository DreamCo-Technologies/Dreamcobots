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

    def test_janesville_city_service_path_uses_exact_city_sources(self):
        path = MODULE.build_jurisdiction_service_checklist(
            "US-WI-ROCK-JANESVILLE", "community_support", self.catalog,
        )
        self.assertIn("wi-janesville-services", path.source_ids)
        self.assertIn("wi-janesville-service-directory", path.source_ids)
        self.assertTrue(all(step.official_url.startswith("https://") for step in path.steps))
        self.assertFalse(path.application_submitted)

    def test_rock_county_procurement_path_uses_county_bid_sources(self):
        path = MODULE.build_jurisdiction_service_checklist(
            "US-WI-ROCK", "government_contracts", self.catalog,
        )
        self.assertIn("wi-rock-purchasing", path.source_ids)
        self.assertIn("wi-rock-current-bids", path.source_ids)
        self.assertTrue(any("solicitation" in caution.lower() for caution in path.cautions))

    def test_jurisdiction_path_does_not_fall_back_to_neighbor_or_parent_sources(self):
        with self.assertRaisesRegex(ValueError, "no curated"):
            MODULE.build_jurisdiction_service_checklist(
                "US-WI-ROCK-NOT-A-CITY", "community_support", self.catalog,
            )

    def test_rock_county_211_path_requires_explicit_county_registry_match(self):
        registry = json.loads((ROOT / "config/watchtower/211-coverage-registry.json").read_text())
        path = MODULE.build_county_211_checklist("WI", "Rock County", registry)
        self.assertEqual(path.lane, "community_support")
        self.assertEqual(path.source_ids, ("united_way_dane_county_211",))
        self.assertTrue(any("category" in caution.lower() for caution in path.cautions))
        self.assertFalse(path.eligibility_determined)
        self.assertFalse(path.application_submitted)

    def test_211_path_never_infers_neighbor_county(self):
        registry = json.loads((ROOT / "config/watchtower/211-coverage-registry.json").read_text())
        with self.assertRaisesRegex(ValueError, "not catalogued"):
            MODULE.build_county_211_checklist("WI", "Not a Wisconsin County", registry)

    def test_hierarchical_funding_checklist_searches_exact_local_state_federal_and_global_sources(self):
        result = MODULE.build_jurisdiction_chain_checklist(
            ["US-WI-ROCK-JANESVILLE", "US-WI-ROCK", "US-WI", "US", "MULTI"],
            "grants_and_funding",
            self.catalog,
        )
        self.assertIn("wi-rock-community-funding", result["source_ids"])
        self.assertIn("wi-dwd-funding", result["source_ids"])
        self.assertIn("us-grants-gov", result["source_ids"])
        self.assertIn("multi-eu-grants", result["source_ids"])
        self.assertIn("US-WI-ROCK-JANESVILLE", result["unmapped_jurisdictions"])
        self.assertFalse(result["application_submitted"])
        self.assertFalse(result["eligibility_determined"])

    def test_hierarchical_checklist_reports_gaps_without_geographic_fallback(self):
        result = MODULE.build_jurisdiction_chain_checklist(
            ["UNMAPPED-LOCALITY", "US"],
            "public_benefits",
            self.catalog,
        )
        self.assertEqual(result["unmapped_jurisdictions"], ["UNMAPPED-LOCALITY"])
        self.assertEqual(result["covered_jurisdictions"], ["US"])
        self.assertFalse(any("UNMAPPED-LOCALITY" == step["jurisdiction_id"] for step in result["steps"]))

    def test_hierarchical_checklist_rejects_duplicate_or_empty_jurisdiction_ids(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            MODULE.build_jurisdiction_chain_checklist(["US", "US"], "public_benefits", self.catalog)
        with self.assertRaisesRegex(ValueError, "non-empty"):
            MODULE.build_jurisdiction_chain_checklist([], "public_benefits", self.catalog)

    def test_unknown_registration_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            MODULE.build_registration_checklist("unknown")


    def test_government_navigator_declares_multijurisdiction_service_coverage(self):
        navigator = json.loads((ROOT / "config/buddy-211-government-service-navigator.json").read_text())
        coverage = navigator["coverage_contract"]
        self.assertIn("tribal_nation", coverage["jurisdiction_levels"])
        self.assertIn("municipality", coverage["jurisdiction_levels"])
        self.assertGreaterEqual(len(coverage["service_categories"]), 40)
        self.assertIn("local_211_rule", coverage)
        self.assertIn("never claim all services are covered", coverage["completeness_rule"].lower())
        self.assertIn("freshness", coverage["completeness_rule"].lower())
        self.assertIn("unknown, unavailable, stale and unverified states", coverage["completeness_rule"].lower())

    def test_profile_matching_and_funding_opportunity_types_are_distinct(self):
        navigator = json.loads((ROOT / "config/buddy-211-government-service-navigator.json").read_text())
        kinds = set(navigator["funding_opportunity_types"])
        self.assertIn("personal_loans", kinds)
        self.assertIn("competitive_federal_state_local_tribal_grants", kinds)
        self.assertIn("government_contracts_and_purchase_orders", kinds)
        self.assertIn("subcontracts_and_supplier_opportunities", kinds)
        self.assertIn("match_output", navigator["user_profile_matching"])

    def test_automation_requires_user_approval_for_consequential_actions(self):
        navigator = json.loads((ROOT / "config/buddy-211-government-service-navigator.json").read_text())
        automation = navigator["automation_contract"]
        self.assertIn("opportunity_monitoring", automation["can_automate"])
        self.assertIn("submitting_bids_or_proposals", automation["requires_explicit_per_action_user_approval"])
        self.assertIn("signing_or_attesting_as_user", automation["prohibited"])
        self.assertIn("bypassing_MFA_CAPTCHA_or_access_controls", automation["prohibited"])

    def test_government_funding_sources_expand_without_claiming_award(self):
        sources = json.loads((ROOT / "config/watchtower/civic-opportunity-sources.json").read_text())["sources"]
        ids = {source["source_id"] for source in sources}
        self.assertTrue({"hud-housing-counseling", "fema-individual-assistance", "va-benefits", "studentaid", "usda-food-nutrition", "sam-forecast"}.issubset(ids))
        policy = json.loads((ROOT / "config/watchtower/civic-opportunity-policy.json").read_text())
        self.assertTrue(policy["principles"]["distinguish_pre_screen_match_score_from_eligibility_determination"])
        self.assertTrue(policy["principles"]["no_guaranteed_awards_loans_contracts_credit_score_or_patent_outcomes"])


if __name__ == "__main__":
    unittest.main()
