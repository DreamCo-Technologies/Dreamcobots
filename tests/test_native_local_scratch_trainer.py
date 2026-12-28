import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import yaml
from safetensors.torch import save_file


def noncanonical_45m_test_fixture():
    """Explicitly noncanonical model shape used only for local tensor-count tests."""
    special_tokens = [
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
    ]
    return {
        "schema": "dreamco.foundry.recipe.v2",
        "status": "TEST_FIXTURE_ONLY_NOT_PRODUCTION",
        "test_fixture_only": True,
        "canonical_masterbot": False,
        "production_eligible": False,
        "run_name": "test-fixture/noncanonical-45m-vocab512-hidden384-layers19-ffn1536",
        "model_id": "test-fixture/noncanonical-45m-vocab512-hidden384-layers19-ffn1536",
        "model_version": "test-fixture-only",
        "division_number": 0,
        "division_name": "NONCANONICAL_45M_TEST_FIXTURE",
        "division_id": "DIV-TEST-NONCANONICAL-45M",
        "seed": 42001,
        "mode": "scratch",
        "artifact_dir": "artifacts/test-fixtures/noncanonical-45m-vocab512-hidden384-layers19-ffn1536",
        "architecture": {
            "family": "decoder_only_transformer",
            "parameters_target": 45038208,
            "parameter_tolerance_fraction": 0.0,
            "estimated_parameters": 45038208,
            "formula_parameter_count": 45038208,
            "parameter_count_method": "formula_plus_runtime_tensor_count",
            "parameter_count_formula": "vocab_size*hidden_size + layers*(4*hidden_size^2 + 3*hidden_size*intermediate_size + norms_per_layer*hidden_size) + (final_norm ? hidden_size : 0)",
            "vocab_size": 512,
            "hidden_size": 384,
            "layers": 19,
            "attention_heads": 8,
            "key_value_heads": 8,
            "hidden_activation": "silu",
            "intermediate_size": 1536,
            "norms_per_layer": 2,
            "tie_word_embeddings": True,
            "attention_bias": False,
            "mlp_bias": False,
            "normalization": "rmsnorm",
            "final_norm": True,
            "positional_embedding": "rotary_parameter_free",
        },
        "tokenizer": {
            "algorithm": "DreamCo native byte-level BPE tokenizer with full UTF-8 byte fallback",
            "vocab_size": 512,
            "learned_merges": 244,
            "requires_corpus_learned_tokenizer": True,
            "tokenizer_fit_method": "deterministic_byte_level_bpe_train_split_only",
            "division_owned": True,
            "fit_split": "train",
            "special_tokens": special_tokens,
        },
        "packing": {
            "sequence_length": 1024,
            "shard_size_tokens": 5000000,
            "dtype": "uint32",
            "train_split": "train",
            "validation_split": "validation",
            "holdout_split": "holdout",
            "cross_division_mixing": False,
        },
        "pretrain": {"enabled": False},
        "sft": {"enabled": False},
        "dataset": {
            "manifest_path": "data/test_fixtures/noncanonical_45m/authorization_manifest.json",
            "division_scope": "DIV-TEST-NONCANONICAL-45M",
            "required_splits": ["train", "validation", "holdout"],
            "holdout_used_for_training": False,
            "rights_review_required": True,
        },
        "offline_runtime": {
            "backend": "native_pytorch",
            "huggingface_dependencies_allowed": False,
            "network_access_during_optimizer_steps": False,
            "native_runtime_implementation_required": False,
            "training_status": "TEST_FIXTURE_ONLY_NOT_PRODUCTION",
        },
        "independent_model_contract": {
            "full_parameter_target": 45038208,
            "parameter_tolerance_fraction": 0.0,
            "independent_initialization": True,
            "independent_full_weights": True,
            "shared_trainable_weights": False,
            "adapter_only_is_not_compliant": True,
            "test_fixture_only": True,
        },
    }


