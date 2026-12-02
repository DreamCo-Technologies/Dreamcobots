from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.buddy_study_runner import (
    EVIDENCE_SCHEMA,
    _course_is_fully_reviewed,
    _inside,
    list_courses,
    record_course_evidence,
)
from scripts.generate_original_courses import canonical_json, generate_all_courses, sha256_bytes


ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "data" / "sources" / "category_taxonomy.json"


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def refresh_bundle_hashes(catalog_dir: Path, course_path: Path, relative_path: str) -> dict:
    course = json.loads(course_path.read_text(encoding="utf-8"))
    course.pop("course_sha256", None)
    course["course_sha256"] = sha256_bytes(canonical_json(course))
    write_json(course_path, course)

    catalog_path = catalog_dir / "master_course_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    for row in catalog["courses"]:
        if row["file_path"] == relative_path:
            row["course_sha256"] = course["course_sha256"]
    catalog.pop("catalog_sha256", None)
    catalog["catalog_sha256"] = sha256_bytes(canonical_json(catalog))
    write_json(catalog_path, catalog)

    manifest_path = catalog_dir / "provenance_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["course_hashes"][relative_path] = course["course_sha256"]
    manifest["catalog_sha256"] = catalog["catalog_sha256"]
    manifest.pop("manifest_sha256", None)
    manifest["manifest_sha256"] = sha256_bytes(canonical_json(manifest))
    write_json(manifest_path, manifest)
    return course


