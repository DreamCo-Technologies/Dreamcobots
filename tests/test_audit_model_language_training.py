import importlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.learning.byte_bpe_trainer import decode, encode, train_byte_bpe
from tools.audit_model_language_training import (
    CATALOG_SCHEMA,
    RECEIPT_SCHEMA,
    build_report,
    catalog_ids,
    receipt_path,
    structural_languages,
)
from tools.verify_model_fleet_120_checkpoints import FLEET


class ModelLanguageTrainingTests(unittest.TestCase):
    def setUp(self):
        self.fleet = json.loads(FLEET.read_text())
        self.ids = ["python", "c", "cpp", "rust", "swift"]
        self.catalog = {
            "schema": CATALOG_SCHEMA,
            "language_count": len(self.ids),
            "languages": [{"id": language} for language in self.ids],
        }
        self.model = self.fleet["masterbot_models"][0]
        self.artifact = {
            "model_id": self.model["model_id"],
            "status": "STRUCTURALLY_VERIFIED_PENDING_INDEPENDENT_AUDIT",
            "checkpoint_sha256": "a" * 64,
            "tokenizer_sha256": "b" * 64,
            "training_run_id": "fixture-structural-claim",
            "dataset_manifest_sha256": "7" * 64,
        }
        self.row = {
            "language_id": "python",
            "train_dataset_sha256": "c" * 64,
            "holdout_dataset_sha256": "d" * 64,
            "initial_weights_sha256": "e" * 64,
            "final_weights_sha256": "a" * 64,
            "optimizer_receipt_sha256": "f" * 64,
            "rights_receipt_sha256": "1" * 64,
            "holdout_used_for_training": False,
            "tokenizer_fit_tokens": 100,
            "packed_train_tokens": 100,
            "optimizer_steps": 2,
        }
        self.receipt = {
            "schema": RECEIPT_SCHEMA,
            "model_id": self.model["model_id"],
            "model_version": self.model["model_version"],
            "parameter_count": self.model["parameter_count_target"],
            "catalog_sha256": "2" * 64,
            "checkpoint_sha256": "a" * 64,
            "tokenizer_sha256": "b" * 64,
            "training_run_id": "fixture-structural-claim",
            "dataset_manifest_sha256": "7" * 64,
            "test_fixture_only": False,
            "languages": [self.row],
        }

    def test_all_models_get_every_language_without_promotion(self):
        report = build_report(self.fleet, {}, self.catalog, "2" * 64)
        self.assertEqual(report["expected_model_language_pairs"], 600)
        self.assertEqual(len(report["models"]), 120)
        self.assertEqual(report["independently_verified_learning_pairs"], 0)
        self.assertTrue(
            all(len(row["missing_language_ids"]) == 5 for row in report["models"])
        )
        self.assertFalse(report["production_ready"])

    def test_structural_receipt_remains_unverified(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = receipt_path(root, self.model)
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps(self.receipt))
            report = build_report(
                self.fleet,
                {"results": [self.artifact]},
                self.catalog,
                "2" * 64,
                root=root,
            )
            self.assertEqual(report["structural_claim_pairs"], 1)
            self.assertEqual(report["independently_verified_learning_pairs"], 0)
            self.assertFalse(report["training_authorized"])

    def test_wrong_model_catalog_or_weights_and_fixture_fail(self):
        for field, wrong in (
            ("model_id", "different"),
            ("catalog_sha256", "3" * 64),
            ("checkpoint_sha256", "4" * 64),
            ("training_run_id", "wrong"),
            ("dataset_manifest_sha256", "8" * 64),
            ("test_fixture_only", True),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                structural_languages(
                    self.model,
                    self.artifact,
                    "2" * 64,
                    self.ids,
                    {**self.receipt, field: wrong},
                )

    def test_holdout_leakage_duplicate_language_and_zero_updates_fail(self):
        for change in (
            {"holdout_dataset_sha256": self.row["train_dataset_sha256"]},
            {"holdout_used_for_training": True},
            {"optimizer_steps": 0},
            {"initial_weights_sha256": self.row["final_weights_sha256"]},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                structural_languages(
                    self.model,
                    self.artifact,
                    "2" * 64,
                    self.ids,
                    {**self.receipt, "languages": [{**self.row, **change}]},
                )
        with self.assertRaises(ValueError):
            structural_languages(
                self.model,
                self.artifact,
                "2" * 64,
                self.ids,
                {**self.receipt, "languages": [self.row, self.row]},
            )

    def test_catalog_duplicate_or_path_escape_fails(self):
        with self.assertRaises(ValueError):
            catalog_ids({**self.catalog, "languages": [{"id": "python"}] * 5})
        with self.assertRaises(ValueError):
            receipt_path(
                Path("/tmp"),
                {
                    **self.model,
                    "artifacts": {"root": "artifacts/model-fleet/../../secret"},
                },
            )

    def test_native_corpus_and_packer_preserve_code_case_indentation_and_unicode(self):
        trainer = importlib.import_module("stages.05_model_foundry.train_tokenizer")
        packer = importlib.import_module("stages.05_model_foundry.pack_tokens")
        source = "def Add(é):\n    if é:\n        return É\n"
        rows = [{"content": source}, {"content": source.lower()}, {"content": source}]
        with patch.object(trainer, "iter_authorized_records", return_value=iter(rows)):
            corpus = list(trainer.corpus({}))
        self.assertEqual(corpus, [source, source.lower()])
        self.assertEqual(packer._record_text(rows[0]), source)
        tokenizer = importlib.import_module(
            "stages.05_model_foundry.local_byte_tokenizer"
        ).LocalByteTokenizer(268)
        tokens = packer._token_pool(rows, tokenizer)
        expected = tokenizer.encode(source) + [tokenizer.eos_token_id]
        expected += tokenizer.encode(source.lower()) + [tokenizer.eos_token_id]
        self.assertEqual(tokens, expected)
        self.assertEqual(tokenizer.decode(tokenizer.encode(source)), source)

    def test_actual_offline_tokenizer_fit_on_five_original_code_samples(self):
        samples = [
            "def add(a, b): return a + b",
            "int add(int a,int b){return a+b;}",
            "auto add(int a,int b){return a+b;}",
            "fn add(a:i32,b:i32)->i32{a+b}",
            "func add(_ a:Int,_ b:Int)->Int{a+b}",
        ]
        trained = train_byte_bpe([sample.encode() for sample in samples], 300)
        self.assertGreater(len(trained["merges"]), 0)
        for sample in samples:
            self.assertEqual(decode(encode(sample, trained)), sample)


if __name__ == "__main__":
    unittest.main()
