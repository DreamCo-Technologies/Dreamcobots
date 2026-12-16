from pathlib import Path
import subprocess
import sys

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
    real_run = subprocess.run

    def fake_run(args, *positional, **kwargs):
        if args[:3] == [sys.executable, "-m", "pytest"]:
            assert set(kwargs["env"]).issubset({
                "PATH", "HOME", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL",
                "PYTHONDONTWRITEBYTECODE",
            })
            return subprocess.CompletedProcess(args, 5, "no tests ran", "")
        return real_run(args, *positional, **kwargs)

    monkeypatch.setattr(subprocess, "run", fake_run)
    (tmp_path / "sample.py").write_text("VALUE = 1\n", encoding="utf-8")
    passed, output, count = pytest_gate(tmp_path)
    assert not passed
    assert count == 0
    assert "TEST_COLLECTION_FAILED" in output
