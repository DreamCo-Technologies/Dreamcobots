import json
import tempfile
import unittest
import subprocess
from pathlib import Path

from tools.ingest_freecodecamp_github_curriculum import (
    collect, file_is_in_scope, is_bsd_3_clause, load_approval
)

BSD = """BSD 3-Clause License
Redistribution and use in source and binary forms, with or without modification,
are permitted provided that the following conditions are met.
Neither the name of the copyright holder nor the names of its contributors
may be used to endorse or promote products derived from this software.
"""


class FreeCodeCampGithubIngestTests(unittest.TestCase):
    def test_bsd_license_detection(self):
        self.assertTrue(is_bsd_3_clause(BSD))
        self.assertFalse(is_bsd_3_clause("MIT License"))

    def test_scope_is_narrow_and_excludes_assets(self):
        self.assertTrue(file_is_in_scope("curriculum/challenges/english/a.md", "curriculum/challenges"))
        self.assertFalse(file_is_in_scope("news/a.md", "curriculum/challenges"))
        self.assertFalse(file_is_in_scope("curriculum/challenges/images/a.md", "curriculum/challenges"))
        self.assertFalse(file_is_in_scope("curriculum/challenges/../news/a.md", "curriculum/challenges"))
        self.assertFalse(file_is_in_scope("curriculum/challenges/a.png", "curriculum/challenges"))

    def make_repo(self, root):
        subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
        (root / "LICENSE.md").write_text(BSD, encoding="utf-8")
        target = root / "curriculum/challenges/english"
        target.mkdir(parents=True)
        (target / "sample.md").write_text("# Sample challenge\nExplain a concept.\n", encoding="utf-8")
        (target / "image.png").write_bytes(b"not-text")
        subprocess.run(["git", "-C", str(root), "add", "."], check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-m", "fixture"], check=True, capture_output=True)

    def test_default_export_is_not_training_eligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            self.make_repo(repo)
            result = collect(repo)
            self.assertEqual(result["record_count"], 1)
            self.assertFalse(result["training_eligible"])
            self.assertFalse(result["records"][0]["training_eligible"])
            self.assertEqual(result["records"][0]["license_id"], "BSD-3-Clause")

    def test_matching_explicit_approval_enables_training_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            self.make_repo(repo)
            import subprocess
            commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                                    check=True, capture_output=True, text=True).stdout.strip()
            receipt = Path(tmp) / "approval.json"
            receipt.write_text(json.dumps({
                "approval_id": "review-123", "approved_by": "curriculum-owner",
                "approved_at": "2026-12-03T00:00:00Z", "source_commit": commit,
                "license_id": "BSD-3-Clause", "scope_prefix": "curriculum/challenges",
                "training_use": True
            }), encoding="utf-8")
            result = collect(repo, approval_receipt=receipt)
            self.assertTrue(result["training_eligible"])
            self.assertTrue(result["records"][0]["training_eligible"])

    def test_stale_approval_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            self.make_repo(repo)
            receipt = Path(tmp) / "approval.json"
            receipt.write_text(json.dumps({
                "approval_id": "review-123", "approved_by": "owner",
                "approved_at": "2026-12-03T00:00:00Z", "source_commit": "stale",
                "license_id": "BSD-3-Clause", "scope_prefix": "curriculum/challenges",
                "training_use": True
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source_commit"):
                collect(repo, approval_receipt=receipt)


if __name__ == "__main__":
    unittest.main()
