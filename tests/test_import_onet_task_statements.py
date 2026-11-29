from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from tools.import_onet_task_statements import REQUIRED_COLUMNS, import_tasks


class ONetTaskImportTests(unittest.TestCase):
    def _write_csv(self, path: Path, rows: list[dict[str, str]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(REQUIRED_COLUMNS))
            writer.writeheader()
            writer.writerows(rows)

    def test_import_preserves_provenance_and_leaves_tier_unassigned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "Task Statements.csv"
            output = root / "tasks.jsonl"
            self._write_csv(source, [{
                "O*NET-SOC Code": "15-1252.00",
                "Title": "Software Developers",
                "Task ID": "12345",
                "Task": "Analyze user needs and develop software solutions.",
                "Task Type": "Core",
                "Date": "08/2026",
                "Domain Source": "Incumbent",
            }])
            index = root / "data/onet-task-index.json"
            report = import_tasks(source, output, "31.0", index, expected_count=1)
            import json
            record = json.loads(output.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(report["imported_task_count"], 1)
            self.assertTrue(report["index_complete"])
            index_doc = json.loads(index.read_text(encoding="utf-8"))
            self.assertTrue(index_doc["inventory"]["complete"])
            self.assertEqual(index_doc["tasks"][0]["task_id"], "12345")
            self.assertEqual(index_doc["tasks"][0]["onet_release"], "31.0")
            self.assertEqual(record["source"]["license"], "CC BY 4.0")
            self.assertEqual(record["source"]["rights_review_status"], "approved")
            self.assertEqual(record["source"]["occupation_code"], "15-1252.00")
            self.assertEqual(record["dreamco_mapping"]["execution_tier"], None)
            self.assertFalse(record["dreamco_mapping"]["training_eligible"])
            self.assertIn("USDOL/ETA", record["source"]["attribution"])
            self.assertEqual(len(record["source"]["source_file_sha256"]), 64)

    def test_duplicate_occupation_task_key_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "tasks.csv"
            output = root / "tasks.jsonl"
            row = {
                "O*NET-SOC Code": "15-1252.00",
                "Title": "Software Developers",
                "Task ID": "12345",
                "Task": "Analyze user needs.",
                "Task Type": "Core",
                "Date": "08/2026",
                "Domain Source": "Incumbent",
            }
            self._write_csv(source, [row, row])
            with self.assertRaises(ValueError):
                import_tasks(source, output)

    def test_missing_required_column_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "tasks.csv"
            output = root / "tasks.jsonl"
            source.write_text("O*NET-SOC Code,Task\n15-1252.00,Do work\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                import_tasks(source, output)


if __name__ == "__main__":
    unittest.main()
