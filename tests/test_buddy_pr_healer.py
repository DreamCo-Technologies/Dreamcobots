from pathlib import Path
import subprocess

from scripts.buddy_pr_healer import pytest_gate, redact, root_cause


def test_redact_removes_common_secret_shapes() -> None:
    value = redact("Authorization: Bearer abcdefghijklmnop API_KEY=secret-value")
    assert "abcdefghijklmnop" not in value
    assert "secret-value" not in value


def test_root_cause_classifies_observed_failure() -> None:
    pr = {"merge_conflict": False, "blocked_checks": []}
    assert "missing_dependency_or_import" in root_cause(pr, "ModuleNotFoundError: No module named 'yaml'")


def test_root_cause_does_not_treat_approval_gate_as_code_failure() -> None:
    pr = {"merge_conflict": False, "blocked_checks": ["workflow approval"]}
    assert root_cause(pr, "") == ["blocked_workflow_approval"]


def test_pytest_gate_rejects_empty_collection(tmp_path: Path, monkeypatch) -> None:
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 5, "no tests ran", "")
    monkeypatch.setattr(subprocess, "run", fake_run)
    passed, output, count = pytest_gate(tmp_path)
    assert not passed
    assert count == 0
    assert "TEST_COLLECTION_FAILED" in output
