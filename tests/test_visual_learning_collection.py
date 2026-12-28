import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.validate_visual_learning_collection import (
    DEFAULT_DIVISIONS, DEFAULT_SCHOOLS, ROOT, validate_collection,
)


class VisualLearningCollectionTests(unittest.TestCase):
    def _fixture(self, root: Path, topic: str = "hydraulic_power") -> Path:
        folder = root / "engineering_and_skilled_trades" / topic
        folder.mkdir(parents=True)
        asset = folder / "lesson.svg"
        asset.write_text('<svg xmlns="http://www.w3.org/2000/svg"><title>lesson</title></svg>', encoding="utf-8")
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()
        entry = {
            "schema": "dreamco.visual_learning_collection_entry.v1",
            "entry_id": "DBC-VIS-TEST-001",
            "title": "Test visual lesson",
            "topic": topic,
            "created_at": "2026-12-06",
            "school": {
                "id": "engineering_and_skilled_trades",
                "name": "Engineering and Skilled Trades",
                "mapping_status": "canonical_school_id_verified_division_mapping_pending",
            },
            "division_routes": [{"id": 34, "name": "DreamMaintenance", "role": "proposed_primary"}],
            "novelty": {
                "repository_search_performed": True,
                "search_terms": ["test topic"],
                "dedicated_visual_lesson_found": False,
                "status": "search_based_non_duplication_check_pending_human_review",
            },
            "assets": [{
                "path": "lesson.svg", "sha256": digest, "creator": "DreamCo original",
                "created_at": "2026-12-06", "source_url": None,
                "license": "not_applicable_original_asset",
                "permission_evidence": "Original test fixture with no third-party material.",
                "display_eligible": True, "adaptation_eligible": True, "training_eligible": False,
            }],
            "lesson": {
                "objectives": 1, "hands_on_exercise": "Paper-only test activity.",
                "teach_back_questions": 1, "assessment_total": 1, "proposed_threshold": 1,
                "safety_critical_misconception_auto_fail": True,
            },
            "evidence": {
                "local_artifacts_created": True, "repository_integration": "test_fixture",
                "lab_executed": False, "tests_passed": False, "human_review": "pending",
                "model_training": "not_performed", "mastery": "not_established",
            },
            "status": "draft_owner_and_subject_matter_review_required",
            "next_step": "Complete human review before release.",
        }
        (folder / "collection-entry.json").write_text(json.dumps(entry), encoding="utf-8")
        qa = {
            "schema": "dreamco.visual_lesson_qa.v1", "entry_id": entry["entry_id"],
            "checks": {
                "lesson_sections": True, "asset_hashes_match": True,
                "no_external_image_embedded": True, "training_default_blocked": True,
                "safety_exercise_unpressurized": True,
            },
        }
        (folder / "qa-report.json").write_text(json.dumps(qa), encoding="utf-8")
        return folder

    def _validate(self, root: Path) -> dict:
        return validate_collection(root, ROOT / "schemas/visual_learning_collection_entry.schema.json",
                                   DEFAULT_SCHOOLS, DEFAULT_DIVISIONS)

    def test_fixture_passes_schema_hash_registry_and_policy_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._fixture(Path(tmp))
            report = self._validate(Path(tmp))
            self.assertTrue(report["ok"], report["errors"])
            self.assertEqual(report["entry_count"], 1)
            self.assertEqual(report["canonical_school_count"], 8)
            self.assertEqual(report["canonical_division_count"], 65)

    def test_asset_tampering_fails_hash_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            (folder / "lesson.svg").write_text("tampered", encoding="utf-8")
            report = self._validate(Path(tmp))
            self.assertFalse(report["ok"])
            self.assertTrue(any("SHA-256 mismatch" in e for e in report["errors"]))

    def test_training_eligibility_cannot_be_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            path = folder / "collection-entry.json"
            entry = json.loads(path.read_text())
            entry["assets"][0]["training_eligible"] = True
            path.write_text(json.dumps(entry))
            report = self._validate(Path(tmp))
            self.assertFalse(report["ok"])
            self.assertTrue(any("training_eligible" in e or "training-blocked" in e for e in report["errors"]))

    def test_duplicate_school_topic_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = self._fixture(root, "hydraulic_power")
            second = root / "engineering_and_skilled_trades" / "hydraulic_power_copy"
            shutil.copytree(first, second)
            entry_path = second / "collection-entry.json"
            entry = json.loads(entry_path.read_text())
            entry["entry_id"] = "DBC-VIS-TEST-002"
            entry_path.write_text(json.dumps(entry))
            qa_path = second / "qa-report.json"
            qa = json.loads(qa_path.read_text())
            qa["entry_id"] = entry["entry_id"]
            qa_path.write_text(json.dumps(qa))
            report = self._validate(root)
            self.assertFalse(report["ok"])
            self.assertTrue(any("duplicate topic" in e for e in report["errors"]))

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            path = folder / "collection-entry.json"
            entry = json.loads(path.read_text())
            entry["assets"][0]["path"] = "../../outside.svg"
            path.write_text(json.dumps(entry))
            report = self._validate(Path(tmp))
            self.assertFalse(report["ok"])
            self.assertTrue(any("escapes entry directory" in e for e in report["errors"]))

    def test_unknown_school_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            path = folder / "collection-entry.json"
            entry = json.loads(path.read_text())
            entry["school"] = {"id": "invented_school", "name": "Invented School",
                               "mapping_status": "canonical_school_id_verified_division_mapping_pending"}
            path.write_text(json.dumps(entry))
            report = self._validate(Path(tmp))
            self.assertFalse(report["ok"])
            self.assertTrue(any("not in the canonical school registry" in e for e in report["errors"]))

    def test_division_id_name_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            path = folder / "collection-entry.json"
            entry = json.loads(path.read_text())
            entry["division_routes"][0]["name"] = "DreamInvented"
            path.write_text(json.dumps(entry))
            report = self._validate(Path(tmp))
            self.assertFalse(report["ok"])
            self.assertTrue(any("does not match canonical registry" in e for e in report["errors"]))

    def test_release_status_cannot_bypass_pending_reviews(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            path = folder / "collection-entry.json"
            entry = json.loads(path.read_text())
            entry["status"] = "approved_for_learner_release"
            path.write_text(json.dumps(entry))
            report = self._validate(Path(tmp))
            self.assertFalse(report["ok"])
            self.assertTrue(any("learner release requires" in e for e in report["errors"]))

    def test_malformed_qa_json_is_reported_not_crashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            (folder / "qa-report.json").write_text("[]", encoding="utf-8")
            report = self._validate(Path(tmp))
            self.assertFalse(report["ok"])
            self.assertTrue(any("QA report" in e for e in report["errors"]))


if __name__ == "__main__":
    unittest.main()
