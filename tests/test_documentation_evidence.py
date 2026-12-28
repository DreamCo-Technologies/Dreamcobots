from __future__ import annotations

import unittest

from tools.verify_documentation_evidence import verify_run_record


class DocumentationEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.commit = "a" * 40
        self.record = {
            "verified_commit": self.commit,
            "workflow_run_url": "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/123",
        }
        self.run = {
            "headSha": self.commit, "status": "completed", "conclusion": "success",
            "url": self.record["workflow_run_url"],
        }

    def test_matching_successful_run_is_accepted(self):
        verify_run_record(self.record, self.run, "DreamCo-Technologies/Dreamcobots")

    def test_failed_or_in_progress_run_is_rejected(self):
        for change in ({"conclusion": "failure"}, {"status": "in_progress"}, {"conclusion": "cancelled"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_run_record(self.record, {**self.run, **change}, "DreamCo-Technologies/Dreamcobots")

    def test_run_head_sha_must_match_documentation_evidence(self):
        with self.assertRaises(ValueError):
            verify_run_record(self.record, {**self.run, "headSha": "b" * 40},
                              "DreamCo-Technologies/Dreamcobots")

    def test_run_must_belong_to_canonical_repository(self):
        with self.assertRaises(ValueError):
            verify_run_record(self.record, self.run, "another-org/another-repo")


if __name__ == "__main__":
    unittest.main()
