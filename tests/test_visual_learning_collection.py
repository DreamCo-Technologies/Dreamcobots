import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.validate_visual_learning_collection import ROOT, validate_collection


class VisualLearningCollectionTests(unittest.TestCase):
    def _fixture(self, root: Path, topic: str = "hydraulic_power") -> Path:
        folder = root / "school-a" / topic
        folder.mkdir(parents=True)
        asset = folder / "lesson.svg"
        asset.write_text("<svg xmlns=\"http://www.w3.org/2000/svg\"><title>lesson</title></svg>", encoding="utf-8")
        import hashlib
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()
        entry = {
            "schema": "dreamco.visual_learning_collection_entry.v1",
            "entry_id": "DBC-VIS-TEST-001",
            "title": "Test visual lesson",
            "topic": topic,
            "created_at": "2026-12-06",
            "school": {"id": "school-a", "name": "School A", "mapping_status": "canonical_school_id_verified_division_mapping_pending"},
            "division_routes": [{"id": 1, "name": "DreamTest", "role": "proposed_primary"}],
            "novelty": {"repository_search_performed": True, "search_terms": ["test topic"], "dedicated_visual_lesson_found": False, "status": "search_based_non_duplication_check_pending_human_review"},
            "assets": [{"path": "lesson.svg", "sha256": digest, "creator": "DreamCo original", "created_at": "2026-12-06", "source_url": None, "license": "not_applicable_original_asset", "permission_evidence": "Original test fixture with no third-party material.", "display_eligible": True, "adaptation_eligible": True, "training_eligible": False}],
            "lesson": {"objectives": 1, "hands_on_exercise": "Paper-only test activity.", "teach_back_questions": 1, "assessment_total": 1, "proposed_threshold": 1, "safety_critical_misconception_auto_fail": True},
            "evidence": {"local_artifacts_created": True, "repository_integration": "test_fixture", "lab_executed": False, "tests_passed": False, "human_review": "pending", "model_training": "not_performed", "mastery": "not_established"},
            "status": "draft_owner_and_subject_matter_review_required",
            "next_step": "Complete human review before release."
        }
        (folder / "collection-entry.json").write_text(json.dumps(entry), encoding="utf-8")
        qa = {"schema": "dreamco.visual_lesson_qa.v1", "entry_id": entry["entry_id"], "checks": {
            "lesson_sections": True, "asset_hashes_match": True, "no_external_image_embedded": True,
            "training_default_blocked": True, "safety_exercise_unpressurized": True}}
        (folder / "qa-report.json").write_text(json.dumps(qa), encoding="utf-8")
        return folder

    def test_fixture_passes_schema_hash_and_policy_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._fixture(Path(tmp))
            report = validate_collection(Path(tmp), ROOT / "schemas/visual_learning_collection_entry.schema.json")
            self.assertTrue(report["ok"], report["errors"])
            self.assertEqual(report["entry_count"], 1)
            self.assertEqual(report["school_count"], 1)

    def test_asset_tampering_fails_hash_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            (folder / "lesson.svg").write_text("tampered", encoding="utf-8")
            report = validate_collection(Path(tmp), ROOT / "schemas/visual_learning_collection_entry.schema.json")
            self.assertFalse(report["ok"])
            self.assertTrue(any("SHA-256 mismatch" in e for e in report["errors"]))

    def test_training_eligibility_cannot_be_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            path = folder / "collection-entry.json"
            entry = json.loads(path.read_text())
            entry["assets"][0]["training_eligible"] = True
            path.write_text(json.dumps(entry))
            report = validate_collection(Path(tmp), ROOT / "schemas/visual_learning_collection_entry.schema.json")
            self.assertFalse(report["ok"])
            self.assertTrue(any("training_eligible" in e or "training-blocked" in e for e in report["errors"]))

    def test_duplicate_school_topic_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = self._fixture(root, "hydraulic_power")
            second = root / "school-a" / "hydraulic_power_copy"
            shutil.copytree(first, second)
            entry_path = second / "collection-entry.json"
            entry = json.loads(entry_path.read_text())
            entry["entry_id"] = "DBC-VIS-TEST-002"
            entry_path.write_text(json.dumps(entry))
            qa_path = second / "qa-report.json"
            qa = json.loads(qa_path.read_text())
            qa["entry_id"] = entry["entry_id"]
            qa_path.write_text(json.dumps(qa))
            report = validate_collection(root, ROOT / "schemas/visual_learning_collection_entry.schema.json")
            self.assertFalse(report["ok"])
            self.assertTrue(any("duplicate topic" in e for e in report["errors"]))

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._fixture(Path(tmp))
            path = folder / "collection-entry.json"
            entry = json.loads(path.read_text())
            entry["assets"][0]["path"] = "../../outside.svg"
            path.write_text(json.dumps(entry))
            report = validate_collection(Path(tmp), ROOT / "schemas/visual_learning_collection_entry.schema.json")
            self.assertFalse(report["ok"])
            self.assertTrue(any("escapes entry directory" in e for e in report["errors"]))


if __name__ == "__main__":
    unittest.main()
