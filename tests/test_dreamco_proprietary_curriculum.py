"""Contract tests for the owner-asserted DreamCo curriculum draft JSONL."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/bootcamp/dreamco_proprietary_curriculum.jsonl"


class TestDreamCoProprietaryCurriculum(unittest.TestCase):
    def test_dataset_has_six_unique_well_formed_drafts(self):
        rows = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(rows), 6)
        ids = [row["id"] for row in rows]
        self.assertEqual(len(ids), len(set(ids)))
        for row in rows:
            for field in ("division", "title", "instruction", "starter_code", "target_solution", "rubric"):
                self.assertIsInstance(row.get(field), str)
                self.assertTrue(row[field].strip(), f"{row.get('id')} missing {field}")
            self.assertEqual(row["ip_owner"], "DreamCo-Technologies")
            self.assertEqual(row["license"], "PROPRIETARY")
            self.assertEqual(row["provenance_status"], "owner_asserted_pending_independent_review")
            self.assertIs(row["training_eligible"], False)
            compile(row["target_solution"], f"<{row['id']}>", "exec")


if __name__ == "__main__":
    unittest.main()
