from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from scripts.fast_track_mastery import FastTrackMasteryEngine


class FastTrackMasteryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "data/curriculum").mkdir(parents=True)
        (self.root / "resources").mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def write_rows(self, path, rows):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")

    def test_deduplicates_and_preserves_source_provenance(self):
        row = {"prompt": "alpha operations task", "target_route": "alpha",
               "split": "train", "license": "DREAMCO_GENERATED_INTERNAL"}
        self.write_rows("data/curriculum/a.jsonl", [row])
        self.write_rows("resources/b.jsonl", [row])
        engine = FastTrackMasteryEngine(self.root, ("data/curriculum", "resources"))
        self.assertEqual(engine.ingest(), 1)
        self.assertEqual(len(next(iter(engine.records.values()))["source_files"]), 2)

    def test_holdout_never_fits_router(self):
        rows = [
            {"prompt": "alpha database query", "target_route": "alpha", "split": "train", "license": "DREAMCO_GENERATED_INTERNAL"},
            {"prompt": "beta visual image", "target_route": "beta", "split": "train", "license": "DREAMCO_GENERATED_INTERNAL"},
            {"prompt": "alpha database report", "target_route": "alpha", "split": "holdout", "license": "DREAMCO_GENERATED_INTERNAL"},
            {"prompt": "beta visual scene", "target_route": "beta", "split": "holdout", "license": "DREAMCO_GENERATED_INTERNAL"},
        ]
        self.write_rows("data/curriculum/data.jsonl", rows)
        engine = FastTrackMasteryEngine(self.root, ("data/curriculum",))
        engine.ingest()
        engine.train()
        self.assertEqual(engine.router.total_docs, 2)
        self.assertEqual(len(engine.holdout_rows), 2)

    def test_unknown_rights_are_indexed_but_not_trained(self):
        self.write_rows("resources/unknown.jsonl", [
            {"prompt": "housing resource route", "target_route": "housing", "split": "train"}
        ])
        engine = FastTrackMasteryEngine(self.root, ("resources",))
        engine.ingest()
        engine.train()
        self.assertEqual(engine.router.total_docs, 0)
        self.assertEqual(engine.unknown_rights_count, 1)
        self.assertTrue(engine.retrieve("housing resource"))

    def test_restricted_records_are_excluded(self):
        self.write_rows("resources/restricted.jsonl", [
            {"prompt": "restricted course", "target_route": "private", "split": "train", "rights_status": "restricted"}
        ])
        engine = FastTrackMasteryEngine(self.root, ("resources",))
        self.assertEqual(engine.ingest(), 0)
        self.assertEqual(engine.restricted_count, 1)

    def test_certification_fails_closed_without_holdout(self):
        self.write_rows("data/curriculum/train.jsonl", [
            {"prompt": "alpha task", "target_route": "alpha", "split": "train", "license": "DREAMCO_GENERATED_INTERNAL"}
        ])
        engine = FastTrackMasteryEngine(self.root, ("data/curriculum",))
        engine.ingest()
        engine.train()
        report = engine.certify(minimum_holdout=1)
        self.assertEqual(report["status"], "NOT_CERTIFIED")
        self.assertIn("insufficient_independent_holdout", report["failure_reasons"])


if __name__ == "__main__":
    unittest.main()
