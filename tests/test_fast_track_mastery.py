from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.fast_track_mastery import FastTrackMasteryEngine, SOURCE_DIRS, main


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

    def test_default_sources_include_repository_drop_folders(self):
        for folder in ("books", "videos", "transcripts", "bootcamp", "curriculum"):
            self.assertIn(folder, SOURCE_DIRS)

    def test_unknown_rights_content_is_omitted_from_persisted_public_index(self):
        self.write_rows("books/guide.jsonl", [
            {"title": "unknown guide", "content": "copyrighted source text", "split": "retrieval_only"}
        ])
        engine = FastTrackMasteryEngine(self.root, ("books",))
        engine.ingest()
        engine.train()
        output_dir = self.root / "artifacts/fast_track_brain"
        evidence_path = self.root / "evidence/mastery.json"
        engine.write_outputs(output_dir, evidence_path, engine.certify(minimum_holdout=1))
        indexed = json.loads((output_dir / "knowledge_index.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(indexed["rights_status"], "unknown")
        self.assertFalse(indexed["training_eligible"])
        self.assertTrue(indexed["content_omitted"])
        self.assertNotIn("text", indexed)
        self.assertNotIn("payload", indexed)
        self.assertEqual(len(indexed["content_sha256"]), 64)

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
        self.assertEqual(engine.routers["primary_route"].total_docs, 2)
        self.assertEqual(len(engine.holdout_rows["primary_route"]), 2)

    def test_cross_split_duplicate_content_blocks_certification(self):
        row = {"prompt": "same exact model-visible request", "target_route": "alpha",
               "split": "train", "license": "DREAMCO_GENERATED_INTERNAL"}
        holdout = {**row, "split": "holdout"}
        self.write_rows("data/curriculum/leak.jsonl", [row, holdout])
        engine = FastTrackMasteryEngine(self.root, ("data/curriculum",))
        engine.ingest()
        engine.train()
        report = engine.certify(minimum_holdout=1)
        self.assertEqual(len(engine.train_rows["primary_route"]), 1)
        self.assertEqual(len(engine.holdout_rows["primary_route"]), 0)
        self.assertEqual(report["status"], "NOT_CERTIFIED")
        self.assertIn("cross_split_content_overlap", report["failure_reasons"])
        self.assertEqual(len(report["split_leakage"]), 1)

    def test_train_and_holdout_use_target_independent_features(self):
        rows = [
            {"prompt": "database query", "target_route": "alpha", "split": "train",
             "license": "DREAMCO_GENERATED_INTERNAL"},
            {"prompt": "visual scene", "target_route": "beta", "split": "train",
             "license": "DREAMCO_GENERATED_INTERNAL"},
            {"prompt": "database report", "target_route": "alpha", "split": "holdout",
             "license": "DREAMCO_GENERATED_INTERNAL"},
            {"prompt": "visual portrait", "target_route": "beta", "split": "holdout",
             "license": "DREAMCO_GENERATED_INTERNAL"},
        ]
        self.write_rows("data/curriculum/target-independent.jsonl", rows)
        engine = FastTrackMasteryEngine(self.root, ("data/curriculum",))
        engine.ingest()
        self.assertEqual({text for text, _ in engine.train_rows["primary_route"]},
                         {"database query", "visual scene"})
        self.assertEqual({text for text, _ in engine.holdout_rows["primary_route"]},
                         {"database report", "visual portrait"})

    def test_pipeline_exceptions_are_distinct_from_expected_non_certification(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(FastTrackMasteryEngine, "ingest", side_effect=RuntimeError("synthetic failure")):
                result = main(["--root", str(root), "--output-dir", "out", "--evidence", "evidence.json"])
            self.assertEqual(result, 2)
            evidence = json.loads((root / "evidence.json").read_text(encoding="utf-8"))
            self.assertEqual(evidence["status"], "PIPELINE_ERROR")
            self.assertIn("pipeline_exception", evidence["failure_reasons"])

    def test_workflow_self_triggers_and_owner_approved_failure_is_blocking(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/dreamco-fast-track-mastery.yml").read_text()
        self.assertIn('".github/workflows/dreamco-fast-track-mastery.yml"', workflow)
        self.assertIn('if [ "$OWNER_APPROVED" = "true" ]; then', workflow)
        self.assertIn('exit 1', workflow)

    def test_unknown_rights_are_indexed_but_not_trained(self):
        self.write_rows("resources/unknown.jsonl", [
            {"prompt": "housing resource route", "target_route": "housing", "split": "train"}
        ])
        engine = FastTrackMasteryEngine(self.root, ("resources",))
        engine.ingest()
        engine.train()
        self.assertEqual(sum(router.total_docs for router in engine.routers.values()), 0)
        self.assertEqual(engine.unknown_rights_count, 1)
        self.assertTrue(engine.retrieve("housing resource"))

    def test_restricted_records_are_excluded(self):
        self.write_rows("resources/restricted.jsonl", [
            {"prompt": "restricted course", "target_route": "private", "split": "train", "rights_status": "restricted"}
        ])
        engine = FastTrackMasteryEngine(self.root, ("resources",))
        self.assertEqual(engine.ingest(), 0)
        self.assertEqual(engine.restricted_count, 1)


    def test_trains_separate_execution_mode_and_division_heads(self):
        rows = []
        for split in ("train", "holdout"):
            for division, mode, prompt in (
                ("North", "AI_LEAD", "analyse software service"),
                ("South", "HUMAN_LEAD", "inspect physical facility"),
            ):
                split_prompt = prompt if split == "train" else prompt + " for independent holdout assessment"
                rows.append({
                    "prompt": split_prompt,
                    "division": division,
                    "execution_mode": mode,
                    "split": split,
                    "license": "DREAMCO_GENERATED_INTERNAL",
                })
        self.write_rows("data/curriculum/multihead.jsonl", rows)
        engine = FastTrackMasteryEngine(self.root, ("data/curriculum",))
        engine.ingest()
        engine.train()
        self.assertIn("execution_mode", engine.routers)
        self.assertIn("division", engine.routers)
        self.assertEqual(len(engine.holdout_rows["execution_mode"]), 2)
        self.assertEqual(len(engine.holdout_rows["division"]), 2)

    def test_certification_fails_closed_without_holdout(self):
        self.write_rows("data/curriculum/train.jsonl", [
            {"prompt": "alpha task", "target_route": "alpha", "split": "train", "license": "DREAMCO_GENERATED_INTERNAL"}
        ])
        engine = FastTrackMasteryEngine(self.root, ("data/curriculum",))
        engine.ingest()
        engine.train()
        report = engine.certify(minimum_holdout=1)
        self.assertEqual(report["status"], "NOT_CERTIFIED")
        self.assertTrue(any("insufficient_independent_holdout" in reason for reason in report["failure_reasons"]))


if __name__ == "__main__":
    unittest.main()
