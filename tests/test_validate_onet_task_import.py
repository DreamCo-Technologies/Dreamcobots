from __future__ import annotations
import csv, json, tempfile, unittest
from pathlib import Path
from tools.import_onet_task_statements import REQUIRED_COLUMNS, import_tasks
from tools.validate_onet_task_import import validate_import


class ONetImportValidationTests(unittest.TestCase):
    def write_source(self, path: Path) -> None:
        row = {
            "O*NET-SOC Code": "15-1252.00", "Title": "Software Developers",
            "Task ID": "12345", "Task": "Analyze user needs and develop software solutions.",
            "Task Type": "Core", "Date": "08/2026", "Domain Source": "Incumbent",
        }
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(REQUIRED_COLUMNS))
            writer.writeheader()
            writer.writerow(row)

    def test_valid_snapshot_stays_unmapped_and_training_ineligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, candidates, index = root / "source.csv", root / "candidates.jsonl", root / "index.json"
            self.write_source(source)
            import_tasks(source, candidates, "31.0", index, expected_count=1)
            result = validate_import(index, candidates, expected_release="31.0", expected_count=1)
            self.assertEqual(result["status"], "SOURCE_SNAPSHOT_VERIFIED_MAPPING_PENDING")
            self.assertEqual(result["task_count"], 1)
            self.assertEqual(result["masterbot_lane_mappings"], 0)
            self.assertEqual(result["execution_tier_assignments"], 0)
            self.assertEqual(result["training_eligible_count"], 0)
            self.assertFalse(result["graduation_claimed"])

    def test_incomplete_source_count_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, candidates, index = root / "source.csv", root / "candidates.jsonl", root / "index.json"
            self.write_source(source)
            import_tasks(source, candidates, "31.0", index, expected_count=2)
            with self.assertRaisesRegex(ValueError, "inventory is not complete"):
                validate_import(index, candidates, expected_release="31.0", expected_count=2)

    def test_tampered_candidate_cannot_enable_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, candidates, index = root / "source.csv", root / "candidates.jsonl", root / "index.json"
            self.write_source(source)
            import_tasks(source, candidates, "31.0", index, expected_count=1)
            row = json.loads(candidates.read_text(encoding="utf-8").splitlines()[0])
            row["dreamco_mapping"]["training_eligible"] = True
            candidates.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unexpectedly enabled"):
                validate_import(index, candidates, expected_release="31.0", expected_count=1)

    def test_tampered_candidate_text_cannot_diverge_from_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, candidates, index = root / "source.csv", root / "candidates.jsonl", root / "index.json"
            self.write_source(source)
            import_tasks(source, candidates, "31.0", index, expected_count=1)
            row = json.loads(candidates.read_text(encoding="utf-8").splitlines()[0])
            row["task_statement"] = "Tampered task text."
            row["title"] = "Tampered task text."
            candidates.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "candidate task content does not match index"):
                validate_import(index, candidates, expected_release="31.0", expected_count=1)

    def test_tampered_index_cannot_assign_lane_or_tier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, candidates, index = root / "source.csv", root / "candidates.jsonl", root / "index.json"
            self.write_source(source)
            import_tasks(source, candidates, "31.0", index, expected_count=1)
            document = json.loads(index.read_text(encoding="utf-8"))
            document["tasks"][0]["dreamco_mapping"]["masterbot_lane_id"] = 1
            index.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must remain unmapped"):
                validate_import(index, candidates, expected_release="31.0", expected_count=1)


if __name__ == "__main__":
    unittest.main()
