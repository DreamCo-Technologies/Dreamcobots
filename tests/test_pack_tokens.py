import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
STAGE_DIR = ROOT / "stages/05_model_foundry"
sys.path.insert(0, str(STAGE_DIR))

import pack_tokens
from local_byte_tokenizer import LocalByteTokenizer


class FakeTokenizer:
    eos_token_id = 2

    def encode(self, text, add_special_tokens=False):
        return [ord(char) % 255 for char in text]


class PackTokensTests(unittest.TestCase):
    def test_single_source_lane_renormalizes_category_mix(self):
        weights = pack_tokens._active_category_weights(
            {"study_guides": [1, 2, 3]},
            {"study_guides": 60, "verified_trajectories": 25, "general_replay": 15},
        )
        self.assertEqual(weights, {"study_guides": 100.0})

    def test_available_categories_keep_relative_mix(self):
        weights = pack_tokens._active_category_weights(
            {"study_guides": [1], "general_replay": [2]},
            {"study_guides": 60, "verified_trajectories": 25, "general_replay": 15},
        )
        self.assertEqual(weights, {"study_guides": 80.0, "general_replay": 20.0})

    def test_token_budget_covers_train_and_validation(self):
        train, validation = pack_tokens._budget_sequence_counts(100, 50, 8, 40)
        self.assertEqual((train, validation), (4, 1))
        with self.assertRaisesRegex(ValueError, "one train and one validation"):
            pack_tokens._budget_sequence_counts(100, 50, 8, 8)

    def test_record_text_preserves_messages(self):
        row = {
            "messages": [
                {"role": "user", "content": "Hello   WORLD"},
                {"role": "assistant", "content": "Done"},
            ]
        }
        self.assertEqual(
            pack_tokens._record_text(row), "<|user|> Hello   WORLD\n<|assistant|> Done"
        )

    def test_token_pool_deduplicates_exact_records_and_appends_eos(self):
        tokens = pack_tokens._token_pool(
            [
                {"text": "Hello   World"},
                {"text": "hello world"},
                {"text": "Next"},
                {"text": "Next"},
            ],
            FakeTokenizer(),
        )
        self.assertEqual(tokens.count(FakeTokenizer.eos_token_id), 3)

    def test_write_shard_emits_hashable_index_and_exact_sequence_count(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entry = pack_tokens._write_shard(
                [1, 2, 3, 4, 5, 6, 7, 8, 9], root, "train", 4
            )
            self.assertEqual(entry["tokens"], 8)
            self.assertEqual(entry["sequences"], 2)
            index = json.loads((root / entry["index_file"]).read_text(encoding="utf-8"))
            self.assertEqual(index["sequence_length"], 4)
            self.assertEqual(index["sequence_count"], 2)
            self.assertEqual(index["token_count"], 8)

    def test_main_packs_single_available_category_under_signed_total_budget(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "source-manifest.json"
            manifest.write_text("{}", encoding="utf-8")
            tokenizer_dir = root / "tokenizer"
            LocalByteTokenizer(268).save_pretrained(tokenizer_dir)
            output = root / "shards"
            requested_splits = []

            def fake_records(_manifest, *, categories, splits, division_id=None):
                self.assertEqual(division_id, "DIV-01-SOFTWARE-ENG")
                category = next(iter(categories))
                split = next(iter(splits))
                requested_splits.append(split)
                if category != "study_guides":
                    return []
                if split == "train":
                    return [
                        {"text": f"training lesson {index}", "_split": "train"}
                        for index in range(4)
                    ]
                if split == "validation":
                    return [
                        {"text": f"validation lesson {index}", "_split": "validation"}
                        for index in range(3)
                    ]
                return []

            argv = [
                "pack_tokens.py",
                "--manifest",
                str(manifest),
                "--signature",
                str(root / "manifest.sig"),
                "--public-key",
                str(root / "public.pem"),
                "--tokenizer",
                str(tokenizer_dir),
                "--output",
                str(output),
                "--sequence-length",
                "8",
                "--shard-size-tokens",
                "16",
                "--run-ticket",
                str(root / "ticket.json"),
                "--run-ticket-signature",
                str(root / "ticket.sig"),
                "--run-ticket-public-key",
                str(root / "ticket-public.pem"),
                "--expected-commit-sha",
                "a" * 40,
                "--model-id",
                "dreamco/software-engineering-mini",
                "--division-id",
                "DIV-01-SOFTWARE-ENG",
                "--backbone-id",
                "dreamco-scratch-llama",
                "--backbone-revision",
                "b" * 40,
                "--max-token-budget",
                "32",
            ]
            with (
                patch.object(sys, "argv", argv),
                patch.object(pack_tokens, "verify_signed_manifest", return_value={}),
                patch.object(pack_tokens, "verify_run_ticket", return_value={}),
                patch.object(
                    pack_tokens, "iter_authorized_records", side_effect=fake_records
                ),
                patch.object(
                    pack_tokens,
                    "require_network_namespace_isolation",
                    return_value=None,
                ),
                patch.object(
                    pack_tokens, "require_division_tokenizer", return_value={}
                ),
            ):
                pack_tokens.main()

            report = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(report["mix_percent"], {"study_guides": 100.0})
            self.assertEqual(
                report["excluded_categories"],
                ["verified_trajectories", "general_replay"],
            )
            self.assertEqual(report["training_tokens"], 24)
            self.assertEqual(report["validation_tokens"], 8)
            self.assertEqual(report["total_tokens"], 32)
            self.assertEqual(report["max_token_budget"], 32)
            self.assertEqual(report["excluded_splits"], ["test", "holdout"])
            self.assertEqual(set(requested_splits), {"train", "validation"})

    def test_write_shard_refuses_incomplete_sequence(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertIsNone(
                pack_tokens._write_shard([1, 2, 3], Path(temp), "train", 4)
            )


if __name__ == "__main__":
    unittest.main()
