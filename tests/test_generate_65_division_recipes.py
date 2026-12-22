import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

from tools.generate_65_division_recipes import (
    build_recipes,
    estimate_parameter_count,
    write_or_check,
)

ROOT = Path(__file__).resolve().parents[1]
FOUNDRY_DIR = ROOT / "stages" / "05_model_foundry"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(FOUNDRY_DIR))
weights_spec = importlib.util.spec_from_file_location(
    "dreamco_recipe_gate_train_weights", FOUNDRY_DIR / "train_weights.py"
)
weights_module = importlib.util.module_from_spec(weights_spec)
weights_spec.loader.exec_module(weights_module)


def actual_registry():
    return json.loads(
        (ROOT / "config/masterbot-65-registry.json").read_text(encoding="utf-8")
    )


def actual_policy():
    return json.loads(
        (ROOT / "config/division-model-45m-offline-policy.json").read_text(
            encoding="utf-8"
        )
    )


class Generate65DivisionRecipesTests(unittest.TestCase):
    def test_apr021_formula_is_exact(self):
        policy = actual_policy()
        self.assertEqual(estimate_parameter_count(policy["architecture"]), 54_342_144)

    def test_65_recipes_are_projections_of_the_canonical_120_bundle(self):
        registry = actual_registry()
        policy = actual_policy()
        recipes = build_recipes(registry, policy)
        self.assertEqual(len(recipes), 65)
        self.assertTrue(
            all(
                row["training_target_kind"] == "masterbot"
                and row["model_id"].startswith("dreamco/masterbot/")
                and row["model_id"].endswith("-54342144")
                and row["architecture"]["formula_parameter_count"] == 54_342_144
                and row["tokenizer"]["vocab_size"] == 32000
                and row["tokenizer"]["learned_merges"] == 31732
                and row["model_status"] == "SPECIFIED_NOT_TRAINED"
                and row["offline_runtime"]["training_status"]
                == "OWNER_APPROVED_SPECIFICATION_NOT_TRAINED_TRAINING_BLOCKED"
                for row in recipes
            )
        )
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            self.assertEqual(write_or_check(recipes, output, False, policy), 65)
            self.assertEqual(write_or_check(recipes, output, True, policy), 65)
            for path in output.glob("*.json"):
                loaded = weights_module.load_recipe(path)
                self.assertEqual(loaded["schema"], "dreamco.foundry.recipe.v3")
                self.assertEqual(
                    loaded["architecture"]["parameters_target"], 54_342_144
                )
                self.assertFalse(loaded["offline_runtime"]["network_access_during_optimizer_steps"])

    def test_rejects_noncanonical_count_and_duplicate_ids(self):
        registry = actual_registry()
        registry["divisions"].pop()
        with self.assertRaises(ValueError):
            build_recipes(registry, actual_policy())
        registry = actual_registry()
        registry["divisions"][1]["id"] = 1
        with self.assertRaises(ValueError):
            build_recipes(registry, actual_policy())

    def test_rejects_wrong_masterbot_architecture_target(self):
        policy = actual_policy()
        policy["architecture"]["parameter_target"] = 45_038_208
        with self.assertRaisesRegex(ValueError, "approved 54,342,144"):
            build_recipes(actual_registry(), policy)

    def test_generated_files_are_reproducible_and_detect_stale_files(self):
        policy = actual_policy()
        recipes = build_recipes(actual_registry(), policy)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            self.assertEqual(write_or_check(recipes, output, False, policy), 65)
            self.assertEqual(write_or_check(recipes, output, True, policy), 65)
            (output / "unexpected.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(SystemExit):
                write_or_check(recipes, output, True, policy)


if __name__ == "__main__":
    unittest.main()