ROOT = Path(__file__).resolve().parents[1]
STAGE_DIR = ROOT / "stages/05_model_foundry"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(STAGE_DIR))
spec = importlib.util.spec_from_file_location(
    "dreamco_local_scratch_trainer", STAGE_DIR / "local_scratch_trainer.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
weights_spec = importlib.util.spec_from_file_location(
    "dreamco_native_train_weights", STAGE_DIR / "train_weights.py"
)
weights_module = importlib.util.module_from_spec(weights_spec)
weights_spec.loader.exec_module(weights_module)


class NativeLocalScratchTrainerTests(unittest.TestCase):
    def _write_lane_manifest(self, root, category, records):
        guardrails = importlib.import_module("stages.05_model_foundry.guardrails")
        datasets = []
        for index, (division_id, payload) in enumerate(records, 1):
            task_id = next(
                f"{division_id}-task-{value}"
                for value in range(1000)
                if guardrails.split_name(f"{division_id}-task-{value}") == "train"
            )
            row = {"task_id": task_id, "division_id": division_id, **payload}
            path = root / f"{category}-{index}.jsonl"
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            datasets.append(
                {
                    "dataset_id": f"{category}-{index}",
                    "division_id": division_id,
                    "category": category,
                    "license_tier": "DREAMCO_ORIGINAL",
                    "commercial_use": True,
                    "policy_decision_id": f"POL-{category}-{index}",
                    "approved_by": "DreamCo Owner",
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "_resolved_path": str(path),
                }
            )
        return {"datasets": datasets}

    def test_native_sft_masks_non_assistant_tokens_and_isolates_division(self):
        tokenizer_module = importlib.util.spec_from_file_location(
            "dreamco_sft_tokenizer", STAGE_DIR / "local_byte_tokenizer.py"
        )
        tokenizer_module_obj = importlib.util.module_from_spec(tokenizer_module)
        tokenizer_module.loader.exec_module(tokenizer_module_obj)
        tokenizer = tokenizer_module_obj.LocalByteTokenizer(512)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self._write_lane_manifest(
                root,
                "study_guides",
                [
                    (
                        "DIV-01",
                        {
                            "messages": [
                                {"role": "assistant", "content": "LANE_ONE_ONLY"}
                            ]
                        },
                    ),
                    (
                        "DIV-02",
                        {
                            "messages": [
                                {"role": "assistant", "content": "LANE_TWO_ONLY"}
                            ]
                        },
                    ),
                ],
            )
            dataset = module._sft_dataset(manifest, tokenizer, 256, "DIV-01")
            self.assertEqual(len(dataset), 1)
            item = dataset[0]
            decoded = tokenizer.decode(item["input_ids"].tolist())
            self.assertIn("LANE_ONE_ONLY", decoded)
            self.assertNotIn("LANE_TWO_ONLY", decoded)
            self.assertTrue((item["labels"] != -100).any().item())

    def test_native_dpo_preferences_are_division_scoped(self):
        tokenizer_module = importlib.util.spec_from_file_location(
            "dreamco_dpo_tokenizer", STAGE_DIR / "local_byte_tokenizer.py"
        )
        tokenizer_module_obj = importlib.util.module_from_spec(tokenizer_module)
        tokenizer_module.loader.exec_module(tokenizer_module_obj)
        tokenizer = tokenizer_module_obj.LocalByteTokenizer(512)
        evidence = {
            "sandbox_run_id": "run-good",
            "rejected_sandbox_run_id": "run-bad",
            "grader_version": "grader-v1",
            "test_suite_sha256": "a" * 64,
            "rubric_sha256": "b" * 64,
            "grader_attestation_sha256": "c" * 64,
            "rejected_grader_attestation_sha256": "d" * 64,
            "chosen_status": "LAB_PASSED",
            "teach_back_verified": True,
            "rejected_status": "LAB_FAILED",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self._write_lane_manifest(
                root,
                "verified_preferences",
                [
                    (
                        "DIV-01",
                        {
                            "prompt": "prompt",
                            "chosen": "CHOSEN_LANE_ONE",
                            "rejected": "bad-one",
                            **evidence,
                        },
                    ),
                    (
                        "DIV-02",
                        {
                            "prompt": "prompt",
                            "chosen": "CHOSEN_LANE_TWO",
                            "rejected": "bad-two",
                            **evidence,
                        },
                    ),
                ],
            )
            pairs = module._dpo_pairs(manifest, tokenizer, 256, "DIV-01")
            self.assertEqual(len(pairs), 1)
            self.assertIn("CHOSEN_LANE_ONE", tokenizer.decode(pairs[0][0]))
            self.assertNotIn("CHOSEN_LANE_TWO", tokenizer.decode(pairs[0][0]))

    def test_network_namespace_contract_requires_isolated_loopback_only(self):
        self.assertTrue(
            weights_module.network_namespace_isolated("net:[100]", "net:[1]", {"lo"})
        )
        self.assertFalse(
            weights_module.network_namespace_isolated("net:[1]", "net:[1]", {"lo"})
        )
        self.assertFalse(
            weights_module.network_namespace_isolated(
                "net:[100]", "net:[1]", {"lo", "eth0"}
            )
        )

    def test_noncanonical_fixture_metadata_is_explicit(self):
        recipe = noncanonical_45m_test_fixture()
        self.assertTrue(recipe["test_fixture_only"])
        self.assertFalse(recipe["canonical_masterbot"])
        self.assertFalse(recipe["production_eligible"])
        self.assertEqual(recipe["model_id"], recipe["run_name"])
        self.assertTrue(recipe["model_id"].startswith("test-fixture/"))
        self.assertEqual(recipe["division_number"], 0)
        self.assertEqual(
            recipe["offline_runtime"]["training_status"],
            "TEST_FIXTURE_ONLY_NOT_PRODUCTION",
        )

    def test_checked_in_yaml_is_noncanonical_fixture_and_never_production_loadable(
        self,
    ):
        path = (
            Path(__file__).resolve().parents[1]
            / "stages/05_model_foundry/recipes/scratch_45m_division.yaml"
        )
        recipe = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertTrue(recipe["test_fixture_only"])
        self.assertFalse(recipe["canonical_masterbot"])
        self.assertFalse(recipe["production_eligible"])
        self.assertTrue(recipe["run_name"].startswith("test-fixture/"))
        self.assertEqual(recipe["division_number"], 0)
        self.assertFalse(recipe["pretrain"]["enabled"])
        self.assertFalse(recipe["sft"]["enabled"])
        with self.assertRaisesRegex(
            PermissionError, "cannot be loaded by production training"
        ):
            weights_module.load_recipe(path)
        loaded = weights_module.load_recipe(path, allow_test_fixture=True)
        self.assertEqual(loaded["status"], "TEST_FIXTURE_ONLY_NOT_PRODUCTION")

    def test_production_loader_rejects_noncanonical_45m_fixture(self):
        recipe = noncanonical_45m_test_fixture()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(
                PermissionError, "cannot be loaded by production training"
            ):
                weights_module.load_recipe(path)

    def test_recipe_v2_contract_loads_in_native_trainer(self):
        recipe = noncanonical_45m_test_fixture()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "division-recipe.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            loaded = weights_module.load_recipe(path, allow_test_fixture=True)
            self.assertEqual(loaded["model_id"], loaded["run_name"])
            self.assertEqual(loaded["architecture"]["parameters_target"], 45038208)
            self.assertEqual(loaded["tokenizer"]["vocab_size"], 512)

    def test_recipe_v2_rejects_legacy_268_token_vocabulary(self):
        recipe = noncanonical_45m_test_fixture()
        recipe["architecture"]["vocab_size"] = 268
        recipe["tokenizer"]["vocab_size"] = 268
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong-vocab.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "vocabulary size 512"):
                weights_module.load_recipe(path, allow_test_fixture=True)

    def test_native_loader_accepts_only_explicit_noncanonical_test_fixture(self):
        recipe = noncanonical_45m_test_fixture()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "recipe.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            loaded = weights_module.load_recipe(path, allow_test_fixture=True)
            self.assertEqual(loaded["schema"], "dreamco.foundry.recipe.v2")
            recipe["offline_runtime"]["huggingface_dependencies_allowed"] = True
            path.write_text(json.dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "prohibits Hugging Face"):
                weights_module.load_recipe(path, allow_test_fixture=True)

    def test_legacy_v1_scratch_recipe_is_rejected(self):
        recipe = {
            "schema": "dreamco.foundry.recipe.v1",
            "mode": "scratch",
            "artifact_dir": "artifacts/legacy",
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "legacy v1 scratch"):
                weights_module.load_recipe(path)

    def test_stale_native_runtime_pending_recipe_is_rejected(self):
        recipe = noncanonical_45m_test_fixture()
        recipe["status"] = "RECIPE_ONLY_NATIVE_RUNTIME_PENDING"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pending.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(
                PermissionError,
                "runtime status does not match its architecture-resolution classification",
            ):
                weights_module.load_recipe(path, allow_test_fixture=True)

    @classmethod
    def setUpClass(cls):
        cls.torch, cls.nn, cls.functional, cls.Model = module._torch_components()

    def config(self):
        return {
            "model_type": "dreamco_local_llama",
            "vocab_size": 300,
            "hidden_size": 32,
            "intermediate_size": 64,
            "num_hidden_layers": 2,
            "num_attention_heads": 4,
            "max_position_embeddings": 16,
            "rope_theta": 10000.0,
        }

    def test_noncanonical_45m_test_fixture_instantiates_with_even_rope_head_dimension(
        self,
    ):
        from local_byte_tokenizer import LocalByteTokenizer

        recipe = noncanonical_45m_test_fixture()
        tokenizer = LocalByteTokenizer(recipe["tokenizer"]["vocab_size"])
        config = module.local_model_config(recipe, tokenizer)
        self.assertEqual(config["hidden_size"] // config["num_attention_heads"] % 2, 0)
        model = self.Model(config)
        measured = sum(parameter.numel() for parameter in model.parameters())
        trainable = sum(
            parameter.numel()
            for parameter in model.parameters()
            if parameter.requires_grad
        )
        self.assertEqual(measured, 45038208)
        self.assertEqual(trainable, measured)

    def test_forward_logits_and_causal_loss(self):
        model = self.Model(self.config())
        ids = self.torch.randint(0, 300, (2, 8), dtype=self.torch.long)
        output = model(ids, ids.clone())
        self.assertEqual(tuple(output["logits"].shape), (2, 8, 300))
        self.assertTrue(self.torch.isfinite(output["loss"]).item())

    def test_offline_bootcamp_synthetic_tokenizer_and_weight_learning(self):
        """Small CPU fixture: real BPE, real gradients, unseen sequence evaluation."""
        from local_byte_tokenizer import SPECIAL_TOKENS, LocalByteTokenizer

        from buddy.learning.byte_bpe_trainer import train_byte_bpe

        torch = self.torch
        # Owner-independent synthetic fixture; no private data or external models.
        train_text = ("ab cd ef gh ij kl mn op qr st uv wx yz " * 16).strip()
        heldout_text = "yz wx uv st qr op mn kl ij gh ef cd ab!"
        learned = train_byte_bpe([train_text.encode("utf-8")], vocab_size=280)
        vocab_size = len(learned["vocab_hex"]) + len(SPECIAL_TOKENS)
        tokenizer = LocalByteTokenizer(vocab_size, merges=learned["merges"])
        self.assertGreater(len(tokenizer.merges), 0)
        self.assertEqual(tokenizer.decode(tokenizer.encode(heldout_text)), heldout_text)
        self.assertLess(
            len(tokenizer.encode(train_text)), len(train_text.encode("utf-8"))
        )
        with tempfile.TemporaryDirectory() as tmp:
            tokenizer.save_pretrained(Path(tmp))
            payload = json.loads(
                (Path(tmp) / "tokenizer.json").read_text(encoding="utf-8")
            )
            self.assertTrue(payload["tokenizer_learned_from_corpus"])
            reloaded = LocalByteTokenizer.from_pretrained(Path(tmp))
            self.assertEqual(
                reloaded.encode(heldout_text), tokenizer.encode(heldout_text)
            )
        config = self.config()
        config["max_position_embeddings"] = 64
        config["vocab_size"] = vocab_size
        # Use deterministic small batches. Held-out sequence is never optimized.
        train_ids = tokenizer.encode(train_text, add_special_tokens=True)[:64]
        heldout_ids = tokenizer.encode(heldout_text, add_special_tokens=True)
        self.assertGreaterEqual(len(train_ids), 2)
        self.assertGreaterEqual(len(heldout_ids), 2)
        self.assertLessEqual(len(heldout_ids), 64)
        x = torch.tensor([train_ids], dtype=torch.long)
        y = torch.tensor([heldout_ids], dtype=torch.long)
        self.assertNotEqual(train_ids, heldout_ids)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(1729)
            model = self.Model(config).cpu()
            optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
            before_sha = module._model_state_sha256(model)
            with torch.no_grad():
                before_loss = model(x, x)["loss"].item()
                heldout_before = model(y, y)["loss"].item()
            for _ in range(12):
                optimizer.zero_grad()
                loss = model(x, x)["loss"]
                self.assertTrue(torch.isfinite(loss).item())
                loss.backward()
                gradients = [p.grad for p in model.parameters() if p.grad is not None]
                self.assertTrue(gradients)
                self.assertTrue(all(torch.isfinite(g).all().item() for g in gradients))
                self.assertTrue(
                    any(torch.count_nonzero(g).item() > 0 for g in gradients)
                )
                optimizer.step()
            with torch.no_grad():
                after_loss = model(x, x)["loss"].item()
                heldout_after = model(y, y)["loss"].item()
            self.assertNotEqual(before_sha, module._model_state_sha256(model))
            self.assertLess(after_loss, before_loss)
            self.assertTrue(
                torch.isfinite(torch.tensor([heldout_before, heldout_after]))
                .all()
                .item()
            )
            self.assertLess(heldout_after, heldout_before)
        # This is a synthetic learning smoke test, not a production training receipt.

    def test_context_window_is_enforced(self):
        model = self.Model(self.config())
        ids = self.torch.ones((1, 17), dtype=self.torch.long)
        with self.assertRaisesRegex(ValueError, "context window"):
            model(ids)

    def test_model_uses_tied_embedding_projection_without_duplicate_head_weights(self):
        model = self.Model(self.config())
        names = set(model.state_dict())
        self.assertIn("embed_tokens.weight", names)
        self.assertFalse(any(name.startswith("lm_head") for name in names))

    def test_native_checkpoint_load_and_greedy_generation(self):
        tokenizer_module = importlib.util.spec_from_file_location(
            "dreamco_local_tokenizer", STAGE_DIR / "local_byte_tokenizer.py"
        )
        tokenizer_module_obj = importlib.util.module_from_spec(tokenizer_module)
        tokenizer_module.loader.exec_module(tokenizer_module_obj)
        tokenizer = tokenizer_module_obj.LocalByteTokenizer(300)
        config = self.config()
        config.update(
            {
                "backend": "dreamco_native_torch",
                "huggingface_dependency": False,
                "network_access_policy": "requires_verified_isolated_namespace_for_optimizer_steps",
            }
        )
        model = self.Model(config)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkpoint = root / "checkpoint"
            tokenizer_path = root / "tokenizer"
            checkpoint.mkdir()
            tokenizer.save_pretrained(tokenizer_path)
            save_file(
                {
                    key: value.detach().cpu().contiguous()
                    for key, value in model.state_dict().items()
                },
                str(checkpoint / "model.safetensors"),
            )
            (checkpoint / "config.json").write_text(
                json.dumps(config), encoding="utf-8"
            )
            training_entries = [
                {
                    "dataset_id": "fixture-train",
                    "division_id": "DIV-TEST",
                    "category": "study_guides",
                    "license_tier": "DREAMCO_ORIGINAL",
                    "policy_decision_id": "POL-FIXTURE",
                    "sha256": "a" * 64,
                }
            ]
            training_digest = hashlib.sha256(
                json.dumps(
                    training_entries, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            ).hexdigest()
            (checkpoint / "checkpoint_manifest.json").write_text(
                json.dumps(
                    {
                        "division_id": "DIV-TEST",
                        "tokenizer_sha256": module._tokenizer_artifact_digest(
                            tokenizer_path
                        ),
                        "training_dataset_entries": training_entries,
                        "training_dataset_sha256": training_digest,
                        "checkpoint_sha256": module._checkpoint_bundle_digest(
                            checkpoint
                        ),
                        "weights_sha256": hashlib.sha256(
                            (checkpoint / "model.safetensors").read_bytes()
                        ).hexdigest(),
                    }
                ),
                encoding="utf-8",
            )
            loaded, loaded_tokenizer = module.load_local_checkpoint(
                checkpoint, tokenizer_path, expected_division_id="DIV-TEST"
            )
            prompt = self.torch.tensor(
                [[loaded_tokenizer.bos_token_id, *loaded_tokenizer.encode("Buddy")]],
                dtype=self.torch.long,
            )
            generated = loaded.generate(prompt, max_new_tokens=2, eos_token_id=None)
            self.assertEqual(generated.shape[1], prompt.shape[1] + 2)
            self.assertTrue(self.torch.equal(generated[:, : prompt.shape[1]], prompt))
            sampled = loaded.generate(
                prompt,
                max_new_tokens=2,
                do_sample=True,
                temperature=0.8,
                top_p=0.95,
                num_return_sequences=2,
            )
            self.assertEqual(sampled.shape[0], 2)

            from buddy.learning.byte_bpe_trainer import train_byte_bpe

            alternate_merges = train_byte_bpe([bytes(range(256)) * 4], vocab_size=288)[
                "merges"
            ]
            alternate_tokenizer = tokenizer_module_obj.LocalByteTokenizer(
                300, merges=alternate_merges
            )
            alternate_tokenizer.save_pretrained(tokenizer_path)
            self.assertEqual(len(alternate_tokenizer), len(tokenizer))
            with self.assertRaisesRegex(ValueError, "tokenizer SHA-256"):
                module.load_local_checkpoint(
                    checkpoint, tokenizer_path, expected_division_id="DIV-TEST"
                )

    def test_production_trainer_rejects_non_v2_recipe_before_optimizer_steps(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            self.assertRaisesRegex(PermissionError, "optimizer execution is blocked"),
        ):
            module.train_local_stage(
                "pretrain",
                {"mode": "scratch"},
                {},
                Path(temp) / "tokenizer",
                None,
                None,
                Path(temp) / "checkpoint",
            )

    def test_native_trainer_blocks_v3_until_architecture_decision_is_resolved(self):
        bundle = ROOT / "config" / "generated" / "training-recipes-120.json"
        recipe = weights_module.load_recipe(bundle, "domain_model", "commandcore")
        self.assertEqual(recipe["schema"], "dreamco.foundry.recipe.v3")
        with (
            tempfile.TemporaryDirectory() as temp,
            self.assertRaisesRegex(PermissionError, "optimizer execution is blocked"),
        ):
            module.train_local_stage(
                "pretrain",
                recipe,
                {"datasets": []},
                Path(temp) / "tokenizer",
                None,
                None,
                Path(temp) / "checkpoint",
            )

    def test_local_pretraining_smoke_writes_native_checkpoint_without_hf(self):
        tokenizer_module = importlib.util.spec_from_file_location(
            "dreamco_local_tokenizer_smoke", STAGE_DIR / "local_byte_tokenizer.py"
        )
        tokenizer_module_obj = importlib.util.module_from_spec(tokenizer_module)
        tokenizer_module.loader.exec_module(tokenizer_module_obj)
        tokenizer = tokenizer_module_obj.LocalByteTokenizer(300)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tokenizer_path = root / "tokenizer"
            tokenizer.save_pretrained(tokenizer_path)
            shard = root / "train.bin"
            validation_shard = root / "validation.bin"
            np.asarray([12, 13, 14, 15, 16, 17, 18, 19], dtype=np.uint32).tofile(shard)
            np.asarray([20, 21, 22, 23, 24, 25, 26, 27], dtype=np.uint32).tofile(
                validation_shard
            )
            recipe = {
                "run_name": "test-fixture/local-smoke",
                "division_id": "TEST-FIXTURE-DREAMDATA",
                "test_fixture_only": True,
                "canonical_masterbot": False,
                "production_eligible": False,
                "training_status": "TEST_FIXTURE_ONLY_NOT_PRODUCTION",
                "architecture": {
                    "hidden_size": 16,
                    "intermediate_size": 32,
                    "layers": 1,
                    "attention_heads": 4,
                    "parameters_target": 7408,
                },
                "packing": {"sequence_length": 8},
                "pretrain": {
                    "batch_size": 1,
                    "epochs": 1,
                    "max_steps": 1,
                    "learning_rate": 0.001,
                },
            }
            manifest = {
                "_source_manifest_sha256": "a" * 64,
                "_test_fixture_only": True,
                "datasets": [
                    {
                        "dataset_id": "toy-train",
                        "division_id": "TEST-FIXTURE-DREAMDATA",
                        "category": "general_replay",
                        "splits": ["train"],
                        "license_tier": "DREAMCO_ORIGINAL",
                        "policy_decision_id": "POL-TOY",
                        "sha256": hashlib.sha256(shard.read_bytes()).hexdigest(),
                    }
                ],
            }
            output = root / "checkpoint"
            result = module._train_local_stage_impl(
                "pretrain",
                recipe,
                manifest,
                tokenizer_path,
                {
                    "train": [{"_resolved_path": str(shard)}],
                    "validation": [{"_resolved_path": str(validation_shard)}],
                },
                None,
                output,
            )
            self.assertTrue((result / "model.safetensors").is_file())
            evidence = json.loads(
                (result / "checkpoint_manifest.json").read_text(encoding="utf-8")
            )
            with self.assertRaisesRegex(
                PermissionError, "does not match the requested lane"
            ):
                module.load_local_checkpoint(
                    result, tokenizer_path, expected_division_id="DIV-OTHER"
                )
            self.assertEqual(evidence["backend"], "dreamco_native_torch")
            self.assertEqual(
                evidence["tokenizer_sha256"],
                module._tokenizer_artifact_digest(tokenizer_path),
            )
            self.assertEqual(len(evidence["training_dataset_sha256"]), 64)
            canonical_entries = [
                {
                    "dataset_id": "toy-train",
                    "division_id": "TEST-FIXTURE-DREAMDATA",
                    "category": "general_replay",
                    "license_tier": "DREAMCO_ORIGINAL",
                    "policy_decision_id": "POL-TOY",
                    "sha256": manifest["datasets"][0]["sha256"],
                }
            ]
            release_dataset_hash = hashlib.sha256(
                json.dumps(
                    canonical_entries, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            ).hexdigest()
            self.assertEqual(evidence["training_dataset_sha256"], release_dataset_hash)
            self.assertEqual(evidence["network_access"], "not_verified")
            self.assertFalse(evidence["network_isolation_verified"])
            self.assertFalse(evidence["holdout_used_for_training"])
            self.assertEqual(evidence["validation_split"], "validation")
            self.assertTrue(
                self.torch.isfinite(
                    self.torch.tensor(evidence["validation_loss"])
                ).item()
            )
            self.assertTrue(evidence["weight_updates_started"])
            self.assertTrue(evidence["test_fixture_only"])
            self.assertFalse(evidence["canonical_masterbot"])
            self.assertFalse(evidence["production_eligible"])
            self.assertEqual(
                evidence["training_status"], "TEST_FIXTURE_ONLY_NOT_PRODUCTION"
            )
            self.assertEqual(evidence["run_name"], "test-fixture/local-smoke")
            self.assertEqual(evidence["division_id"], "TEST-FIXTURE-DREAMDATA")
            self.assertGreater(evidence["optimizer_steps"], 0)
            self.assertNotEqual(
                evidence["before_weights_sha256"], evidence["after_weights_sha256"]
            )
            self.assertGreater(evidence["changed_parameter_count"], 0)
            self.assertTrue(evidence["changed_parameter_names"])
            loss_curve = result / "loss_curve.json"
            self.assertTrue(loss_curve.is_file())
            self.assertEqual(
                evidence["loss_curve_sha256"],
                hashlib.sha256(loss_curve.read_bytes()).hexdigest(),
            )
            self.assertEqual(
                json.loads(loss_curve.read_text(encoding="utf-8"))[
                    "training_loss_points"
                ],
                evidence["training_loss_points"],
            )
            self.assertEqual(evidence["optimizer"], "AdamW")
            self.assertEqual(evidence["scheduler"], "none")
            self.assertTrue(evidence["hardware"]["device"])
            self.assertEqual(
                set(evidence["training_code_sha256"]),
                {"local_scratch_trainer.py", "train_weights.py", "guardrails.py"},
            )
            self.assertTrue(
                all(
                    len(value) == 64
                    for value in evidence["training_code_sha256"].values()
                )
            )
            self.assertIn("python", evidence["runtime_versions"])
            self.assertIn("torch", evidence["runtime_versions"])
            self.assertIn("cryptography", evidence["runtime_versions"])
            self.assertTrue(np.isfinite(evidence["training_loss"]))
            optimizer_state = result / "optimizer_state.pt"
            self.assertTrue(optimizer_state.is_file())
            self.assertEqual(
                evidence["optimizer_state_sha256"],
                hashlib.sha256(optimizer_state.read_bytes()).hexdigest(),
            )
            evaluator_spec = importlib.util.spec_from_file_location(
                "dreamco_holdout_eval_smoke", STAGE_DIR / "run_holdout_eval.py"
            )
            evaluator = importlib.util.module_from_spec(evaluator_spec)
            evaluator_spec.loader.exec_module(evaluator)
            self.assertEqual(
                evaluator.checkpoint_digest(result), evidence["checkpoint_sha256"]
            )
            self.assertEqual(
                hashlib.sha256((result / "model.safetensors").read_bytes()).hexdigest(),
                evidence["weights_sha256"],
            )

    def test_noncanonical_45m_fixture_is_non_executable_test_only(self):
        recipe = noncanonical_45m_test_fixture()
        self.assertTrue(recipe["test_fixture_only"])
        self.assertFalse(recipe["canonical_masterbot"])
        self.assertFalse(recipe["production_eligible"])
        self.assertFalse(recipe["pretrain"]["enabled"])
        self.assertFalse(recipe["sft"]["enabled"])
        self.assertEqual(
            recipe["offline_runtime"]["training_status"],
            "TEST_FIXTURE_ONLY_NOT_PRODUCTION",
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "noncanonical-fixture.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            loaded = weights_module.load_recipe(path, allow_test_fixture=True)
        self.assertEqual(
            loaded["model_id"],
            "test-fixture/noncanonical-45m-vocab512-hidden384-layers19-ffn1536",
        )
        self.assertEqual(loaded["division_id"], "DIV-TEST-NONCANONICAL-45M")
        self.assertFalse(loaded["production_eligible"])

    def test_holdout_evaluator_has_native_backend_path(self):
        source = (STAGE_DIR / "run_holdout_eval.py").read_text(encoding="utf-8")
        self.assertIn('choices=["auto", "local_torch", "transformers"]', source)
        self.assertIn("load_local_checkpoint", source)
        self.assertIn('"training_access":False', source)

    def test_local_training_module_has_no_hugging_face_imports(self):
        source = (STAGE_DIR / "local_scratch_trainer.py").read_text(encoding="utf-8")
        imports = "\\n".join(
            line.strip()
            for line in source.splitlines()
            if line.strip().startswith(("import ", "from "))
        )
        for forbidden in ("transformers", "huggingface_hub", "trl", "peft"):
            self.assertNotIn(forbidden, imports.lower())

    def test_self_play_uses_native_checkpoint_path_without_hf_by_default(self):
        source = (STAGE_DIR / "generate_self_play_rollouts.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('choices=["auto", "local_torch", "transformers"]', source)
        self.assertIn("load_local_checkpoint", source)
        self.assertIn('backend == "local_torch"', source)
        self.assertIn('"holdout_read": False', source)

    def test_local_requirements_exclude_hugging_face_packages(self):
        requirements = "\\n".join(
            line.strip()
            for line in (STAGE_DIR / "requirements-foundry-local.txt")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip() and not line.strip().startswith("#")
        ).lower()
        for forbidden in (
            "transformers",
            "tokenizers",
            "huggingface",
            "datasets",
            "trl",
            "peft",
        ):
            self.assertNotIn(forbidden, requirements)

    def test_train_weights_auto_selects_local_for_scratch(self):
        source = (STAGE_DIR / "train_weights.py").read_text(encoding="utf-8")
        self.assertIn(
            '("local_torch" if recipe.get("mode") == "scratch" else "transformers")',
            source,
        )
        self.assertIn("train_local_stage(", source)


if __name__ == "__main__":
    unittest.main()
