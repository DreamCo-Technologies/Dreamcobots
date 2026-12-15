import tempfile
import unittest
from pathlib import Path

from scripts.ownership_curriculum_builder import OwnershipCurriculumBuilder


class OwnershipGateTests(unittest.TestCase):
    def setUp(self):
        self.builder = OwnershipCurriculumBuilder()
        self.base = dict(
            domain="dreamco_ci_debugging_sims",
            subtopic="exception handling",
            source_reference="dreamco://verified-ci/fixture-001",
            source_license="DREAMCO_PROPRIETARY",
            authorship_mode="FIRST_PARTY",
            prompt="Diagnose a failing parser using the supplied trace.",
            completion="Inspect the failing input, reproduce the exception, and add a regression test.",
            verification_test="assert parse_input('valid') == expected",
        )

    def test_first_party_record_and_manifest(self):
        self.builder.add_item(**self.base)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "corpus.jsonl"
            manifest = Path(tmp) / "manifest.json"
            result = self.builder.export(output, manifest)
            self.assertEqual(result["total_items"], 1)
            self.assertFalse(result["ownership_guarantee"])
            self.assertEqual(len(output.read_text().splitlines()), 1)

    def test_blocks_sharealike_and_noncommercial(self):
        for license_id in ("CC-BY-SA-4.0", "CC-BY-NC-4.0", "GPL-3.0-only", "UNKNOWN"):
            with self.subTest(license_id=license_id):
                with self.assertRaises(PermissionError):
                    self.builder.add_item(**{**self.base, "source_license": license_id})

    def test_cc_by_requires_attribution(self):
        row = {**self.base, "source_license": "CC-BY-4.0", "authorship_mode": "CLEAN_ROOM_SYNTHESIS"}
        row["source_expression_for_screening"] = "unrelated source vocabulary appears here and elsewhere"
        with self.assertRaises(PermissionError):
            self.builder.add_item(**row)

    def test_clean_room_overlap_fails(self):
        row = {
            **self.base,
            "source_license": "MIT",
            "authorship_mode": "CLEAN_ROOM_SYNTHESIS",
            "source_expression_for_screening": "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda",
            "prompt": "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda",
        }
        with self.assertRaises(PermissionError):
            self.builder.add_item(**row)

    def test_empty_corpus_cannot_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.builder.export(Path(tmp) / "x.jsonl", Path(tmp) / "m.json")


if __name__ == "__main__":
    unittest.main()
