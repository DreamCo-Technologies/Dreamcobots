import importlib
import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "stages/05_model_foundry/local_byte_tokenizer.py"
spec = importlib.util.spec_from_file_location("dreamco_local_byte_tokenizer", MODULE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
LocalByteTokenizer = module.LocalByteTokenizer


TRAINER = importlib.import_module("stages.05_model_foundry.train_tokenizer")


class LocalByteTokenizerTests(unittest.TestCase):
    def test_tokenizer_lineage_helpers_keep_train_and_holdout_rights_separate(self):
        manifest = {"datasets": [
            {"dataset_id": "train-a", "division_id": "DIV-01", "category": "study_guides",
             "sha256": "a" * 64, "license_tier": "DREAMCO_ORIGINAL", "policy_decision_id": "POL-TRAIN"},
            {"dataset_id": "holdout-a", "division_id": "DIV-01", "category": "holdout_benchmarks",
             "sha256": "b" * 64, "license_tier": "DREAMCO_ORIGINAL", "policy_decision_id": "POL-HOLDOUT"},
            {"dataset_id": "other-lane", "division_id": "DIV-02", "category": "study_guides",
             "sha256": "c" * 64, "license_tier": "DREAMCO_ORIGINAL", "policy_decision_id": "POL-OTHER"},
        ]}
        training = TRAINER._dataset_lineage(
            manifest, "DIV-01", {"study_guides", "verified_trajectories", "general_replay"}
        )
        holdout = TRAINER._dataset_lineage(manifest, "DIV-01", {"holdout_benchmarks"})
        self.assertEqual([row["dataset_id"] for row in training], ["train-a"])
        self.assertEqual([row["dataset_id"] for row in holdout], ["holdout-a"])
        self.assertNotEqual(training[0]["policy_decision_id"], holdout[0]["policy_decision_id"])

    def test_holdout_budget_is_checked_before_tokenizer_allocation(self):
        from unittest.mock import patch

        class RejectingTokenizer:
            def encode(self, text):
                raise AssertionError("over-budget holdout must not be tokenized")

        with patch.object(TRAINER, "corpus", return_value=iter(["x" * 8])):
            with self.assertRaisesRegex(ValueError, "private holdout exceeds the signed tokenizer evaluation budget"):
                TRAINER._evaluate_holdout(
                    RejectingTokenizer(), {"datasets": []}, "DIV-01", 4
                )

    def test_tokenizer_artifact_hashes_are_complete_and_deterministic(self):
        tokenizer = LocalByteTokenizer(512)
        with tempfile.TemporaryDirectory() as tmp:
            tokenizer.save_pretrained(Path(tmp))
            hashes = TRAINER._tokenizer_file_hashes(Path(tmp))
            self.assertIn("tokenizer.json", hashes)
            self.assertIn("tokenizer_config.json", hashes)
            self.assertEqual(len(TRAINER._artifact_digest(hashes)), 64)
            self.assertEqual(TRAINER._artifact_digest(hashes), TRAINER._artifact_digest(dict(reversed(list(hashes.items())))))
        code_hashes = TRAINER._training_code_hashes()
        self.assertEqual(set(code_hashes), {"train_tokenizer.py", "local_byte_tokenizer.py", "byte_bpe_trainer.py"})
        self.assertTrue(all(len(value) == 64 for value in code_hashes.values()))
        self.assertIn("python", TRAINER._runtime_versions())
        self.assertIn("cryptography", TRAINER._runtime_versions())

    def test_utf8_round_trip_and_special_tokens(self):
        tokenizer = LocalByteTokenizer(32000)
        text = "Hello, 世界! <|assistant|> teach-back"
        ids = tokenizer.encode(text)
        self.assertEqual(tokenizer.decode(ids), text)
        self.assertIn(tokenizer.special_to_id["<|assistant|>"], ids)
        self.assertEqual(tokenizer.encode("Buddy", add_special_tokens=True)[0], tokenizer.bos_token_id)
        self.assertEqual(tokenizer.encode("Buddy", add_special_tokens=True)[-1], tokenizer.eos_token_id)

    def test_saved_artifact_reloads_with_identical_ids(self):
        tokenizer = LocalByteTokenizer(4096)
        with tempfile.TemporaryDirectory() as tmp:
            tokenizer.save_pretrained(Path(tmp))
            loaded = LocalByteTokenizer.from_pretrained(Path(tmp))
            self.assertEqual(len(loaded), 4096)
            self.assertEqual(loaded.encode("DreamCo <|tool_call|> <|domain_token_00000|>"), tokenizer.encode("DreamCo <|tool_call|> <|domain_token_00000|>"))

    def test_reserved_vocabulary_tokens_round_trip(self):
        tokenizer = LocalByteTokenizer(512)
        token = "<|domain_token_00243|>"
        self.assertEqual(tokenizer.decode(tokenizer.encode(token)), token)
        self.assertEqual(len(tokenizer.reserved_to_id), 244)

    def test_rejects_vocab_smaller_than_special_tokens_and_byte_alphabet(self):
        with self.assertRaises(ValueError):
            LocalByteTokenizer(128)


    def test_scratch_tokenizer_defaults_to_native_backend(self):
        trainer = (MODULE.parents[0] / "train_tokenizer.py").read_text(encoding="utf-8")
        self.assertIn('choices=["local_byte", "huggingface"], default="local_byte"', trainer)
        self.assertIn('default=512', trainer)
        self.assertIn("require_network_namespace_isolation", trainer)
        self.assertIn('"tokenizer_learned_from_corpus": True', trainer)
        self.assertIn('"backend": "dreamco_local_byte"', trainer)

    def test_corpus_trained_bpe_merges_preserve_utf8_and_round_trip(self):
        from buddy.learning.byte_bpe_trainer import train_byte_bpe
        terms = ["dreamco", "buddy", "assistant", "repository", "tokenizer", "training", "numpy", "verified"]
        rows = [f"{terms[index % len(terms)]} {terms[(index * 3 + 1) % len(terms)]} {index:04d}".encode("utf-8") for index in range(120)]
        learned = train_byte_bpe(rows + rows, vocab_size=300)
        self.assertEqual(learned["vocab_size"], 300)
        self.assertEqual(len(learned["merges"]), 44)
        tokenizer = LocalByteTokenizer(312, merges=learned["merges"])
        sample = "dreamco buddy — tokenizer 🚀"
        encoded = tokenizer.encode(sample)
        self.assertLess(len(encoded), len(sample.encode("utf-8")))
        self.assertEqual(tokenizer.decode(encoded), sample)
        self.assertEqual(tokenizer.decode(tokenizer.encode(sample, add_special_tokens=True), skip_special_tokens=True), sample)

    def test_corpus_trained_bpe_artifact_saves_and_reloads_exact_ids(self):
        from buddy.learning.byte_bpe_trainer import train_byte_bpe
        rows = [("dreamco buddy assistant training workflow " + str(index)).encode("utf-8") for index in range(100)]
        learned = train_byte_bpe(rows + rows, vocab_size=300)
        tokenizer = LocalByteTokenizer(312, merges=learned["merges"])
        with tempfile.TemporaryDirectory() as tmp:
            tokenizer.save_pretrained(Path(tmp))
            payload = __import__("json").loads((Path(tmp) / "tokenizer.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], "dreamco.local_byte_tokenizer.v3")
            self.assertTrue(payload["tokenizer_learned_from_corpus"])
            loaded = LocalByteTokenizer.from_pretrained(Path(tmp))
            text = "DreamCo's learned byte-BPE tokenizer"
            self.assertEqual(loaded.encode(text), tokenizer.encode(text))
            self.assertEqual(loaded.decode(loaded.encode(text)), text)
            self.assertEqual(len(loaded), 312)

    def test_packer_loads_native_artifact_before_optional_transformers(self):
        packer = (MODULE.parents[0] / "pack_tokens.py").read_text(encoding="utf-8")
        self.assertIn('tokenizer_schema in {"dreamco.local_byte_tokenizer.v2", "dreamco.local_byte_tokenizer.v3"}', packer)
        self.assertIn("from transformers import AutoTokenizer", packer)
        self.assertIn("LocalByteTokenizer.from_pretrained(args.tokenizer)", packer)

    def test_implementation_has_no_hugging_face_or_tokenizers_imports(self):
        source = MODULE.read_text(encoding="utf-8")
        imports = "\\n".join(line.strip() for line in source.splitlines() if line.strip().startswith(("import ", "from ")))
        for forbidden in ("transformers", "huggingface_hub", "tokenizers"):
            self.assertNotIn(forbidden, imports.lower())


if __name__ == "__main__":
    unittest.main()
