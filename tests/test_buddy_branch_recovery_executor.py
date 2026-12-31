from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.buddy_branch_recovery_executor import (
    classify_recovery,
    find_merge_base,
    prepare_recovery,
    recovery_branch_name,
    validate_source_branch,
)


class BuddyBranchRecoveryExecutorTests(unittest.TestCase):
    def test_classifies_recovery_without_discarding_unique_work(self):
        self.assertEqual(classify_recovery(0, 5000), "ALREADY_IN_MAIN")
        self.assertEqual(classify_recovery(0, 0), "UP_TO_DATE")
        self.assertEqual(classify_recovery(1, 0), "AHEAD_OF_MAIN")
        self.assertEqual(classify_recovery(3, 5000), "READY_FOR_REBASE")
        self.assertEqual(
            classify_recovery(101, 5000, max_unique_commits=100),
            "MANUAL_REVIEW_TOO_MANY_COMMITS",
        )
        self.assertEqual(classify_recovery(None, None, False), "UNRELATED_HISTORY")

    def test_merge_base_distinguishes_unrelated_history_from_git_errors(self):
        no_base = subprocess.CompletedProcess(
            ["git", "merge-base"], 1, stdout="", stderr=""
        )
        with patch(
            "tools.buddy_branch_recovery_executor.subprocess.run", return_value=no_base
        ):
            self.assertIsNone(find_merge_base("a" * 40, "b" * 40))

        failure = subprocess.CompletedProcess(
            ["git", "merge-base"], 128, stdout="", stderr="fatal: missing object"
        )
        with (
            patch("tools.buddy_branch_recovery_executor.run_git", return_value=failure),
            self.assertRaisesRegex(RuntimeError, "missing object"),
        ):
            find_merge_base("a" * 40, "b" * 40)

        with (
            patch(
                "tools.buddy_branch_recovery_executor.subprocess.run",
                side_effect=subprocess.TimeoutExpired(["git", "merge-base"], 180),
            ),
            self.assertRaisesRegex(RuntimeError, "could not complete"),
        ):
            find_merge_base("a" * 40, "b" * 40)

    def test_validates_source_branch_names(self):
        self.assertEqual(
            validate_source_branch("feature/safe-branch"), "feature/safe-branch"
        )
        for value in ("../main", "feature//bad", "feature/..", "-option", "bad branch"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_source_branch(value)

    def _run(self, *args, cwd: Path) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode:
            raise AssertionError(result.stderr or result.stdout)
        return result.stdout.strip()

    def _repository(self, root: Path, conflict: bool = False):
        remote = root / "remote.git"
        work = root / "work"
        self._run("init", "--bare", str(remote), cwd=root)
        self._run("clone", str(remote), str(work), cwd=root)
        self._run("config", "user.name", "Test User", cwd=work)
        self._run("config", "user.email", "test@example.invalid", cwd=work)
        self._run("checkout", "-b", "main", cwd=work)
        (work / "shared.txt").write_text("base\n", encoding="utf-8")
        self._run("add", "shared.txt", cwd=work)
        self._run("commit", "-m", "base", cwd=work)
        self._run("push", "-u", "origin", "main", cwd=work)
        self._run("checkout", "-b", "feature/unique", cwd=work)
        if conflict:
            (work / "shared.txt").write_text("feature\n", encoding="utf-8")
            self._run("add", "shared.txt", cwd=work)
        else:
            (work / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")
            self._run("add", "feature.py", cwd=work)
        self._run("commit", "-m", "unique feature work", cwd=work)
        source_sha = self._run("rev-parse", "HEAD", cwd=work)
        self._run("push", "-u", "origin", "feature/unique", cwd=work)
        self._run("checkout", "main", cwd=work)
        if conflict:
            (work / "shared.txt").write_text("main\n", encoding="utf-8")
        else:
            (work / "main.txt").write_text("main change\n", encoding="utf-8")
        self._run("add", ".", cwd=work)
        self._run("commit", "-m", "main advances", cwd=work)
        self._run("push", "origin", "main", cwd=work)
        return work, source_sha

    def test_prepare_recovery_rebases_in_isolation_and_preserves_source_ref(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            work, source_sha = self._repository(root)
            previous = Path.cwd()
            try:
                os.chdir(work)
                report = prepare_recovery(
                    "feature/unique",
                    output_dir=root / "artifacts",
                )
                self.assertEqual(report["status"], "READY_FOR_CI")
                self.assertTrue(report["rebase_performed"])
                self.assertEqual(report["source_sha"], source_sha)
                self.assertEqual(report["main_branch"], "main")
                self.assertEqual(
                    self._run(
                        "rev-parse", "refs/remotes/origin/feature/unique", cwd=work
                    ),
                    source_sha,
                )
                self.assertTrue(
                    (root / "artifacts" / "buddy_branch_recovery.bundle").is_file()
                )
                self.assertNotEqual(report["recovery_head_sha"], source_sha)
            finally:
                os.chdir(previous)

    def test_conflicting_rebase_aborts_without_modifying_source_ref(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            work, source_sha = self._repository(root, conflict=True)
            previous = Path.cwd()
            try:
                os.chdir(work)
                report = prepare_recovery(
                    "feature/unique",
                    output_dir=root / "artifacts",
                )
                self.assertEqual(report["status"], "CONFLICTED")
                self.assertTrue(report["conflict_paths"])
                self.assertEqual(
                    self._run(
                        "rev-parse", "refs/remotes/origin/feature/unique", cwd=work
                    ),
                    source_sha,
                )
                self.assertFalse(
                    (root / "artifacts" / "buddy_branch_recovery.bundle").exists()
                )
            finally:
                os.chdir(previous)

    def test_default_branch_cannot_be_used_as_recovery_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            work, _ = self._repository(root)
            previous = Path.cwd()
            try:
                os.chdir(work)
                with self.assertRaises(ValueError):
                    prepare_recovery("main", output_dir=root / "artifacts")
            finally:
                os.chdir(previous)

    def test_recovery_branch_name_is_deterministic_and_safe(self):
        name = recovery_branch_name("feature/my work", "a" * 40)
        self.assertTrue(name.startswith("buddy/recovery/feature-my-work-"))
        self.assertTrue(name.endswith("a" * 10))


if __name__ == "__main__":
    unittest.main()
