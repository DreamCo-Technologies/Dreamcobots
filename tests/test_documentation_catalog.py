import hashlib
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("documentation_catalog", ROOT / "tools" / "build_documentation_catalog.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(MODULE)


class DocumentationCatalogTests(unittest.TestCase):
    def test_plan_named_document_is_plan_only(self):
        path = ROOT / "docs" / "example-plan.md"
        status, reason, refs, sha = MODULE._classify(path, "# Implementation plan\n", {"entries": {}}, "a" * 64)
        self.assertEqual(status, "plan_only")
        self.assertIsNone(sha)

    def test_tested_requires_matching_document_hash_and_commit_sha(self):
        path = ROOT / "docs" / "verified.md"
        raw = b"# Verified component\n"
        digest = hashlib.sha256(raw).hexdigest()
        commit = "b" * 40
        register = {"entries": {"docs/verified.md": {
            "status": "tested", "document_sha256": digest,
            "verified_commit_sha": commit, "test_run_sha": commit,
            "check_status": "success", "test_run_url": "https://github.com/example/repo/actions/runs/1",
            "evidence_refs": ["tests/test_component.py"]
        }}}
        status, reason, refs, sha = MODULE._classify(path, raw.decode(), register, digest)
        self.assertEqual(status, "tested")
        self.assertEqual(sha, commit)
        self.assertEqual(refs, ["tests/test_component.py"])

    def test_tested_claim_without_matching_hash_is_needs_testing(self):
        path = ROOT / "docs" / "verified.md"
        commit = "b" * 40
        register = {"entries": {"docs/verified.md": {
            "status": "tested", "document_sha256": "0" * 64,
            "verified_commit_sha": commit, "test_run_sha": commit,
            "check_status": "success", "test_run_url": "https://github.com/example/repo/actions/runs/1",
            "evidence_refs": ["tests/test_component.py"]
        }}}
        status, _, _, sha = MODULE._classify(path, "# Component\n", register, "a" * 64)
        self.assertEqual(status, "needs_testing")
        self.assertIsNone(sha)

    def test_work_marker_requires_work(self):
        path = ROOT / "docs" / "component.md"
        status, _, _, _ = MODULE._classify(path, "Status: IMPLEMENTATION PENDING\n", {"entries": {}}, "a" * 64)
        self.assertEqual(status, "needs_work")

    def test_catalog_covers_every_tracked_markdown_file(self):
        payload = MODULE.build_catalog()
        self.assertEqual(payload["summary"]["markdown_files"], len(payload["files"]))
        self.assertEqual(payload["summary"]["classified_files"], len(payload["files"]))
        self.assertAlmostEqual(sum(payload["summary"]["percentages"].values()), 100.0, places=1)
        self.assertTrue(payload["summary"]["unverified_documents_are_not_marked_tested"])


if __name__ == "__main__":
    unittest.main()
