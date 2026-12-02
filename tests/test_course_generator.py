from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.generate_original_courses import (
    GENERATOR_ID,
    generate_all_courses,
    generate_course_payload,
    validate_taxonomy,
)


ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "data" / "sources" / "category_taxonomy.json"


class OriginalCourseGeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.taxonomy = json.loads(TAXONOMY.read_text(encoding="utf-8"))

    def test_taxonomy_has_exactly_34_unique_categories(self) -> None:
        pillars = validate_taxonomy(self.taxonomy)
        self.assertEqual(sum(map(len, pillars.values())), 34)
        self.assertEqual(
            {name: len(items) for name, items in pillars.items()},
            {"software_engineering": 14, "occupational_domains": 12, "ai_modalities": 8},
        )

    def test_invalid_taxonomy_is_rejected_before_output_creation(self) -> None:
        invalid = json.loads(json.dumps(self.taxonomy))
        invalid["pillars"]["ai_modalities"].pop()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "taxonomy.json"
            output = root / "output"
            source.write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exactly 8"):
                generate_all_courses(source, output)
            self.assertFalse(output.exists())

    def test_missing_clean_room_policy_is_rejected(self) -> None:
        invalid = json.loads(json.dumps(self.taxonomy))
        invalid.pop("provenance_policy")
        with self.assertRaisesRegex(ValueError, "provenance and commercial-review safeguards"):
            validate_taxonomy(invalid)

    def test_course_payload_has_role_matrix_labs_and_review_gates(self) -> None:
        course = generate_course_payload(
            "occupational_domains", 1, "Finance, Accounting & Risk Analysis"
        )
        self.assertEqual(course["generator_id"], GENERATOR_ID)
        self.assertEqual(len(course["lessons"]), 4)
        self.assertEqual(len(course["coding_labs"]), 2)
        self.assertIn("human_responsibilities", course["human_ai_robot_matrix"])
        self.assertTrue(course["human_review_required"])
        self.assertEqual(course["rights_status"], "PENDING_SOURCE_PROVENANCE_AND_LEGAL_REVIEW")
        self.assertNotIn("100% Proprietary", json.dumps(course))

    def test_course_sha256_matches_canonical_payload(self) -> None:
        course = generate_course_payload("ai_modalities", 1, "Computer Vision")
        expected = course.pop("course_sha256")
        canonical = json.dumps(
            course, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), expected)

    def test_generates_34_courses_and_a_complete_hash_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "courses"
            result = generate_all_courses(TAXONOMY, output)
            self.assertEqual(result["total_courses_generated"], 34)
            catalog = json.loads((output / "master_course_catalog.json").read_text(encoding="utf-8"))
            manifest = json.loads((output / "provenance_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(catalog["total_courses"], 34)
            self.assertEqual(len(manifest["course_hashes"]), 34)
            for relative_path, expected_hash in manifest["course_hashes"].items():
                course_path = output / relative_path
                course = json.loads(course_path.read_text(encoding="utf-8"))
                self.assertEqual(course["course_sha256"], expected_hash)
                recorded = course.pop("course_sha256")
                canonical = json.dumps(
                    course, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
                self.assertEqual(hashlib.sha256(canonical).hexdigest(), recorded)
            self.assertIn("does not establish authorship", manifest["verification_scope"])

    def test_generation_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first = generate_all_courses(TAXONOMY, root / "first")
            second = generate_all_courses(TAXONOMY, root / "second")
            self.assertEqual(first["catalog_sha256"], second["catalog_sha256"])
            self.assertEqual(first["manifest_sha256"], second["manifest_sha256"])

    def test_existing_hand_authored_file_is_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "courses"
            output.mkdir()
            course = generate_course_payload("software_engineering", 1, "Web Foundations")
            relative = Path("software_engineering") / f"{course['course_id']}.json"
            target = output / relative
            target.parent.mkdir(parents=True)
            original = {"title": "Faculty-authored course", "status": "reviewed"}
            target.write_text(json.dumps(original), encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "not owned by this generator"):
                generate_all_courses(TAXONOMY, output)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), original)

    def test_modified_generated_files_are_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "courses"
            generate_all_courses(TAXONOMY, output)
            path = next(output.glob("software_engineering/*.json"))
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["faculty_note"] = "manual review in progress"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "Refusing to overwrite modified generated output"):
                generate_all_courses(TAXONOMY, output)
            preserved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(preserved["faculty_note"], "manual review in progress")


if __name__ == "__main__":
    unittest.main()
