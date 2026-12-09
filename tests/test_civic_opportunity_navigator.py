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
        self.assertTrue(all(s["official"] for s in sources))

    def test_catalog_rejects_non_https_source(self):
        catalog = json.loads(json.dumps(self.catalog))
        catalog["sources"][0]["url"] = "http://example.org"
        with self.assertRaises(ValueError):
            MODULE.validate_source_catalog(catalog)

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

    def test_unknown_registration_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            MODULE.build_registration_checklist("unknown")

if __name__ == "__main__":
    unittest.main()
