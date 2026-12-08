import importlib.util
import json
import tempfile
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_PATH = ROOT / "tools/generate_65_division_recipes.py"
spec = importlib.util.spec_from_file_location("dreamco_recipe_generator", GENERATOR_PATH)
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

STAGE_DIR = ROOT / "stages/05_model_foundry"
sys.path.insert(0, str(STAGE_DIR))
WEIGHTS_SPEC = importlib.util.spec_from_file_location("dreamco_train_weights_loader", STAGE_DIR / "train_weights.py")
weights = importlib.util.module_from_spec(WEIGHTS_SPEC)
WEIGHTS_SPEC.loader.exec_module(weights)


class TrainWeightsRecipeLoaderTests(unittest.TestCase):
    def test_all_65_generated_masterbot_recipes_pass_production_loader(self):
        registry = json.loads((ROOT / "config/masterbot-65-registry.json").read_text(encoding="utf-8"))
        policy = json.loads((ROOT / "config/division-model-45m-offline-policy.json").read_text(encoding="utf-8"))
        recipes = generator.build_recipes(registry, policy)
        self.assertEqual(len(recipes), 65)
        with tempfile.TemporaryDirectory() as tmp:
            for index, recipe in enumerate(recipes, start=1):
                path = Path(tmp) / f"division-{index:03d}.json"
                path.write_text(json.dumps(recipe), encoding="utf-8")
                loaded = weights.load_recipe(path)
                self.assertEqual(loaded["division_number"], index)
                self.assertEqual(loaded["architecture"]["parameters_target"], 45038208)
                self.assertEqual(loaded["tokenizer"]["vocab_size"], 512)

    def test_loader_rejects_stale_runtime_status(self):
        registry = json.loads((ROOT / "config/masterbot-65-registry.json").read_text(encoding="utf-8"))
        policy = json.loads((ROOT / "config/division-model-45m-offline-policy.json").read_text(encoding="utf-8"))
        recipe = generator.build_recipes(registry, policy)[0]
        recipe["status"] = "RECIPE_ONLY_AWAITING_SIGNED_LANE_AUTHORIZATION"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stale.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "implemented native runtime"):
                weights.load_recipe(path)


if __name__ == "__main__":
    unittest.main()
