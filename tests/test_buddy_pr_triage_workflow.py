import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-pr-read-only-triage.yml"

EXPECTED_WORKFLOWS = (
    "Repository Test Matrix",
    "Code Trust Gate",
    "Master Preflight and Root Cause Gate",
    "DreamCo Core Health",
    "Release Supply Chain Evidence",
    "Fleet runtime truth",
)


def test_triage_workflow_has_bounded_non_recursive_failure_triggers():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request:" in source
    assert "pull_request_target:" not in source
    assert "types: [opened, synchronize, reopened]" in source
    assert "workflow_run:" in source
    assert "branches-ignore: [main]" in source
    assert "workflows:" in source
    assert r"\${{" not in source
    assert "check_suite:" not in source
    assert "github.event.workflow_run.conclusion == 'failure'" in source
    assert '--pr-number "$PR_NUMBER"' in source
    assert "avoid rate-limit amplification" in source
    for name in EXPECTED_WORKFLOWS:
        assert f"- {name}" in source


def test_triage_workflow_uses_unique_latest_head_concurrency():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "github.event.pull_request.number" in source
    assert "github.event.workflow_run.pull_requests[0].number" in source
    assert "'inventory'" in source
    assert "cancel-in-progress: true" in source


def test_triage_workflow_is_read_only_and_checks_out_trusted_main():
    source = WORKFLOW.read_text(encoding="utf-8")
    for permission in (
        "contents: read",
        "pull-requests: read",
        "checks: read",
        "statuses: read",
        "actions: read",
    ):
        assert permission in source
    assert "contents: write" not in source
    assert "pull-requests: write" not in source
    assert "statuses: write" not in source
    assert "ref: main" in source
    assert "persist-credentials: false" in source
    assert r"\${{" not in source
    assert "secrets." not in source
    assert "github.event.pull_request.head.ref" not in source
    assert "github.event.pull_request.head.sha" not in source
    assert "pytest" not in source
    assert "pip install" not in source


def test_incident_triage_inline_javascript_is_syntax_valid():
    incident_workflow = ROOT / ".github/workflows/dreamco-ci-incident-triage.yml"
    source = incident_workflow.read_text(encoding="utf-8")
    lines = source.splitlines()
    marker = next(i for i, line in enumerate(lines) if line.strip() == "script: |")
    indent = len(lines[marker]) - len(lines[marker].lstrip())
    script_lines = []
    for line in lines[marker + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        script_lines.append(
            line[indent + 2 :] if line.startswith(" " * (indent + 2)) else line.lstrip()
        )
    script = "\n".join(script_lines).strip() + "\n"
    node = shutil.which("node")
    assert node is not None, "Node.js is required to validate workflow JavaScript"
    with tempfile.TemporaryDirectory() as tmp:
        script_path = Path(tmp) / "incident-triage.mjs"
        script_path.write_text(
            "async function run() {" + chr(10) + script + "}" + chr(10),
            encoding="utf-8",
        )
        result = subprocess.run(
            [node, "--check", str(script_path)],
            capture_output=True,
            text=True,
            check=False,
        )
    assert result.returncode == 0, result.stderr


def test_legacy_trusted_main_fallback_inspects_exact_pr_and_fails_closed(tmp_path):
    # Execute the actual workflow's fallback against the older trusted-main API
    # signature, including its historical compare-main implementation.
    source = WORKFLOW.read_text(encoding="utf-8")
    start = source.index("          import json", source.index("<<'PY'"))
    end = source.index("\n          PY", start)
    script = textwrap.dedent(source[start:end])
    package = tmp_path / "tools"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "buddy_pr_triage.py").write_text(
        textwrap.dedent(
            r"""
        import json
        import os

        class GitHubApiError(RuntimeError):
            pass

        def api_get(repo, path, token):
            with open("calls.jsonl", "a") as stream:
                stream.write(json.dumps(path) + "\n")
            if os.environ.get("FAKE_QUOTA") == "initial":
                raise GitHubApiError("unavailable")
            if path == "/branches/main":
                return {"commit": {"sha": "b" * 40}}
            if path == "/pulls/42":
                return {"number": 42}
            if path == "/pulls?state=open&per_page=2&sort=updated&direction=desc":
                return [{"number": 42}, {"number": 43}]
            if path == "/compare/" + "b" * 40 + "..." + "a" * 40:
                if os.environ.get("FAKE_QUOTA") == "midscan":
                    raise GitHubApiError("unavailable")
                return {"behind_by": 0}
            raise AssertionError(path)

        def inspect_pull_request(pr, repo, token, main_sha, main_branch):
            try:
                api_get(repo, "/compare/main..." + "a" * 40, token)
            except GitHubApiError:
                return {"number": pr["number"], "status": "INSPECTION_INCOMPLETE"}
            return {"number": pr["number"], "status": "FAILED_CHECKS", "head_sha": "a" * 40}

        def build_report(selected, records, **kwargs):
            return {"pull_requests_inspected": len(records), "pull_requests": records}

        def write_report(report, output_dir):
            output_dir.mkdir(exist_ok=True)
            (output_dir / "buddy_pr_triage.json").write_text(json.dumps(report))
        """
        )
    )
    env = {
        **os.environ,
        "GH_TOKEN": "synthetic-token",
        "GITHUB_REPOSITORY": "test/example",
    }
    for quota, expected_calls in [("", 3), ("initial", 1), ("midscan", 3)]:
        calls_path = tmp_path / "calls.jsonl"
        calls_path.unlink(missing_ok=True)
        run = subprocess.run(
            [sys.executable, "-c", script, "42", "2"],
            cwd=tmp_path,
            env={**env, "FAKE_QUOTA": quota},
            capture_output=True,
            text=True,
            check=False,
        )
        report = json.loads((tmp_path / "artifacts/buddy_pr_triage.json").read_text())
        assert report["requested_pr_number"] == 42
        assert report["repository_wide_complete"] is False
        assert report["inspection_complete"] is (not quota)
        assert (run.returncode == 0) is (not quota)
        calls = [json.loads(line) for line in calls_path.read_text().splitlines()]
        assert len(calls) == expected_calls
        assert all("/pulls?" not in call for call in calls)
        if quota != "initial":
            assert calls[-1] == "/compare/" + "b" * 40 + "..." + "a" * 40

    for quota, expected_calls in [("", 4), ("initial", 1), ("midscan", 3)]:
        calls_path = tmp_path / "calls.jsonl"
        calls_path.unlink(missing_ok=True)
        run = subprocess.run(
            [sys.executable, "-c", script, "", "2"],
            cwd=tmp_path,
            env={**env, "FAKE_QUOTA": quota},
            capture_output=True,
            text=True,
            check=False,
        )
        report = json.loads((tmp_path / "artifacts/buddy_pr_triage.json").read_text())
        assert report["requested_pr_number"] is None
        assert report["sample_limit"] == 2
        assert report["repository_wide_complete"] is False
        assert report["inspection_complete"] is (not quota)
        assert (run.returncode == 0) is (not quota)
        calls = [json.loads(line) for line in calls_path.read_text().splitlines()]
        assert len(calls) == expected_calls
        if quota == "midscan":
            assert report["uninspected_or_incomplete_pr_numbers"] == [42, 43]
