import json
import subprocess
import sys
import unittest
from pathlib import Path

from scripts import repo_auto_healer


def _repo(path: Path, branch: str = "feat/test-heal") -> Path:
    path.mkdir()
    subprocess.run(["git", "init", "-b", branch], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "DreamCo Tests"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "tests@example.invalid"], cwd=path, check=True)
    (path / "README.md").write_text("fixture\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=path, check=True)
    subprocess.run(["git", "commit", "-m", "test: initial fixture"], cwd=path, check=True, capture_output=True)
    return path


class RepoAutoHealerTests(unittest.TestCase):
    def test_healer_plan_mode_is_read_only_and_explicit(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            repo = _repo(Path(directory) / "repo")
            original_argv = sys.argv
            try:
                sys.argv = ["repo_auto_healer.py", "--repo-path", str(repo), "--branch", "feat/test-heal"]
                from io import StringIO
                from contextlib import redirect_stdout
                output = StringIO()
                with redirect_stdout(output):
                    self.assertEqual(repo_auto_healer.main(), 0)
                report = json.loads(output.getvalue())
                self.assertEqual(report["result"], "PLAN_ONLY")
                self.assertFalse(report["main_push"])
                self.assertEqual(report["conflict_policy"], "abort_all_conflicts_for_human_review")
                self.assertEqual(subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, check=True).stdout, "")
            finally:
                sys.argv = original_argv

    def test_healer_refuses_main_branch(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            repo = _repo(Path(directory) / "repo")
            original_argv = sys.argv
            try:
                sys.argv = ["repo_auto_healer.py", "--repo-path", str(repo), "--branch", "main"]
                with self.assertRaises(SystemExit):
                    repo_auto_healer.main()
            finally:
                sys.argv = original_argv

    def test_healer_refuses_dirty_worktree(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            repo = _repo(Path(directory) / "repo")
            (repo / "untracked.txt").write_text("preserve me", encoding="utf-8")
            original_argv = sys.argv
            try:
                sys.argv = ["repo_auto_healer.py", "--repo-path", str(repo), "--branch", "feat/test-heal"]
                with self.assertRaises(SystemExit):
                    repo_auto_healer.main()
            finally:
                sys.argv = original_argv


if __name__ == "__main__":
    unittest.main()
