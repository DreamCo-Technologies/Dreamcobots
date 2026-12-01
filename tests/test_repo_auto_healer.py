import json
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_healer_plan_mode_is_read_only_and_explicit(tmp_path, monkeypatch, capsys):
    repo = _repo(tmp_path / "repo")
    monkeypatch.setattr(sys, "argv", ["repo_auto_healer.py", "--repo-path", str(repo), "--branch", "feat/test-heal"])
    assert repo_auto_healer.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["result"] == "PLAN_ONLY"
    assert report["main_push"] is False
    assert report["conflict_policy"] == "abort_all_conflicts_for_human_review"
    assert not subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, check=True).stdout


def test_healer_refuses_main_branch(tmp_path, monkeypatch):
    repo = _repo(tmp_path / "repo")
    monkeypatch.setattr(sys, "argv", ["repo_auto_healer.py", "--repo-path", str(repo), "--branch", "main"])
    with pytest.raises(SystemExit):
        repo_auto_healer.main()


def test_healer_refuses_dirty_worktree(tmp_path, monkeypatch):
    repo = _repo(tmp_path / "repo")
    (repo / "untracked.txt").write_text("preserve me", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["repo_auto_healer.py", "--repo-path", str(repo), "--branch", "feat/test-heal"])
    with pytest.raises(SystemExit):
        repo_auto_healer.main()
