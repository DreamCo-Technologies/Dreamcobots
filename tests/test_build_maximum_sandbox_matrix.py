"""Supplemental bots are listed in the sandbox matrix and never look verified."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import build_maximum_sandbox_matrix as matrix


class MaximumSandboxMatrixTests(unittest.TestCase):
    def build(self, unified):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            paths = {
                "UNIFIED": root / "unified.json",
                "TASKS": root / "tasks.json",
                "WORK": root / "missing.json",
                "OUT": root / "out/matrix.json",
            }
            paths["UNIFIED"].write_text(json.dumps(unified))
            paths["TASKS"].write_text(json.dumps({"category_count": 7}))
            with (
                mock.patch.multiple(matrix, ROOT=root, **paths),
                contextlib.redirect_stdout(io.StringIO()) as shown,
            ):
                self.assertEqual(matrix.main(), 0)
            return json.loads(paths["OUT"].read_text()), json.loads(shown.getvalue())

    def test_supplemental_bots_stay_sandbox_only(self):
        payload, shown = self.build(
            {
                "canonical_bots": [{"slug": "a", "source": "a.py", "status": "ok"}],
                "supplemental_bots": [
                    {"slug": "b", "source": "b.py", "status": "production"}
                ],
                "legacy_candidates": [{"source": "old.py", "status": "candidate"}],
            }
        )
        extra = next(w for w in payload["workers"] if w["worker_id"] == "b")
        self.assertEqual(extra["status"], "supplemental_sandbox_only")
        self.assertIs(extra["production_verified"], False)
        self.assertEqual(payload["worker_count"], 3)
        self.assertEqual(payload["supplemental_workers"], 1)
        self.assertEqual(payload["canonical_workers"], 1)
        self.assertEqual(payload["legacy_candidate_workers"], 1)
        self.assertEqual(payload["workers"][-1]["worker_id"], "old.py")
        self.assertEqual(shown["work_source_status"], "not_loaded")

    def test_a_system_without_supplemental_bots_still_builds(self):
        payload, _ = self.build({"canonical_bots": []})
        self.assertEqual(payload["worker_count"], 0)
        self.assertEqual(payload["supplemental_workers"], 0)
        self.assertEqual(payload["universal_task_base_count"], 7)


if __name__ == "__main__":
    unittest.main()
