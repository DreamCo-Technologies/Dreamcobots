from __future__ import annotations

import subprocess
import sys

import pytest

from buddy.builder.verified_change import ChangeRefused, ship, verify

PASS = [sys.executable, "-c", "pass"]
FAIL = [sys.executable, "-c", "raise SystemExit(3)"]


def git(cwd, *args):
    command = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args]
    return subprocess.run(
        command, cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "--bare", "remote.git")
    path = tmp_path / "work"
    path.mkdir()
    git(path, "init", "-q")
    git(path, "remote", "add", "origin", str(tmp_path / "remote.git"))
    (path / "a.txt").write_text("saved")
    git(path, "add", ".")
    git(path, "commit", "-qm", "first")
    return path


def test_checks_see_the_commit_and_leave_the_working_files_alone(repo):
    (repo / "a.txt").write_text("unsaved")
    check = [sys.executable, "-c", "assert open('a.txt').read() == 'saved'"]
    assert verify(repo, "HEAD", [check])["passed"] is True
    assert (repo / "a.txt").read_text() == "unsaved"
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_checks_do_not_receive_secrets(repo, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "made-up")
    check = [sys.executable, "-c", "import os; assert 'GITHUB_TOKEN' not in os.environ"]
    assert verify(repo, "HEAD", [check])["passed"] is True


@pytest.mark.parametrize(
    "check",
    [FAIL, ["no-such-program"], [sys.executable, "-c", "open('new.txt', 'w').close()"]],
)
def test_failures_missing_programs_and_stray_files_do_not_pass(repo, check):
    assert verify(repo, "HEAD", [PASS, check])["passed"] is False


def test_slow_checks_time_out(repo):
    slow = [sys.executable, "-c", "import time; time.sleep(30)"]
    receipt = verify(repo, "HEAD", [slow], timeout=1)
    assert receipt["passed"] is False
    assert receipt["checks"][0]["exit_code"] is None


def test_passing_approved_commit_is_pushed_exactly(repo):
    receipt = ship(repo, "HEAD", [PASS], "buddy/fix-1", lambda *_: True)
    assert (
        git(repo, "ls-remote", "origin", "buddy/fix-1").split()[0] == receipt["commit"]
    )


@pytest.mark.parametrize(
    ("branch", "check", "answer"),
    [
        ("buddy/x", FAIL, True),
        ("buddy/x", PASS, False),
        ("buddy/x", PASS, "yes"),
        ("main", PASS, True),
        ("buddy/../main", PASS, True),
        ("refs/heads/main", PASS, True),
    ],
)
def test_nothing_is_pushed_without_checks_approval_and_a_buddy_branch(
    repo, branch, check, answer
):
    with pytest.raises(ChangeRefused):
        ship(repo, "HEAD", [check], branch, lambda *_: answer)
    assert git(repo, "ls-remote", "origin") == ""


def test_existing_work_is_never_overwritten(repo):
    ship(repo, "HEAD", [PASS], "buddy/fix-1", lambda *_: True)
    before = git(repo, "ls-remote", "origin", "buddy/fix-1")
    git(repo, "commit", "-q", "--amend", "-m", "rewritten")
    with pytest.raises(ChangeRefused):
        ship(repo, "HEAD", [PASS], "buddy/fix-1", lambda *_: True)
    assert git(repo, "ls-remote", "origin", "buddy/fix-1") == before
