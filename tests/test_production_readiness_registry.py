import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.production_readiness_registry import (
    MAX_TEXT_BYTES,
    STATUSES,
    build_inventory,
    classify_path,
    run_scan,
    tracked_paths,
)


class ProductionReadinessRegistryTests(unittest.TestCase):
    def test_status_contract_is_explicit_and_unassessed_exists(self):
        self.assertIn("UNASSESSED", STATUSES)
        self.assertIn("TESTED", STATUSES)
        self.assertIn("FAILING", STATUSES)

    def test_classifies_repository_artifact_families(self):
        cases = {
            ".github/workflows/ci.yml": ("ci_release", "workflow"),
            "tests/test_api.py": ("quality", "test"),
            "buddy/model_foundry/train.py": ("model_fleet", "model_or_training"),
            "server/routes.ts": ("backend_runtime", "backend_or_runtime"),
            "docs/architecture.md": ("requirements_docs", "documentation"),
            "config/settings.json": ("configuration_data", "configuration_or_schema"),
            "web/src/App.tsx": ("product_ui", "user_interface_or_source"),
        }
        for path, expected in cases.items():
            with self.subTest(path=path):
                self.assertEqual(classify_path(path), expected)

    def test_inventory_never_promotes_file_presence_to_tested(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").mkdir()
            (root / "src" / "feature.py").write_text(
                "def feature():\n    return True\n", encoding="utf-8"
            )
            records, signals = build_inventory(
                root, ["src/feature.py"], "a" * 40, "main"
            )
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["status"], "UNASSESSED")
            self.assertEqual(records[0]["production_status"], "NOT_READY")
            self.assertEqual(records[0]["evidence"], [])
            self.assertEqual(records[0]["heuristic_scan_status"], "SCANNED")
            self.assertEqual(signals, [])

    def test_heuristic_markers_are_review_signals_not_status_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").mkdir()
            (root / "src" / "feature.py").write_text(
                "# TODO: verify integration\n", encoding="utf-8"
            )
            records, signals = build_inventory(
                root, ["src/feature.py"], "b" * 40, "main"
            )
            self.assertEqual(records[0]["status"], "UNASSESSED")
            self.assertEqual(signals[0]["signal"], "todo")
            self.assertEqual(signals[0]["classification"], "HEURISTIC_ONLY")

    def test_symlinked_file_is_never_read_for_heuristic_signals(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            root.mkdir()
            outside = Path(temp) / "outside.md"
            outside.write_text(
                "TODO: this is outside the repository\n", encoding="utf-8"
            )
            (root / "linked.md").symlink_to(outside)
            records, signals = build_inventory(root, ["linked.md"], "c" * 40, "main")
            self.assertEqual(records[0]["heuristic_scan_status"], "SKIPPED_SYMLINK")
            self.assertEqual(signals, [])

    def test_parent_symlink_cannot_escape_repository_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            outside = Path(temp) / "outside"
            root.mkdir()
            outside.mkdir()
            (outside / "leak.md").write_text(
                "FIXME: outside content\n", encoding="utf-8"
            )
            (root / "escape").symlink_to(outside, target_is_directory=True)
            records, signals = build_inventory(
                root, ["escape/leak.md"], "d" * 40, "main"
            )
            self.assertEqual(
                records[0]["heuristic_scan_status"], "SKIPPED_OUTSIDE_ROOT"
            )
            self.assertEqual(signals, [])

    def test_oversized_text_file_is_skipped_and_recorded(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "large.md").write_text(
                "TODO " + "x" * MAX_TEXT_BYTES, encoding="utf-8"
            )
            records, signals = build_inventory(root, ["large.md"], "e" * 40, "main")
            self.assertEqual(records[0]["heuristic_scan_status"], "SKIPPED_TOO_LARGE")
            self.assertEqual(signals, [])

    def test_runner_rejects_output_directory_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            root.mkdir()
            outside = Path(temp) / "outside"
            outside.mkdir()
            (root / "artifacts").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink output directory"):
                run_scan(root, root / "artifacts")
            self.assertEqual(list(outside.iterdir()), [])

    def test_runner_rejects_symlinked_artifact_file_without_overwriting_target(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            root.mkdir()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "config",
                    "user.email",
                    "registry-test@example.invalid",
                ],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(root), "config", "user.name", "Registry Test"],
                check=True,
            )
            (root / "README.md").write_text("# test\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-qm", "test fixture"], check=True
            )
            output = root / "artifacts"
            output.mkdir()
            outside = Path(temp) / "outside.jsonl"
            outside.write_text("keep this file\n", encoding="utf-8")
            (output / "file_inventory.jsonl").symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "symlink output file"):
                run_scan(root, output)
            self.assertEqual(outside.read_text(encoding="utf-8"), "keep this file\n")

    def test_runner_accounts_for_every_tracked_path_and_writes_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "config",
                    "user.email",
                    "registry-test@example.invalid",
                ],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(root), "config", "user.name", "Registry Test"],
                check=True,
            )
            (root / "README.md").write_text("# test\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_sample.py").write_text(
                "import unittest\n", encoding="utf-8"
            )
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(
                ["git", "-C", str(root), "commit", "-qm", "test fixture"], check=True
            )

            output = root / "artifacts" / "registry"
            manifest = run_scan(root, output)
            self.assertTrue(manifest["all_tracked_paths_accounted_for"])
            self.assertEqual(manifest["tracked_file_count"], len(tracked_paths(root)))
            for filename in (
                "file_inventory.jsonl",
                "coverage.json",
                "heuristic_signals.jsonl",
                "run_manifest.json",
                "scan_history.jsonl",
            ):
                self.assertTrue((output / filename).is_file(), filename)
            coverage = json.loads(
                (output / "coverage.json").read_text(encoding="utf-8")
            )
            self.assertEqual(coverage["unique_path_count"], 2)
            self.assertEqual(coverage["status_counts"], {"UNASSESSED": 2})


if __name__ == "__main__":
    unittest.main()
