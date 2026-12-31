"""Exercise exact Git-tree queue generation against first-party miniature MD fixtures."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import build_division_competitor_evidence_queue as queue

ROOT = Path(__file__).resolve().parents[1]


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
        for path in (
            queue.CATALOG,
            queue.FLEET,
            queue.POLICY,
            queue.BASELINES,
            queue.SEED,
        ):
            local = ROOT / path
            self.write(path, local.read_bytes())
        # Actual 120 identities, original synthetic source documents only.
        self.write(
            "docs/public.md",
            b"# Original fixture\nDreamCodeLab must run original local tests.\nDreamMilitary must review logistics.\nA requirement should have an owner.\nGeneral prose.\n",
        )
        self.write("private/no.md", b"Private fixture must never be shown.")
        self.write("docs/no.md", b"Ordinary description.")
        self.write("docs/linked.md", b"must use verified tests")
        blob = self.git("hash-object", "docs/linked.md")
        self.write(
            queue.AUDIT,
            json.dumps(
                {
                    "items": [
                        {"path": "docs/linked.md", "blob_sha": blob},
                        {"path": "docs/no.md", "blob_sha": "0" * 40},
                    ]
                }
            ).encode(),
        )
        raw = (self.root / "docs/linked.md").read_bytes()
        self.write(
            queue.GAP,
            json.dumps(
                {
                    "documents": [
                        {
                            "path": "docs/linked.md",
                            "sha256": hashlib.sha256(raw).hexdigest(),
                            "gap_status": "implementation_and_test_paths_referenced_not_verified",
                        }
                    ]
                }
            ).encode(),
        )
        self.commit = self.commit_all()

    def git(self, *args):
        return subprocess.run(
            [
                "git",
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                *args,
            ],
            cwd=self.root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def write(self, path, payload):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(payload)

    def commit_all(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_full_identity_slots_and_unknown_markdown_status(self):
        rows, summary = queue.build(self.root, self.commit)
        slots = [row for row in rows if row["kind"] == "division_reference"]
        self.assertEqual(len(slots), 1200)
        self.assertEqual(len({row["work_id"] for row in rows}), len(rows))
        self.assertEqual(summary["distinct_research_groups"], 75)
        self.assertEqual(summary["actual_competitor_runs"], 0)
        self.assertEqual(summary["parity_verified_pairs"], 0)
        self.assertEqual(summary["baseline_execution_registry_count"], 0)
        code = [row for row in slots if row["research_group"] == "dreamcodelab"]
        self.assertEqual(len(code), 20)
        self.assertEqual(len({row["work_id"] for row in code}), 20)
        self.assertTrue(
            all(row["status"] == "DOCUMENTED_REQUIRES_ORIGINAL_TEST" for row in code)
        )
        self.assertEqual(summary["markdown_documents"], 4)
        self.assertEqual(summary["markdown_requirement_candidates"], 4)
        self.assertEqual(
            summary["markdown_audit_coverage"],
            {"EXACT_BLOB_RECORDED": 1, "MISSING": 2, "STALE": 1},
        )
        self.assertEqual(
            summary["markdown_gap_coverage"][
                "implementation_and_test_paths_referenced_not_verified"
            ],
            1,
        )
        self.assertEqual(
            summary["counts"]["markdown_requirement_candidate"][
                "BLOCKED_SAFETY_SCOPE_REVIEW"
            ],
            1,
        )
        self.assertEqual(
            summary["counts"]["markdown_requirement_candidate"][
                "CANDIDATE_OWNER_REVIEW"
            ],
            1,
        )
        self.assertEqual(
            summary["counts"]["markdown_requirement_candidate"]["UNKNOWN_OWNER"], 2
        )
        self.assertNotIn("private/no.md", str(rows))
        self.assertNotIn("Original fixture", str(rows))
        self.assertNotIn("source_path", str(summary))
        self.assertFalse(summary["semantic_requirement_review_complete"])

    def test_pages_stable_dirty_worktree_ignored_and_cursor_stale(self):
        rows, summary = queue.build(self.root, self.commit)
        p1 = queue.page(rows, summary, limit=13)
        p2 = queue.page(rows, summary, limit=13, cursor=p1["next_cursor"])
        self.assertEqual(p1["rows"] + p2["rows"], rows[:26])
        self.write("docs/public.md", b"DIRTY MUST NOT BE READ")
        self.assertEqual(queue.build(self.root, self.commit), (rows, summary))
        changed = self.commit_all()
        newrows, newsummary = queue.build(self.root, changed)
        with self.assertRaises(ValueError):
            queue.page(newrows, newsummary, cursor=p1["next_cursor"])
        with self.assertRaises(ValueError):
            queue.page(rows, summary, limit=1001)

    def test_reject_nonmatching_registry_and_fake_execution(self):
        seed = json.loads((self.root / queue.SEED).read_text())
        seed["research"][0]["competitor_execution"] = "RUN"
        self.write(queue.SEED, json.dumps(seed).encode())
        with self.assertRaisesRegex(ValueError, "may not claim"):
            queue.build(self.root, self.commit_all())
        seed["research"][0]["competitor_execution"] = "NOT_RUN"
        seed["catalog_blob"] = "0" * 40
        self.write(queue.SEED, json.dumps(seed).encode())
        with self.assertRaisesRegex(ValueError, "exact canonical catalog"):
            queue.build(self.root, self.commit_all())


if __name__ == "__main__":
    unittest.main()
