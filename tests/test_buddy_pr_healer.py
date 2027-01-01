import os
import subprocess
import sys
from pathlib import Path

from scripts import buddy_pr_healer
from scripts.buddy_pr_healer import (
    is_healer_owned_pr,
    pytest_gate,
    redact,
    resolve_token,
    root_cause,
    strip_process_secrets,
)


def test_resolve_token_accepts_dedicated_healer_secret(monkeypatch) -> None:
    monkeypatch.setenv("BUDDY_HEALER_TOKEN", "dedicated-test-token")
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert resolve_token() == "dedicated-test-token"


def test_strip_process_secrets_removes_dedicated_and_common_credentials(
    monkeypatch,
) -> None:
    monkeypatch.setenv("BUDDY_HEALER_TOKEN", "dedicated-test-token")
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-aws-key")
    monkeypatch.setenv("GH_TOKEN", "test-gh-token")
    strip_process_secrets()
    assert "BUDDY_HEALER_TOKEN" not in os.environ
    assert "OPENAI_API_KEY" not in os.environ
    assert "AWS_SECRET_ACCESS_KEY" not in os.environ
    assert "GH_TOKEN" not in os.environ


def test_workflow_passes_the_dedicated_secret_name() -> None:
    workflow = (
        Path(__file__).resolve().parents[1]
        / ".github"
        / "workflows"
        / "buddy-autonomous-pr-healer.yml"
    )
    source = workflow.read_text(encoding="utf-8")
    assert "BUDDY_HEALER_TOKEN: ${{ secrets.BUDDY_HEALER_TOKEN }}" in source
    assert "GH_TOKEN: ${{ secrets.BUDDY_HEALER_TOKEN }}" not in source
    assert "GITHUB_TOKEN: ${{ secrets.BUDDY_HEALER_TOKEN }}" not in source