class BuddyStudyRunnerTests(unittest.TestCase):
    def _bundle(self, root: Path) -> Path:
        taxonomy_copy = root / "data" / "sources" / "category_taxonomy.json"
        taxonomy_copy.parent.mkdir(parents=True, exist_ok=True)
        taxonomy_copy.write_bytes(TAXONOMY.read_bytes())
        engine_source = ROOT / "stages" / "03_learning_engine" / "learning_engine.py"
        engine_target = root / "stages" / "03_learning_engine" / "learning_engine.py"
        engine_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(engine_source, engine_target)
        catalog_dir = root / "bootcamp_courses"
        generate_all_courses(taxonomy_copy, catalog_dir)
        return catalog_dir

    def test_generated_scaffolds_remain_awaiting_faculty_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_dir = self._bundle(root)
            result = list_courses(catalog_dir, root)
            self.assertEqual(result["total_courses"], 34)
            self.assertEqual(result["approved_for_study"], 0)
            self.assertEqual(result["awaiting_faculty_review"], 34)
            self.assertFalse(result["model_weight_training_started"])

    def test_draft_scaffold_cannot_be_marked_fully_reviewed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_dir = self._bundle(root)
            catalog = json.loads((catalog_dir / "master_course_catalog.json").read_text(encoding="utf-8"))
            course = json.loads((catalog_dir / catalog["courses"][0]["file_path"]).read_text(encoding="utf-8"))
            self.assertFalse(_course_is_fully_reviewed(course))

    def test_evidence_cannot_bypass_faculty_content_and_rights_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_dir = self._bundle(root)
            catalog = json.loads((catalog_dir / "master_course_catalog.json").read_text(encoding="utf-8"))
            course_id = catalog["courses"][0]["course_id"]
            course_path = catalog_dir / catalog["courses"][0]["file_path"]
            course = json.loads(course_path.read_text(encoding="utf-8"))
            evidence_path = root / "attempt.json"
            write_json(evidence_path, {
                "schema": EVIDENCE_SCHEMA,
                "learner_id": "learner-1",
                "course_id": course_id,
                "course_sha256": course["course_sha256"],
                "lab": {},
                "teach_back": {},
            })
            with self.assertRaisesRegex(PermissionError, "Course scaffolds cannot earn course mastery"):
                record_course_evidence(
                    root=root, catalog_dir=catalog_dir, evidence_path=evidence_path,
                    database_path=root / "private" / "learning.sqlite3",
                )

    def test_path_traversal_is_rejected_for_evidence_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            outside = root.parent / "outside-evidence.json"
            outside.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "inside the repository root"):
                _inside(root, "../outside-evidence.json", "test evidence")
            outside.unlink(missing_ok=True)

    def test_verified_lab_and_teach_back_submission_waits_for_authenticated_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_dir = self._bundle(root)
            catalog = json.loads((catalog_dir / "master_course_catalog.json").read_text(encoding="utf-8"))
            entry = catalog["courses"][0]
            relative_path = entry["file_path"]
            course_path = catalog_dir / relative_path
            course = json.loads(course_path.read_text(encoding="utf-8"))
            course["course_status"] = "FACULTY_REVIEWED_APPROVED_FOR_STUDY"
            course["content_authorship_status"] = "FACULTY_REVIEWED_ORIGINAL_CONTENT"
            course["rights_status"] = "APPROVED_FOR_INTERNAL_STUDY"
            course["human_review_required"] = False
            write_json(course_path, course)
            course = refresh_bundle_hashes(catalog_dir, course_path, relative_path)

            write_json(catalog_dir / "course_approvals.json", {
                "schema": "DREAMCO-COURSE-APPROVALS-v1",
                "approvals": {
                    entry["course_id"]: {
                        "status": "approved",
                        "approved_for_study": True,
                        "approved_course_sha256": course["course_sha256"],
                        "reviewer_id": "faculty-1",
                        "approval_ref": "FACULTY-APPROVAL-001",
                        "reviewed_at": "2026-12-02T00:00:00Z",
                        "authorized_reviewers": ["reviewer-1"],
                    }
                },
            })

            lab_path = root / "evidence" / "lab.json"
            write_json(lab_path, {
                "schema": "DREAMCO-SANDBOX-LAB-EVIDENCE-v1",
                "status": "LAB_PASSED",
                "sandbox_run_id": "sandbox-run-001",
                "course_id": entry["course_id"],
                "course_sha256": course["course_sha256"],
            })
            teach_path = root / "evidence" / "teach-back.json"
            write_json(teach_path, {
                "schema": "DREAMCO-TEACH-BACK-SUBMISSION-v1",
                "status": "SUBMITTED",
                "reviewer_id": "reviewer-1",
                "unseen_question_id": "unseen-q-001",
                "course_id": entry["course_id"],
                "course_sha256": course["course_sha256"],
            })
            import hashlib
            lab_hash = hashlib.sha256(lab_path.read_bytes()).hexdigest()
            teach_hash = hashlib.sha256(teach_path.read_bytes()).hexdigest()
            evidence_path = root / "attempt.json"
            write_json(evidence_path, {
                "schema": EVIDENCE_SCHEMA,
                "learner_id": "learner-1",
                "course_id": entry["course_id"],
                "course_sha256": course["course_sha256"],
                "lab": {
                    "score": 0.95,
                    "sandbox_run_id": "sandbox-run-001",
                    "evidence_path": "evidence/lab.json",
                    "evidence_sha256": lab_hash,
                },
                "teach_back": {
                    "score": 0.92,
                    "reviewer_id": "reviewer-1",
                    "unseen_question_id": "unseen-q-001",
                    "evidence_path": "evidence/teach-back.json",
                    "evidence_sha256": teach_hash,
                },
            })
            result = record_course_evidence(
                root=root, catalog_dir=catalog_dir, evidence_path=evidence_path,
                database_path=root / "private" / "learning.sqlite3",
            )
            self.assertEqual(result["status"], "LAB_PASSED_TEACH_BACK_PENDING_AUTHENTICATED_REVIEW")
            self.assertFalse(result["mastery_awarded"])
            self.assertEqual(result["teach_back_state"], "PENDING_AUTHENTICATED_REVIEW")
            self.assertFalse(result["model_weight_training_started"])


if __name__ == "__main__":
    unittest.main()
