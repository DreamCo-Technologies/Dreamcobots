import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

from tools.generate_65_division_recipes import build_planning_recipes as build_recipes
from tools.generate_65_division_recipes import build_recipes as build_canonical_recipes
from tools.generate_65_division_recipes import (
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


def fixture_registry():
    divisions = [
        {"id": index, "name": f"DreamDivision{index:02d}"} for index in range(1, 66)
    ]
    return {"canonical_count": 65, "divisions": divisions}


def fixture_policy():
    return {
        "schema": "dreamco.masterbot_65_offline_policy.v1",
        "expected_division_count": 65,
        "expected_masterbot_count": 65,
        "identity": {
            "model_id_pattern": "dreamco/{model_scope}/{model_slug}-54342144",
            "model_version": "0.1.0",
            "division_id_pattern": "DIV-{division_number:02d}-{division_slug_upper}",
        },
        "architecture": {
            "family": "decoder_only_transformer",
            "parameter_target": 54342144,
            "parameter_tolerance_fraction": 0.0,
            "estimated_parameters": 54342144,
            "vocab_size": 32000,
            "hidden_size": 512,
            "layers": 12,
            "attention_heads": 8,
            "key_value_heads": 8,
            "hidden_activation": "silu",
            "intermediate_size": 1376,
            "sequence_length": 1024,
            "tie_word_embeddings": True,
            "attention_bias": False,
            "mlp_bias": False,
            "normalization": "rmsnorm",
            "norms_per_layer": 2,
            "final_norm": True,
            "positional_embedding": "rotary_parameter_free",
            "parameter_count_formula": "vocab_size*hidden_size + layers*(4*hidden_size^2 + 3*hidden_size*intermediate_size + norms_per_layer*hidden_size) + (final_norm ? hidden_size : 0)",
            "parameter_count_method": "native_model_factory_tensor_count_verified_by_unit_tests; per_lane_checkpoint_tensor_count_pending",
        },
        "tokenizer": {
            "implementation": "DreamCo native byte-level BPE tokenizer with full UTF-8 byte fallback",
            "vocab_size": 32000,
            "learned_merges": 31732,
            "requires_corpus_learned_tokenizer": True,
            "fit_method": "train_split_only",
            "special_tokens": [
                "<|pad|>",
                "<|bos|>",
                "<|eos|>",
                "<|unk|>",
                "<|system|>",
                "<|user|>",
                "<|assistant|>",
                "<|tool_call|>",
                "<|division_id|>",
                "<|sandbox_stdout|>",
                "<|teach_back|>",
                "<|rubric_pass|>",
            ],
        },
        "native_runtime": {
            "backend": "native_pytorch",
            "entrypoint": "stages/05_model_foundry/train_weights.py --backend local_torch",
            "implementation": "stages/05_model_foundry/local_scratch_trainer.py",
            "status": "IMPLEMENTED_CODE_CONTRACT_TESTED_NOT_TRAINED",
        },
    }


class DivisionRecipeTests(unittest.TestCase):
    def test_architecture_formula_resolves_to_exactly_54m(self):
        architecture = fixture_policy()["architecture"]
        self.assertEqual(estimate_parameter_count(architecture), 54_342_144)
        architecture["intermediate_size"] += 1
        self.assertNotEqual(estimate_parameter_count(architecture), 54_342_144)

    def test_rejects_odd_rope_head_dimension(self):
        architecture = fixture_policy()["architecture"]
        architecture["hidden_size"] = 600
        with self.assertRaisesRegex(
            ValueError, "RoPE attention head dimension must be even"
        ):
            estimate_parameter_count(architecture)

    def test_rejects_wrong_activation_or_key_value_heads(self):
        for field, wrong_value in (
            ("hidden_activation", "relu"),
            ("key_value_heads", 4),
        ):
            architecture = fixture_policy()["architecture"]
            architecture[field] = wrong_value
            with self.assertRaisesRegex(
                ValueError, "full multi-head attention and SiLU"
            ):
                estimate_parameter_count(architecture)

    def test_generates_65_unique_independent_54m_recipes(self):
        recipes = build_recipes(fixture_registry(), fixture_policy())
        self.assertEqual(len(recipes), 65)
        self.assertEqual(len({row["division_id"] for row in recipes}), 65)
        self.assertEqual(len({row["division_number"] for row in recipes}), 65)
        self.assertEqual({row["division_number"] for row in recipes}, set(range(1, 66)))
        self.assertEqual(len({row["model_id"] for row in recipes}), 65)
        self.assertEqual(len({row["artifact_dir"] for row in recipes}), 65)
        for recipe in recipes:
            self.assertEqual(recipe["run_name"], recipe["model_id"])
            self.assertEqual(
                recipe["dataset"]["manifest_path"],
                "data/clean_room/authorization_manifest.json",
            )
            self.assertEqual(recipe["dataset"]["division_scope"], recipe["division_id"])
            self.assertEqual(recipe["architecture"]["parameters_target"], 54_342_144)
            self.assertEqual(recipe["architecture"]["estimated_parameters"], 54_342_144)
            self.assertEqual(
                recipe["architecture"]["formula_parameter_count"], 54_342_144
            )
            self.assertEqual(
                recipe["architecture"]["vocab_size"], recipe["tokenizer"]["vocab_size"]
            )
            self.assertEqual(
                recipe["architecture"]["parameter_count_method"],
                fixture_policy()["architecture"]["parameter_count_method"],
            )
            self.assertTrue(
                recipe["independent_model_contract"]["independent_full_weights"]
            )
            self.assertFalse(
                recipe["independent_model_contract"]["shared_trainable_weights"]
            )
            self.assertFalse(
                recipe["offline_runtime"]["huggingface_dependencies_allowed"]
            )
            self.assertEqual(
                recipe["offline_runtime"]["training_status"],
                "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET",
            )
            self.assertFalse(
                recipe["offline_runtime"]["native_runtime_implementation_required"]
            )
            self.assertEqual(
                recipe["native_runtime"]["status"],
                "IMPLEMENTED_CODE_CONTRACT_TESTED_NOT_TRAINED",
            )
            self.assertEqual(recipe["native_runtime"]["backend"], "native_pytorch")
            self.assertEqual(recipe["status"], "PLANNING_ONLY_NOT_EXECUTABLE")
            self.assertEqual(len(recipe["tokenizer"]["special_tokens"]), 12)
            self.assertEqual(recipe["offline_runtime"]["backend"], "native_pytorch")

    def test_all_65_canonical_recipes_pass_native_execution_gate(self):
        registry = json.loads((ROOT / "config/masterbot-65-registry.json").read_text())
        policy = json.loads(
            (ROOT / "config/masterbot-65-offline-policy.json").read_text()
        )
        recipes = build_canonical_recipes(registry, policy)
        self.assertEqual(len(recipes), 65)
        self.assertEqual(
            {row["training_target_id"] for row in recipes},
            {f"{n:03d}" for n in range(1, 66)},
        )
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            self.assertEqual(write_or_check(recipes, output, check=False), 65)
            self.assertEqual(write_or_check(recipes, output, check=True), 65)
            for recipe in recipes:
                path = output / f"masterbot-{recipe['training_target_id']}.json"
                loaded = weights_module.load_recipe(path)
                self.assertEqual(loaded, recipe)
                self.assertEqual(loaded["schema"], "dreamco.foundry.recipe.v3")
                self.assertEqual(
                    loaded["architecture"]["parameters_target"], 54_342_144
                )
                self.assertIs(
                    loaded["architecture"]["training_execution_allowed"], False
                )
                self.assertEqual(loaded["model_status"], "SPECIFIED_NOT_TRAINED")
            legacy = build_recipes(registry, policy)[0]
            path = output / "legacy.json"
            path.write_text(
                json.dumps({**legacy, "schema": "dreamco.foundry.recipe.v2"})
            )
            with self.assertRaises(PermissionError):
                weights_module.load_recipe(path)
            recipe = recipes[0]
            path.write_text(json.dumps({**recipe, "model_id": "unregistered"}))
            with self.assertRaises((ValueError, PermissionError)):
                weights_module.load_recipe(path)

    def test_rejects_noncanonical_count_and_duplicate_ids(self):
        registry = fixture_registry()
        registry["divisions"].pop()
        with self.assertRaises(ValueError):
            build_recipes(registry, fixture_policy())
        registry = fixture_registry()
        registry["divisions"][1]["id"] = 1
        with self.assertRaises(ValueError):
            build_recipes(registry, fixture_policy())

    def test_rejects_gapped_or_out_of_range_unique_ids(self):
        for bad_ids in (list(range(2, 67)), list(range(1, 65)) + [66]):
            registry = fixture_registry()
            for row, division_id in zip(registry["divisions"], bad_ids):
                row["id"] = division_id
            with self.assertRaisesRegex(ValueError, "exactly 1..65"):
                build_recipes(registry, fixture_policy())

    def test_rejects_boolean_division_ids(self):
        registry = fixture_registry()
        registry["divisions"][0]["id"] = True
        with self.assertRaisesRegex(ValueError, "booleans are not valid IDs"):
            build_recipes(registry, fixture_policy())

    def test_generated_files_are_reproducible_and_detect_stale_files(self):
        recipes = build_recipes(fixture_registry(), fixture_policy())
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            self.assertEqual(write_or_check(recipes, output, check=False), 65)
            self.assertEqual(write_or_check(recipes, output, check=True), 65)
            (output / "unexpected.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(SystemExit):
                write_or_check(recipes, output, check=True)


if __name__ == "__main__":
    unittest.main()