def test_script_entrypoint_help_resolves_repo_package() -> None:
    repository_root = Path(__file__).resolve().parents[1]
    script = repository_root / "scripts" / "buddy_pr_healer.py"
    result = subprocess.run(
        [sys.executable, str(script), "--help"],
        cwd=repository_root,
        check=False,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0
    assert "--limit" in result.stdout


def test_redact_removes_common_secret_shapes() -> None:
    value = redact("Authorization: Bearer abcdefghijklmnop API_KEY=secret-value")
    assert "abcdefghijklmnop" not in value
    assert "secret-value" not in value


def test_root_cause_classifies_observed_failure() -> None:
    pr = {"merge_conflict": False, "blocked_checks": []}
    assert "missing_dependency_or_import" in root_cause(
        pr, "ModuleNotFoundError: No module named 'yaml'"
    )


def test_root_cause_does_not_treat_approval_gate_as_code_failure() -> None:
    pr = {"merge_conflict": False, "blocked_checks": ["workflow approval"]}
    assert root_cause(pr, "") == ["blocked_workflow_approval"]


def test_pytest_gate_uses_network_disabled_read_only_container(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("BUDDY_TEST_SANDBOX_IMAGE", "buddy-test:unit")
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        if "--collect-only" in args:
            return subprocess.CompletedProcess(args, 0, "1 test collected", "")
        return subprocess.CompletedProcess(args, 0, "1 passed", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    (tmp_path / "sample.py").write_text("VALUE = 1", encoding="utf-8")
    passed, _output, count, passed_count, skipped_count = pytest_gate(tmp_path)
    assert passed
    assert (count, passed_count, skipped_count) == (1, 1, 0)
    assert len(calls) == 2
    command, kwargs = calls[0]
    assert command[:3] == ["docker", "run", "--rm"]
    assert "--network=none" in command
    assert "--read-only" in command
    assert "--cap-drop=ALL" in command
    assert "--security-opt=no-new-privileges" in command
    assert "--pids-limit=256" in command
    assert "--memory=6g" in command
    assert "--mount" in command
    mount = command[command.index("--mount") + 1]
    assert mount.endswith(",readonly")
    assert (
        command[-4:] == ["python", "-m", "pytest", "--collect-only"]
        or "--collect-only" in command
    )
    assert set(kwargs["env"]).issubset({"PATH", "LANG", "LC_ALL"})
    assert "BUDDY_HEALER_TOKEN" not in kwargs["env"]
    assert "GITHUB_TOKEN" not in kwargs["env"]


def test_pytest_gate_fails_closed_without_sandbox_image(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.delenv("BUDDY_TEST_SANDBOX_IMAGE", raising=False)
    passed, output, count, passed_count, skipped_count = pytest_gate(tmp_path)
    assert not passed
    assert "SANDBOX_IMAGE_REQUIRED" in output
    assert (count, passed_count, skipped_count) == (0, 0, 0)


def test_pytest_gate_rejects_empty_collection(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("BUDDY_TEST_SANDBOX_IMAGE", "buddy-test:unit")

    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 5, "no tests ran", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    (tmp_path / "sample.py").write_text("VALUE = 1\\n", encoding="utf-8")
    passed, output, count, passed_count, skipped_count = pytest_gate(tmp_path)
    assert not passed
    assert (count, passed_count, skipped_count) == (0, 0, 0)
    assert "TEST_COLLECTION_FAILED" in output


def test_root_cause_classifies_mainline_drift() -> None:
    pr = {"merge_conflict": False, "blocked_checks": [], "behind_main_by": 7}
    assert root_cause(pr, "") == ["mainline_drift"]


def test_workflow_triggers_on_failed_check_suite_and_retains_manual_schedule() -> None:
    workflow = (
        Path(__file__).resolve().parents[1]
        / ".github"
        / "workflows"
        / "buddy-autonomous-pr-healer.yml"
    )
    source = workflow.read_text(encoding="utf-8")
    assert "check_suite:" in source
    assert "types: [completed]" in source
    assert "github.event.check_suite.conclusion == 'failure'" in source
    assert "github.event.check_suite.head_branch != 'main'" in source
    assert "ref: main" in source
    assert "BUDDY_TEST_SANDBOX_IMAGE" in source
    assert "docker build" in source
    assert "--network=none" in (
        Path(__file__).resolve().parents[1] / "scripts" / "buddy_pr_healer.py"
    ).read_text(encoding="utf-8")
    assert "schedule:" in source
    assert "workflow_dispatch:" in source


def test_healer_does_not_select_its_own_pr_or_generated_repair_pr() -> None:
    assert is_healer_owned_pr(
        "codex/autonomous-pr-healer-distillation", "Add Buddy PR healer"
    )
    assert is_healer_owned_pr(
        "buddy-healer/pr-123-abcdef12-12345678", "Verified repair"
    )
    assert not is_healer_owned_pr("fix/ordinary-test-failure", "Fix failing test")


def test_list_broken_includes_green_prs_that_are_behind_main(monkeypatch) -> None:
    sha = "a" * 40
    main_sha = "b" * 40
    responses = {
        "/pulls?state=open&per_page=100&page=1&sort=updated&direction=asc": [
            {"number": 123}
        ],
        "/issues/123/comments?per_page=100&sort=updated&direction=desc": [],
        "/branches/main": {"commit": {"sha": main_sha}},
        "/pulls/123": {
            "title": "Feature PR",
            "head": {
                "sha": sha,
                "ref": "feature/test",
                "repo": {"full_name": "DreamCo-Technologies/Dreamcobots"},
            },
            "base": {"ref": "main"},
            "mergeable": True,
            "draft": False,
        },
        f"/commits/{sha}/check-runs?per_page=100": {"check_runs": []},
        f"/compare/{main_sha}...{sha}": {"behind_by": 7},
    }
    monkeypatch.setattr(
        buddy_pr_healer, "api", lambda path, *args, **kwargs: responses[path]
    )
    result = buddy_pr_healer.list_broken(50)
    assert len(result) == 1
    assert result[0]["behind_main_by"] == 7
    assert result[0]["reconcile_base"] == "main"
    assert result[0]["failed_checks"] == []


def test_list_broken_skips_pr_already_triaged_for_exact_head_and_main(
    monkeypatch,
) -> None:
    head_sha = "a" * 40
    main_sha = "b" * 40
    signal_sha = buddy_pr_healer.triage_signal_sha([], True, 0)
    marker = buddy_pr_healer.triage_marker(head_sha, main_sha, signal_sha)
    responses = {
        "/branches/main": {"commit": {"sha": main_sha}},
        "/pulls?state=open&per_page=100&page=1&sort=updated&direction=asc": [
            {"number": 123}
        ],
        "/pulls/123": {
            "title": "Already triaged PR",
            "head": {
                "sha": head_sha,
                "ref": "feature/test",
                "repo": {"full_name": "DreamCo-Technologies/Dreamcobots"},
            },
            "base": {"ref": "main"},
            "mergeable": False,
            "draft": False,
        },
        "/issues/123/comments?per_page=100&sort=updated&direction=desc": [
            {"body": marker}
        ],
        f"/commits/{head_sha}/check-runs?per_page=100": {"check_runs": []},
        f"/compare/{main_sha}...{head_sha}": {"behind_by": 0},
    }
    monkeypatch.setattr(
        buddy_pr_healer, "api", lambda path, *args, **kwargs: responses[path]
    )
    assert buddy_pr_healer.list_broken(50) == []


def test_record_triage_marker_persists_only_exact_sha_and_result(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(
        buddy_pr_healer,
        "api",
        lambda path, method="GET", payload=None: (
            calls.append((path, method, payload)) or {}
        ),
    )
    pr = {
        "number": 123,
        "sha": "a" * 40,
        "main_sha": "b" * 40,
        "triage_signal_sha": "c" * 16,
    }
    buddy_pr_healer.record_triage_marker(
        pr, {"status": "escalated", "reason": "manual_conflict_review_required"}
    )
    assert len(calls) == 1
    path, method, payload = calls[0]
    assert path == "/issues/123/comments"
    assert method == "POST"
    assert (
        buddy_pr_healer.triage_marker(
            pr["sha"], pr["main_sha"], pr["triage_signal_sha"]
        )
        in payload["body"]
    )
    assert "manual_conflict_review_required" in payload["body"]


def test_record_triage_marker_does_not_mark_retryable_main_advance(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(
        buddy_pr_healer,
        "api",
        lambda *args, **kwargs: calls.append((args, kwargs)) or {},
    )
    buddy_pr_healer.record_triage_marker(
        {
            "number": 123,
            "sha": "a" * 40,
            "main_sha": "b" * 40,
            "triage_signal_sha": "c" * 16,
        },
        {
            "status": "escalated",
            "reason": "main_advanced_during_repair_retry_against_latest_main",
        },
    )
    assert calls == []


def test_format_python_files_runs_ruff_and_black_only_for_changed_python_files(
    monkeypatch, tmp_path
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "src" / "app.py").write_text("value=1\\n", encoding="utf-8")
    (tmp_path / "tests" / "test_app.py").write_text(
        "def test_value():\\n    assert True\\n", encoding="utf-8"
    )
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(buddy_pr_healer.subprocess, "run", fake_run)
    passed, _output = buddy_pr_healer.format_python_files(
        tmp_path, ["src/app.py", "README.md", "tests/test_app.py", "missing.py"]
    )

    expected_files = ["src/app.py", "tests/test_app.py"]
    assert passed
    assert [call[0] for call in calls] == [
        ["ruff", "format", *expected_files],
        ["ruff", "check", "--fix", *expected_files],
        ["ruff", "check", *expected_files],
        ["black", "--check", *expected_files],
    ]


def test_format_python_files_fails_closed_on_formatter_error(
    monkeypatch, tmp_path
) -> None:
    (tmp_path / "broken.py").write_text("value=1\\n", encoding="utf-8")
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1, "", "formatter failed")

    monkeypatch.setattr(buddy_pr_healer.subprocess, "run", fake_run)
    passed, output = buddy_pr_healer.format_python_files(tmp_path, ["broken.py"])

    assert not passed
    assert len(calls) == 1
    assert "ruff failed" in output


def test_format_python_files_skips_non_python_changes(monkeypatch, tmp_path) -> None:
    calls = []
    monkeypatch.setattr(
        buddy_pr_healer.subprocess,
        "run",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    passed, _output = buddy_pr_healer.format_python_files(
        tmp_path, ["README.md", "src/app.ts"]
    )
    assert passed
    assert calls == []


def test_pytest_gate_rejects_all_skipped_test_runs(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("BUDDY_TEST_SANDBOX_IMAGE", "buddy-test:unit")

    def fake_run(args, **kwargs):
        if "--collect-only" in args:
            return subprocess.CompletedProcess(args, 0, "4 tests collected", "")
        return subprocess.CompletedProcess(args, 0, "4 skipped in 0.01s", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    (tmp_path / "sample.py").write_text("VALUE = 1\\n", encoding="utf-8")
    passed, output, collected, passed_count, skipped_count = pytest_gate(tmp_path)
    assert not passed
    assert collected == 4
    assert passed_count == 0
    assert skipped_count == 4
    assert "no test actually passed" in output


def test_format_python_files_refuses_symlinked_python_targets(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-buddy-healer.py"
    outside.write_text("value = 1\\n", encoding="utf-8")
    link = tmp_path / "candidate.py"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        import pytest

        pytest.skip("file symlinks are unavailable on this platform")
    passed, output = buddy_pr_healer.format_python_files(tmp_path, ["candidate.py"])
    assert not passed
    assert "symlinked Python path" in output
    assert outside.read_text(encoding="utf-8") == "value = 1\\n"


def test_missing_token_readiness_is_blocked_without_execution(tmp_path) -> None:
    import json
    import os
    import subprocess

    workflow = (
        Path(__file__).resolve().parents[1]
        / ".github"
        / "workflows"
        / "buddy-autonomous-pr-healer.yml"
    )
    source = workflow.read_text(encoding="utf-8")
    assert "needs: readiness" in source
    assert "if: needs.readiness.outputs.ready == 'true'" in source
    assert (
        "github.event_name == 'workflow_dispatch' && steps.token.outputs.ready == 'false'"
        in source
    )
    block = source.split(
        "      - name: Check dedicated repair token availability\n", 1
    )[1].split("      - name:", 1)[0]
    script = "\n".join(
        line[10:] for line in block.split("        run: |\n", 1)[1].splitlines()
    )
    output = tmp_path / "output"
    summary = tmp_path / "summary"
    for token, expected in [("", "false"), ("test-token", "true")]:
        output.write_text("")
        summary.write_text("")
        receipt = tmp_path / "artifacts" / "pr_healing_blocked.json"
        receipt.unlink(missing_ok=True)
        env = dict(
            os.environ,
            BUDDY_HEALER_TOKEN=token,
            GITHUB_OUTPUT=str(output),
            GITHUB_STEP_SUMMARY=str(summary),
        )
        subprocess.run(["bash", "-c", script], cwd=tmp_path, env=env, check=True)
        assert output.read_text().strip() == "ready=" + expected
        if not token:
            result = json.loads(receipt.read_text())
            assert result["status"] == "BLOCKED" and result["repairs_executed"] == 0
            assert result["training_eligible"] is False
            assert "BLOCKED" in summary.read_text()
        else:
            assert not receipt.exists()
