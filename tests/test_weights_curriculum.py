import json
import tempfile
import unittest
from pathlib import Path

from scripts.generate_weights_curriculum import RECORDS, build_curriculum


class WeightsCurriculumTests(unittest.TestCase):
    def test_curriculum_is_generated_but_not_auto_certified(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "model_weights_mastery.jsonl"
            result = build_curriculum(output)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(result["records_written"], 6)
            self.assertEqual(result["training_eligible_records"], 0)
            self.assertEqual(len(rows), 6)
            self.assertTrue(all(row["training_eligible"] is False for row in rows))
            self.assertTrue(all(row["review_state"] == "PENDING_OWNER_REVIEW" for row in rows))

    def test_curriculum_ids_are_unique(self):
        ids = [row["record_id"] for row in RECORDS]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
