import json
import unittest
from pathlib import Path

from tools.generate_55_domain_model_recipes import (
    DOMAIN_REGISTRY,
    FLEET_REGISTRY,
    build,
)


class DomainModelRecipeGeneratorTests(unittest.TestCase):
    def test_builds_55_independent_54342144_domain_recipes(self):
        domains = json.loads(DOMAIN_REGISTRY.read_text(encoding="utf-8"))
        fleet = json.loads(FLEET_REGISTRY.read_text(encoding="utf-8"))
        catalog = build(domains, fleet)
        self.assertEqual(catalog["domain_model_count"], 55)
        self.assertEqual(len(catalog["recipes"]), 55)
        self.assertEqual(len({row["model_id"] for row in catalog["recipes"]}), 55)
        self.assertTrue(
            all(
                row["parameter_count_target"] == 54_342_144
                for row in catalog["recipes"]
            )
        )
        self.assertTrue(
            all(
                row["training"]["training_status"] == "NOT_STARTED"
                for row in catalog["recipes"]
            )
        )

    def test_generated_catalog_matches_generator(self):
        import subprocess
        import sys

        run = subprocess.run(  # noqa: PLW1510
            [
                sys.executable,
                str(
                    Path(__file__).resolve().parents[1]
                    / "tools/generate_55_domain_model_recipes.py"
                ),
                "--check",
            ],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
