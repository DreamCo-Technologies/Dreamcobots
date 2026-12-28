import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE_DIR = ROOT / "stages" / "05_model_foundry"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(STAGE_DIR))

GENERATOR_SPEC = importlib.util.spec_from_file_location(
    "dreamco_generate_120_target_training_recipes",
    ROOT / "tools" / "generate_120_target_training_recipes.py",
)
generator = importlib.util.module_from_spec(GENERATOR_SPEC)
GENERATOR_SPEC.loader.exec_module(generator)

WEIGHTS_SPEC = importlib.util.spec_from_file_location(
    "dreamco_native_train_weights_v3",
    STAGE_DIR / "train_weights.py",
)
weights = importlib.util.module_from_spec(WEIGHTS_SPEC)
WEIGHTS_SPEC.loader.exec_module(weights)


class Independent120TargetRecipeTests(unittest.TestCase):
    def test_generator_covers_65_masterbots_and_55_separate_domains(self):
        recipes, index = generator.build_recipes(ROOT)
        self.assertEqual(len(recipes), 120)
        self.assertEqual(index["masterbot_count"], 65)
        self.assertEqual(index["domain_model_count"], 55)
        self.assertEqual(index["total_training_targets"], 120)
        self.assertEqual(index["unique_artifact_roots"], 120)
        self.assertEqual(index["unique_training_seeds"], 120)

    def test_every_target_has_independent_full_weight_artifact_paths(self):
        recipes, _ = generator.build_recipes(ROOT)
        required = {
            "root",
            "weights",
            "tokenizer",
            "lineage",
            "optimizer_state",
            "checkpoint",
            "dataset_manifest",
            "training_receipt",
            "private_holdout",
            "evaluation_report",
        }
        for filename, recipe in recipes.items():
            with self.subTest(recipe=filename):
                self.assertEqual(recipe["model_status"], "SPECIFIED_NOT_TRAINED")
                self.assertEqual(
                    recipe["artifacts"]["status"], "PLANNED_PATHS_NOT_CREATED"
                )
                self.assertTrue(required.issubset(recipe["artifacts"]))
                self.assertEqual(
                    recipe["independent_model_contract"]["independent_full_weights"],
                    True,
                )
                self.assertEqual(
                    recipe["independent_model_contract"]["shared_trainable_weights"],
                    False,
                )
                self.assertEqual(
                    recipe["independent_model_contract"][
                        "adapter_only_is_not_compliant"
                    ],
                    True,
                )
                self.assertFalse(Path(recipe["artifact_dir"]).is_absolute())
                self.assertEqual(recipe["dataset"]["holdout_used_for_training"], False)
                tokenizer = recipe["tokenizer"]
                is_masterbot = recipe["training_target_kind"] == "masterbot"
                self.assertEqual(
                    tokenizer["algorithm"],
                    "DreamCo native byte-level BPE tokenizer with full UTF-8 byte fallback",
                )
                self.assertEqual(
                    tokenizer["vocab_size"], 32000 if is_masterbot else 512
                )
                self.assertEqual(
                    tokenizer["learned_merges"], 31732 if is_masterbot else 244
                )
                self.assertTrue(tokenizer["requires_corpus_learned_tokenizer"])
                self.assertEqual(
                    tokenizer["tokenizer_fit_method"],
                    "deterministic_byte_level_bpe_train_split_only",
                )
                self.assertEqual(tokenizer["fit_split"], "train")

    def test_all_120_targets_declare_independent_lineage_optimizer_and_checkpoint(self):
        required = {
            "independent_dataset_lineage",
            "independent_optimizer_state",
            "independent_checkpoint",
        }
        fleet = __import__("json").loads(
            (ROOT / "config" / "model-fleet-120-registry.json").read_text(
                encoding="utf-8"
            )
        )
        domains = __import__("json").loads(
            (ROOT / "config" / "domain-55-training-registry.json").read_text(
                encoding="utf-8"
            )
        )
        targets = fleet["masterbot_models"] + fleet["domain_models"]
        self.assertEqual(len(targets), 120)
        self.assertTrue(
            all(required.issubset(set(row.get("requirements", []))) for row in targets)
        )
        self.assertEqual(len(domains["domains"]), 55)
        self.assertTrue(
            all(
                required.issubset(set(row.get("requirements", [])))
                for row in domains["domains"]
            )
        )

    def test_generated_bundle_is_current(self):
        self.assertEqual(generator.check_file(ROOT), [])

    def test_generated_bundle_ends_with_a_real_newline(self):
        generated = (
            ROOT / "config" / "generated" / "training-recipes-120.json"
        ).read_text(encoding="utf-8")
        self.assertTrue(generated.endswith("\n"))
        self.assertFalse(generated.endswith("\\n"))

    def test_native_loader_selects_and_validates_a_masterbot_recipe(self):
        bundle = ROOT / "config" / "generated" / "training-recipes-120.json"
        recipe = weights.load_recipe(bundle, "masterbot", "001")
        self.assertEqual(recipe["schema"], "dreamco.foundry.recipe.v3")
        self.assertEqual(recipe["training_target_kind"], "masterbot")
        self.assertEqual(recipe["training_target_id"], "001")
        self.assertEqual(recipe["division_id"], "masterbot:001")
        self.assertEqual(
            recipe["model_id"], "dreamco/masterbot/001-dreamfinance-54342144"
        )
        self.assertEqual(
            recipe["independent_model_contract"]["full_parameter_target"], 54_342_144
        )
        self.assertEqual(recipe["architecture"]["parameters_target"], 54_342_144)
        self.assertEqual(recipe["architecture"]["vocab_size"], 32000)
        self.assertEqual(recipe["tokenizer"]["vocab_size"], 32000)
        self.assertEqual(recipe["tokenizer"]["learned_merges"], 31732)
        self.assertEqual(
            recipe["artifact_dir"],
            "artifacts/model-fleet/masterbots/001-dreamfinance/v0.1.0",
        )

    def test_native_loader_selects_and_validates_a_domain_model_recipe(self):
        bundle = ROOT / "config" / "generated" / "training-recipes-120.json"
        recipe = weights.load_recipe(bundle, "domain_model", "commandcore")
        self.assertEqual(recipe["schema"], "dreamco.foundry.recipe.v3")
        self.assertEqual(recipe["training_target_kind"], "domain_model")
        self.assertEqual(recipe["training_target_id"], "commandcore")
        self.assertEqual(recipe["division_id"], "domain_model:commandcore")
        self.assertEqual(recipe["model_id"], "dreamco/domain/commandcore-45038208")
        self.assertEqual(
            recipe["independent_model_contract"]["full_parameter_target"], 45_038_208
        )
        self.assertEqual(recipe["architecture"]["parameters_target"], 45_038_208)
        self.assertEqual(recipe["tokenizer"]["vocab_size"], 512)
        self.assertEqual(recipe["tokenizer"]["learned_merges"], 244)
        self.assertEqual(recipe["seed"], 52001)
        self.assertFalse(recipe["architecture"]["canonical"])
        self.assertFalse(recipe["architecture"]["training_execution_allowed"])
        self.assertFalse(
            recipe["independent_model_contract"]["training_execution_allowed"]
        )
        self.assertEqual(recipe["architecture"]["key_value_heads"], 8)
        self.assertEqual(recipe["architecture"]["hidden_activation"], "silu")
        self.assertEqual(
            recipe["architecture"]["domain_architecture_status"],
            "SEPARATE_SPECIFICATION_OWNER_APPROVAL_REQUIRED",
        )

    def test_all_canonical_v3_recipes_are_loadable_without_training_authorization(self):
        bundle = ROOT / "config" / "generated" / "training-recipes-120.json"
        rows = __import__("json").loads(bundle.read_text(encoding="utf-8"))["recipes"]
        self.assertEqual(len(rows), 120)
        for row in rows:
            kind, target = row["training_target_kind"], row["training_target_id"]
            with self.subTest(kind=kind, target=target):
                loaded = weights.load_recipe(bundle, kind, target)
                self.assertFalse(loaded["architecture"]["training_execution_allowed"])
                self.assertFalse(
                    loaded["independent_model_contract"]["training_execution_allowed"]
                )
                self.assertEqual(loaded["model_id"], row["model_id"])

    def test_bundle_requires_explicit_target_selector(self):
        bundle = ROOT / "config" / "generated" / "training-recipes-120.json"
        with self.assertRaisesRegex(ValueError, "requires --training-target-kind"):
            weights.load_recipe(bundle)

    def test_bundle_rejects_unknown_or_ambiguous_target(self):
        bundle = ROOT / "config" / "generated" / "training-recipes-120.json"
        with self.assertRaisesRegex(ValueError, "exactly one matching"):
            weights.load_recipe(bundle, "domain_model", "not-a-domain")

    def test_v3_recipe_rejects_wrong_target_scope(self):
        bundle = ROOT / "config" / "generated" / "training-recipes-120.json"
        recipe = weights.load_recipe(bundle, "domain_model", "commandcore")
        recipe["division_id"] = "masterbot:015"
        path = ROOT / "config" / "generated" / "invalid-domain-recipe-test.json"
        try:
            path.write_text(__import__("json").dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "target identity"):
                weights.load_recipe(path)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
