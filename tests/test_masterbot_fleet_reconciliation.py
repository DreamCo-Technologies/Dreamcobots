from __future__ import annotations
import unittest
from tools.reconcile_masterbot_fleet import build_reconciliation, render_report

def fixtures():
    divisions = [{"id": i, "name": f"Division{i:02d}"} for i in range(1, 66)]
    catalog = [{"name": f"Division{i:02d}", "profile_count": 3, "domain_contract": {"purpose": f"Purpose {i}"}} for i in range(1, 46)]
    bots = [{"identity": {"division": f"Division{i:02d}"}, "readiness": {"buddy_chat_route": "verified"}} for i in range(1, 46)]
    models = [{"masterbot_id": i, "model_id": f"masterbot/{i:03d}", "model_status": "SPECIFIED_NOT_TRAINED"} for i in range(1, 66)]
    return {"canonical_count": 65, "divisions": divisions}, {"divisions": catalog, "bots": bots, "supplemental_divisions": [{"name": f"Portfolio{i}", "profile_count": 2} for i in range(10)]}, {"masterbot_models": models}

class MasterbotFleetReconciliationTests(unittest.TestCase):
    def test_keeps_all_65_identities_and_reports_missing_profile_coverage(self):
        registry, catalog, fleet = fixtures()
        result = build_reconciliation(registry, catalog, fleet)
        self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
        self.assertEqual(result["summary"]["canonical_masterbot_divisions"], 65)
        self.assertEqual(result["summary"]["profile_covered_divisions"], 45)
        self.assertEqual(result["summary"]["registry_only_divisions"], 20)
        self.assertEqual(result["summary"]["missing_domain_contracts"], 20)
        self.assertEqual(result["summary"]["masterbot_model_identities_registered"], 65)
        self.assertEqual(result["summary"]["masterbot_models_trained"], 0)
        self.assertEqual(result["summary"]["supplemental_divisions"], 10)
        self.assertTrue(all(x["profile_inventory_status"] == "MISSING" for x in result["divisions"][45:]))
        self.assertTrue(all(x["model_status"] == "SPECIFIED_NOT_TRAINED" for x in result["divisions"]))

    def test_report_does_not_claim_missing_divisions_are_implemented(self):
        registry, catalog, fleet = fixtures()
        report = render_report(build_reconciliation(registry, catalog, fleet))
        self.assertIn("Registry-only divisions with missing profile inventory: 20", report)
        self.assertIn("Missing domain contracts: 20", report)
        self.assertIn("does not fabricate them", report)
        self.assertIn("SPECIFIED_NOT_TRAINED", report)

    def test_duplicate_registry_ids_fail_closed(self):
        registry, catalog, fleet = fixtures()
        registry["divisions"][1]["id"] = registry["divisions"][0]["id"]
        with self.assertRaisesRegex(ValueError, "IDs must be 1..65"):
            build_reconciliation(registry, catalog, fleet)

    def test_unregistered_catalog_division_is_not_silently_accepted(self):
        registry, catalog, fleet = fixtures()
        catalog["divisions"].append({"name": "UnregisteredDivision", "profile_count": 1, "domain_contract": {"purpose": "unregistered"}})
        result = build_reconciliation(registry, catalog, fleet)
        self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
        self.assertEqual(result["summary"]["unregistered_catalog_divisions"], 1)

if __name__ == "__main__":
    unittest.main()
