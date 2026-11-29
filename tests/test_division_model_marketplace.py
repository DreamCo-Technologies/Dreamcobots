import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.build_division_model_marketplace import (
    POLICY, REGISTRY, build_productization_plan, load_json, main as build_main,
)


class DivisionModelMarketplaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_json(REGISTRY)
        cls.policy = load_json(POLICY)

    def test_creates_one_trainable_specialist_product_for_each_canonical_division(self):
        plan = build_productization_plan(self.registry, self.policy)
        self.assertEqual(plan["coverage"]["canonical_divisions"], 65)
        self.assertEqual(plan["coverage"]["trainable_product_lanes"], 65)
        self.assertEqual(plan["coverage"]["unique_product_ids"], 65)
        self.assertEqual(len({row["primary_owner"] for row in plan["products"]}), 65)
        self.assertTrue(all(row["trainability_status"].startswith("TRAINABLE") for row in plan["products"]))
        self.assertEqual(plan["coverage"]["task_families_per_division"], 37)
        self.assertEqual(plan["coverage"]["division_task_assignments"], 65 * 37)

    def test_specialists_inherit_their_existing_domain_routes_and_task_maps(self):
        plan = build_productization_plan(self.registry, self.policy)
        finance = next(row for row in plan["products"] if row["division_name"] == "DreamFinance")
        real_estate = next(row for row in plan["products"] if row["division_name"] == "DreamRealEstate")
        self.assertTrue(any(route["domain_id"] == "accounting-and-finance"
                            for route in finance["university_domain_routes"]))
        self.assertTrue(any(route["domain_id"] == "real-estate-and-property"
                            for route in real_estate["university_domain_routes"]))
        self.assertEqual(len(finance["task_families"]), 37)
        self.assertNotEqual(finance["taxonomy_discovery_lane"], real_estate["taxonomy_discovery_lane"])

    def test_all_products_start_not_trained_not_certified_and_not_sellable(self):
        plan = build_productization_plan(self.registry, self.policy)
        for product in plan["products"]:
            self.assertEqual(product["training_status"], "NOT_RUN")
            self.assertEqual(product["certification_status"], "NOT_CERTIFIED")
            self.assertEqual(product["commercial_status"], "NOT_SELLABLE")
            self.assertEqual(product["sellable_gate"]["passed"], [])
            self.assertEqual(product["sellable_gate"]["failed_or_pending"],
                             self.policy["sellable_gate"]["checks"])

    def test_sellability_requires_rights_training_evaluation_and_release_gates(self):
        checks = set(self.policy["sellable_gate"]["checks"])
        for required in (
            "commercial_training_rights_verified",
            "base_model_license_allows_intended_distribution",
            "independent_domain_benchmark_passed",
            "unseen_holdout_benchmark_passed",
            "security_and_prompt_injection_tests_passed",
            "commercial_terms_and_ip_review_approved",
        ):
            self.assertIn(required, checks)
        self.assertTrue(self.policy["sellable_gate"]["no_auto_promotion"])

    def test_rejects_incomplete_or_duplicate_division_registry(self):
        bad = json.loads(json.dumps(self.registry))
        bad["divisions"].pop()
        with self.assertRaisesRegex(ValueError, "IDs 1 through 65"):
            build_productization_plan(bad, self.policy)
        bad = json.loads(json.dumps(self.registry))
        bad["divisions"][1]["id"] = bad["divisions"][0]["id"]
        with self.assertRaisesRegex(ValueError, "IDs 1 through 65"):
            build_productization_plan(bad, self.policy)

    def test_rejects_weak_commercial_gate(self):
        bad = json.loads(json.dumps(self.policy))
        bad["sellable_gate"]["checks"] = ["only_one_check"]
        with self.assertRaisesRegex(ValueError, "sellability gate"):
            build_productization_plan(self.registry, bad)

    def test_cli_writes_valid_plan(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "plan.json"
            import unittest.mock
            with unittest.mock.patch("sys.argv", ["builder", "--out", str(output)]):
                self.assertEqual(build_main(), 0)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(result["coverage"]["canonical_divisions"], 65)
            self.assertFalse(result["truth_boundary"]["training_started"])
            self.assertTrue(output.read_bytes().endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
