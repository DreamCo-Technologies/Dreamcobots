import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE_DIR = ROOT / "stages/05_model_foundry"
sys.path.insert(0, str(STAGE_DIR))

import pack_tokens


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

    def test_record_text_normalizes_messages(self):
        row = {"messages": [
            {"role": "user", "content": "Hello   WORLD"},
            {"role": "assistant", "content": "Done"},
        ]}
        self.assertEqual(pack_tokens._record_text(row), "<|user|> Hello WORLD <|assistant|> Done".casefold())

    def test_token_pool_deduplicates_normalized_records_and_appends_eos(self):
        tokens = pack_tokens._token_pool(
            [{"text": "Hello   World"}, {"text": "hello world"}, {"text": "Next"}],
            FakeTokenizer(),
        )
        self.assertEqual(tokens.count(FakeTokenizer.eos_token_id), 2)

    def test_write_shard_emits_hashable_index_and_exact_sequence_count(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entry = pack_tokens._write_shard([1, 2, 3, 4, 5, 6, 7, 8, 9], root, "train", 4)
            self.assertEqual(entry["tokens"], 8)
            self.assertEqual(entry["sequences"], 2)
            index = json.loads((root / entry["index_file"]).read_text(encoding="utf-8"))
            self.assertEqual(index["sequence_length"], 4)
            self.assertEqual(index["sequence_count"], 2)
            self.assertEqual(index["token_count"], 8)

    def test_write_shard_refuses_incomplete_sequence(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertIsNone(pack_tokens._write_shard([1, 2, 3], Path(temp), "train", 4))


if __name__ == "__main__":
    unittest.main()
