import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import generate_repository_test_registry as registry

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "generate_dreamco_repository_master_map.py"
SPEC = importlib.util.spec_from_file_location("repository_master_map", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class RepositoryMasterMapTests(unittest.TestCase):
    def test_inventory_classifies_repository_surfaces_from_relative_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {
                ".github/workflows/health.yml": "name: health\n",
                "website/index.html": "<!doctype html>\n",
                "tests/test_health.py": "def test_health(): pass\n",
                "App_bots/helper.py": "BOT = True\n",
                "node_modules/ignored.js": "ignored\n",
                ".pytest_cache/v/cache/nodeids": "runtime cache\n",
                ".ruff_cache/cache": "runtime cache\n",
                ".mypy_cache/cache": "runtime cache\n",
                "config/generated/change-impact-test-coverage.json": "ephemeral audit\n",
                "website/data/repository-master-map.json": "self output\n",
                "config/generated/repository-master-map.json": "self output\n",
            }
            for relative, content in files.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")

            payload = MODULE.build_payload(root)

        self.assertEqual(payload["summary"]["files_scanned"], 4)
        self.assertEqual(payload["summary"]["action"], 1)
        self.assertEqual(payload["summary"]["pages_asset"], 1)
        self.assertEqual(payload["summary"]["test"], 1)
        self.assertEqual(payload["summary"]["bot"], 1)

    def test_git_inventory_ignores_ephemeral_outputs_but_keeps_real_new_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            files = {
                ".gitignore": "ignored/\ntracked_ignored.py\n.ruff_cache/\nconfig/generated/change-impact-test-coverage.json\n",
                "tracked_ignored.py": "TRACKED = True\n",
                "tracked.py": "TRACKED = True\n",
                "deleted.py": "REMOVED = True\n",
                "new.py": "NEW = True\n",
                "ignored/private.txt": "local only\n",
                ".ruff_cache/metadata": "cache\n",
                "config/generated/change-impact-test-coverage.json": "ephemeral audit\n",
            }
            for relative, content in files.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            subprocess.run(
                ["git", "add", ".gitignore", "tracked.py", "deleted.py"],
                cwd=root,
                check=True,
            )
            subprocess.run(
                ["git", "add", "-f", "tracked_ignored.py"], cwd=root, check=True
            )
            (root / "deleted.py").unlink()

            expected = {".gitignore", "tracked.py", "tracked_ignored.py", "new.py"}
            self.assertEqual(
                {
                    p.relative_to(root).as_posix()
                    for p in registry.normalized_files(root)
                },
                expected,
            )
            self.assertEqual(
                {row["path"] for row in MODULE.build_payload(root)["files"]}, expected
            )
            before = MODULE.build_payload(root)["scan_digest"]
            (root / ".ruff_cache/metadata").write_text(
                "changed cache\n", encoding="utf-8"
            )
            (root / "config/generated/change-impact-test-coverage.json").write_text(
                "changed report\n", encoding="utf-8"
            )
            self.assertEqual(MODULE.build_payload(root)["scan_digest"], before)

    def test_invalid_git_checkout_does_not_fall_back_to_unfiltered_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            (root / "ignored-local.txt").write_text("local only", encoding="utf-8")
            with self.assertRaises(subprocess.CalledProcessError):
                registry.normalized_files(root)
            with self.assertRaises(subprocess.CalledProcessError):
                MODULE.build_payload(root)

    def test_public_projection_preserves_summary_without_duplicate_file_rows(self):
        payload = {
            "schema": "dreamco.repository-master-map.v1",
            "evidence_only": True,
            "scan_digest": "abc123",
            "summary": {"files_scanned": 1},
            "connections": {"repository_to_pages": "summary"},
            "workflow_files": [".github/workflows/health.yml"],
            "page_assets": ["website/index.html"],
            "test_files": ["tests/test_health.py"],
            "files": [
                {"path": f"website/data/record-{index}.json", "bytes": 100 + index}
                for index in range(30)
            ],
        }

        public = MODULE.build_public_payload(payload)

        self.assertEqual(public["summary"], payload["summary"])
        self.assertEqual(public["scan_digest"], "abc123")
        self.assertNotIn("files", public)
        self.assertNotIn("workflow_files", public)
        self.assertLess(len(json.dumps(public)), len(json.dumps(payload)) / 2)


if __name__ == "__main__":
    unittest.main()
