import shutil
import subprocess
import tempfile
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
