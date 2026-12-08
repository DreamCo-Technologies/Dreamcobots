import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.generate_55_domain_model_recipes import (
    build, DOMAIN_REGISTRY, FLEET_REGISTRY, POLICY, OUTPUT,
)
from tools.select_domain_model_recipe import main as select_main

ROOT = Path(__file__).resolve().parents[1]


class DomainModelRecipeGeneratorTests(unittest.TestCase):
    def test_builds_55_independent_native_v2_recipes(self):
        domains = json.loads(DOMAIN_REGISTRY.read_text(encoding="utf-8"))
        fleet = json.loads(FLEET_REGISTRY.read_text(encoding="utf-8"))
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        catalog = build(domains, fleet, policy)
        self.assertEqual(catalog["domain_model_count"], 55)
        self.assertEqual(len(catalog["recipes"]), 55)
        self.assertEqual(len({row["model_id"] for row in catalog["recipes"]}), 55)
        self.assertTrue(all(row["schema"] == "dreamco.foundry.recipe.v2" for row in catalog["recipes"]))
        self.assertTrue(all(row["model_scope"] == "domain" for row in catalog["recipes"]))
        self.assertTrue(all(row["architecture"]["parameters_target"] == 45_038_208 for row in catalog["recipes"]))
        self.assertTrue(all(row["offline_runtime"]["training_status"] == "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET" for row in catalog["recipes"]))

    def test_generated_catalog_matches_generator(self):
        run = subprocess.run(
            [sys.executable, str(ROOT / "tools/generate_55_domain_model_recipes.py"), "--check"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_domain_recipe_selector_preserves_identity(self):
        catalog = json.loads(OUTPUT.read_text(encoding="utf-8"))
        recipe = catalog["recipes"][0]
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "recipe.json"
            run = subprocess.run(
                [sys.executable, str(ROOT / "tools/select_domain_model_recipe.py"),
                 "--domain-id", recipe["domain_id"], "--output", str(output)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            selected = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(selected["model_id"], recipe["model_id"])
            self.assertEqual(selected["division_id"], recipe["domain_id"])


if __name__ == "__main__":
    unittest.main()
