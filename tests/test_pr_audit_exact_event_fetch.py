"""Run the real patch-fetch workflow against isolated Git data fixtures."""

import os
import subprocess
from pathlib import Path
from textwrap import dedent

import pytest

WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github/workflows/dreamco-pr-review-issue-gate.yml"
)


def git(path, *args):
    return subprocess.run(
        ["git", "-C", str(path), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def audit_repo(tmp_path):
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-b", "main")
    git(origin, "config", "user.name", "Fixture")
    git(origin, "config", "user.email", "fixture@example.invalid")
    (origin / "sample.txt").write_text("base\n")
    git(origin, "add", "sample.txt")
    git(origin, "commit", "-m", "base")
    base = git(origin, "rev-parse", "HEAD")
    git(origin, "branch", "trusted")
    git(origin, "switch", "-c", "pr")
    (origin / "sample.txt").write_text("changed by PR\n")
    git(origin, "commit", "-am", "head")
    head = git(origin, "rev-parse", "HEAD")
    git(origin, "switch", "main")
    git(origin, "merge", "--no-ff", "pr", "-m", "merge")
    merge = git(origin, "rev-parse", "HEAD")
    git(origin, "update-ref", "refs/pull/1/merge", merge)
    checkout = tmp_path / "checkout"
    git(
        tmp_path,
        "clone",
        "--depth=1",
        "--branch",
        "trusted",
        origin.as_uri(),
        str(checkout),
    )
    env = {
        "REPOSITORY": "example/repository",
        "PR_NUMBER": "1",
        "EXPECTED_BASE_SHA": base,
        "EXPECTED_HEAD_SHA": head,
        "EXPECTED_MERGE_SHA": merge,
    }
    return origin, checkout, env


def fetch_patch(checkout, env):
    workflow = WORKFLOW.read_text(encoding="utf-8")
    step = workflow.split("- name: Fetch PR patch", 1)[1].split("- name:", 1)[0]
    shell = dedent(step.split("run: |", 1)[1])
    result = subprocess.run(
        ["bash", "-c", shell],
        check=False,
        cwd=checkout,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
    )
    assert git(checkout, "rev-parse", "HEAD") == git(checkout, "rev-parse", "trusted")
    assert (checkout / "sample.txt").read_text() == "base\n"
    return result, checkout / "artifacts/pr-audit"


def test_fetches_exact_commit_when_merge_ref_disappears(audit_repo):
    origin, checkout, env = audit_repo
    git(origin, "update-ref", "-d", "refs/pull/1/merge")
    result, artifacts = fetch_patch(checkout, env)
    assert result.returncode == 0, result.stderr
    assert "+changed by PR" in (artifacts / "pr.patch").read_text()
    receipt = (artifacts / "patch-fetch-status.txt").read_text()
    assert "status=verified" in receipt
    assert f"merge={env['EXPECTED_MERGE_SHA']}" in receipt


def test_moving_merge_ref_cannot_substitute_a_different_commit(audit_repo):
    origin, checkout, env = audit_repo
    # Actual exact merge object still exists, but PR ref moved to a different object.
    git(origin, "update-ref", "refs/pull/1/merge", env["EXPECTED_HEAD_SHA"])
    result, artifacts = fetch_patch(checkout, env)
    assert result.returncode == 0, result.stderr
    assert "+changed by PR" in (artifacts / "pr.patch").read_text()


def test_missing_event_commit_ref_fallback_is_fail_closed(audit_repo):
    _, checkout, env = audit_repo
    env["EXPECTED_MERGE_SHA"] = "1" * 40
    result, artifacts = fetch_patch(checkout, env)
    assert result.returncode != 0
    assert not (artifacts / "pr.patch").exists()
    assert (
        "reason=revision_mismatch" in (artifacts / "patch-fetch-status.txt").read_text()
    )


@pytest.mark.parametrize("key", ["EXPECTED_HEAD_SHA", "EXPECTED_BASE_SHA"])
def test_wrong_event_parent_is_rejected(audit_repo, key):
    _, checkout, env = audit_repo
    env[key] = "2" * 40
    result, artifacts = fetch_patch(checkout, env)
    assert result.returncode != 0
    assert not (artifacts / "pr.patch").exists()
    assert "status=blocked" in (artifacts / "patch-fetch-status.txt").read_text()


def test_unavailable_merge_object_keeps_failure_receipt(audit_repo):
    origin, checkout, env = audit_repo
    git(origin, "update-ref", "-d", "refs/pull/1/merge")
    env["EXPECTED_MERGE_SHA"] = "3" * 40
    result, artifacts = fetch_patch(checkout, env)
    assert result.returncode != 0
    assert not (artifacts / "pr.patch").exists()
    assert "reason=fetch_failed" in (artifacts / "patch-fetch-status.txt").read_text()
