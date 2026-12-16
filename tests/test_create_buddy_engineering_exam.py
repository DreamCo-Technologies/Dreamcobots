from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.create_buddy_engineering_exam import write_student_exam


class CreateBuddyEngineeringExamTests(unittest.TestCase):
    def test_writes_question_only_exam_and_keeps_key_in_private_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "student" / "exam.json"
            database = root / "private" / "instructor.sqlite3"
            result = write_student_exam(
                repository="DreamCo-Technologies/Dreamcobots",
                branch="main",
                commit_sha="a" * 40,
                run_id=123456,
                candidate_id="buddy-local",
                output=output,
                database=database,
            )
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(result["question_count"], 100)
            self.assertEqual(payload["candidate_id"], "buddy-local")
            self.assertEqual(payload["question_count"], 100)
            self.assertNotIn("_answer_key", json.dumps(payload))
            self.assertNotIn("correct_letter", json.dumps(payload))
            self.assertTrue(database.exists())
            self.assertFalse(result["answer_key_exported"])
            if os.name == "posix":
                self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                self.assertEqual(output.parent.stat().st_mode & 0o777, 0o700)

    def test_duplicate_test_cycle_cannot_generate_a_second_exam(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            kwargs = {
                "repository": "DreamCo-Technologies/Dreamcobots",
                "branch": "main",
                "commit_sha": "b" * 40,
                "run_id": 654321,
                "candidate_id": "buddy",
                "output": root / "exam.json",
                "database": root / "private.sqlite3",
            }
            write_student_exam(**kwargs)
            with self.assertRaisesRegex(ValueError, "already has an examination"):
                write_student_exam(**kwargs)


if __name__ == "__main__":
    unittest.main()
