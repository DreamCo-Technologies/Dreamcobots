from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.production_readiness_ledger import build_entry, update_ledger

REPOSITORY = "DreamCo-Technologies/Dreamcobots"
SOURCE_SHA = "a" * 40


def write_artifacts(root: Path) -> None:
    payloads = {
        "run_manifest.json": {
            "repository": REPOSITORY,
            "generated_at": "2026-12-22T05:17:00Z",
            "source_sha": SOURCE_SHA,
            "tracked_file_count": 1234,
            "all_tracked_paths_accounted_for": True,
        },
        "coverage.json": {
            "source_sha": SOURCE_SHA,
            "tracked_file_count": 1234,
            "all_tracked_paths_accounted_for": True,
            "heuristic_signal_count": 17,
        },
        "github-recovery-inventory.json": {
            "repository": REPOSITORY,
            "source_commit_sha": SOURCE_SHA,
            "source_head_sha": SOURCE_SHA,
            "source_tree_sha": "b" * 40,
            "open_pull_requests": [{"number": 12}],
            "open_issues": [{"number": 34}],
            "workflow_runs": [{"id": 56}],
            "collection": {
                "branches": {"complete": True, "count": 3000},
                "open_pull_requests": {"complete": True, "count": 93},
                "open_issues": {"complete": True, "count": 200},
                "workflow_runs_in_window": {"complete": True, "count": 500},
            },
        },
        "recovery_queue.json": {
            "source_commit_sha": SOURCE_SHA,
            "repository": REPOSITORY,
            "summary": {
                "task_count": 293,
                "open_issues": 200,
                "open_pull_requests": 93,
            },
            "safety": {"mutations_performed": False},
        },
        "branch_audit_state.json": {
            "repository": REPOSITORY,
            "schema_version": "1.1",
            "default_branch": "main",
            "default_branch_sha": "c" * 40,
            "branch_count": 3000,
            "completed_full_cycle": False,
            "pending_count": 800,
            "status_counts": {"DIVERGED_WITH_UNIQUE_WORK": 1200},
        },
    }
    for name, value in payloads.items():
        (root / name).write_text(json.dumps(value), encoding="utf-8")
    for name in (
        "file_inventory.jsonl",
        "heuristic_signals.jsonl",
        "scan_history.jsonl",
        "branch-cleanup-dry-run.txt",
    ):
        (root / name).write_text("evidence\n", encoding="utf-8")


class ProductionReadinessLedgerTests(unittest.TestCase):
    def test_build_entry_binds_exact_source_and_all_artifact_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts = Path(temp) / "artifacts"
            artifacts.mkdir()
            write_artifacts(artifacts)
            entry = build_entry(
                artifacts, REPOSITORY, "12345", "https://github.com/example/run"
            )
            self.assertEqual(entry["source_sha"], SOURCE_SHA)
            self.assertEqual(entry["source_head_sha"], SOURCE_SHA)
            self.assertEqual(entry["tracked_file_count"], 1234)
            self.assertEqual(entry["branch_audit"]["pending_count"], 800)
            self.assertEqual(entry["github_open_pr_count"], 1)
            self.assertEqual(len(entry["artifact_sha256"]), 9)

    def test_update_ledger_is_idempotent_for_a_run_id(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts = Path(temp) / "artifacts"
            artifacts.mkdir()
            write_artifacts(artifacts)
            ledger = Path(temp) / "ledger"
            first = update_ledger(artifacts, ledger, REPOSITORY, "12345")
            second = update_ledger(artifacts, ledger, REPOSITORY, "12345")
            self.assertEqual(first["snapshot_count"], 1)
            self.assertEqual(second["snapshot_count"], 1)
            rows = [
                json.loads(line)
                for line in (ledger / "history.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["run_id"], "12345")
            self.assertTrue((ledger / "latest.json").is_file())
            self.assertTrue((ledger / "index.json").is_file())

    def test_rejects_mismatched_source_sha_between_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts = Path(temp)
            write_artifacts(artifacts)
            inventory_path = artifacts / "github-recovery-inventory.json"
            inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
            inventory["source_commit_sha"] = "d" * 40
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            with self.assertRaisesRegex(
                ValueError, "same repository and source commit SHA"
            ):
                build_entry(artifacts, REPOSITORY, "12345")

    def test_rejects_missing_evidence_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts = Path(temp)
            write_artifacts(artifacts)
            (artifacts / "branch_audit_state.json").unlink()
            with self.assertRaisesRegex(ValueError, "artifact is incomplete"):
                build_entry(artifacts, REPOSITORY, "12345")

    def test_ledger_workflow_only_writes_from_main_after_registry_success(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github"
            / "workflows"
            / "production-readiness-registry.yml"
        )
        text = workflow.read_text(encoding="utf-8")
        registry_job = text.split("  registry:", 1)[1].split("  persist-ledger:", 1)[0]
        ledger_job = text.split("  persist-ledger:", 1)[1]
        self.assertIn("name: Persist durable production-readiness history", ledger_job)
        self.assertIn("needs: registry", ledger_job)
        self.assertIn("github.ref == 'refs/heads/main'", ledger_job)
        self.assertIn("ref: ${{ github.sha }}", ledger_job)
        self.assertNotIn("ref: main", ledger_job)
        self.assertLess(
            ledger_job.index("git show FETCH_HEAD:ledger/history.jsonl"),
            ledger_job.index("python -m tools.production_readiness_ledger"),
        )
        self.assertIn("contents: write", ledger_job)
        self.assertIn("actions: read", ledger_job)
        self.assertIn("Upload machine-readable evidence", registry_job)
        self.assertNotIn("contents: write", registry_job)

    def test_rejects_existing_history_from_another_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifacts = root / "artifacts"
            artifacts.mkdir()
            write_artifacts(artifacts)
            ledger = root / "ledger"
            ledger.mkdir()
            (ledger / "history.jsonl").write_text(
                json.dumps(
                    {
                        "schema": "dreamco.production_readiness_history_entry.v1",
                        "run_id": "999",
                        "repository": "other/repo",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "cross-repository"):
                update_ledger(artifacts, ledger, REPOSITORY, "12345")

    def test_rejects_symlink_ledger_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifacts = root / "artifacts"
            artifacts.mkdir()
            write_artifacts(artifacts)
            outside = root / "outside"
            outside.mkdir()
            ledger_link = root / "ledger"
            ledger_link.symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink ledger directory"):
                update_ledger(artifacts, ledger_link, REPOSITORY, "12345")


if __name__ == "__main__":
    unittest.main()
