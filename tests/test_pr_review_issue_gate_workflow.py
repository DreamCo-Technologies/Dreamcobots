import os
import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "dreamco-pr-review-issue-gate.yml"


def test_pr_review_job_runs_for_pull_request_events_not_pull_request_target():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "  pull_request:" in text
    assert "pull_request_target:" not in text
    job = text.split("  review-and-triage:", 1)[1].split(
        "\n  manual-auditor-health:", 1
    )[0]
    assert "if: github.event_name == 'pull_request'" in job


def test_pr_review_job_uses_trusted_default_branch_and_never_checks_out_pr_head():
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("  review-and-triage:", 1)[1].split(
        "\n  manual-auditor-health:", 1
    )[0]
    assert "ref: ${{ github.event.repository.default_branch }}" in job
    assert "persist-credentials: false" in job
    assert "gh pr diff" in job
    assert "github.event.pull_request.head.sha" not in job


def test_write_operations_are_limited_to_same_repository_prs():
    text = WORKFLOW.read_text(encoding="utf-8")
    step = text.split(
        "      - name: Update PR audit comment and deduplicated remediation issue", 1
    )[1]
    step = step.split("      - name: Enforce fail-closed result", 1)[0]
    assert (
        "if: github.event.pull_request.head.repo.full_name == github.repository" in step
    )


def test_all_external_actions_are_pinned_to_full_commit_shas():
    text = WORKFLOW.read_text(encoding="utf-8")
    uses = re.findall(r"^\s*uses:\s+([^\s#]+)", text, flags=re.MULTILINE)
    assert uses
    assert all(re.search(r"@[0-9a-f]{40}$", action) for action in uses)


def test_manual_auditor_health_job_only_runs_for_workflow_dispatch():
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("  manual-auditor-health:", 1)[1]
    assert "if: github.event_name == 'workflow_dispatch'" in job


def test_concurrency_group_is_unique_for_manual_dispatch():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "github.event.pull_request.number || github.run_id" in text


def test_patch_fetch_retries_are_bounded_and_never_promote_partial_output():
    step = (
        WORKFLOW.read_text(encoding="utf-8")
        .split("      - name: Fetch PR patch without checking out PR code", 1)[1]
        .split("      - name: Run trusted patch auditor", 1)[0]
    )
    assert "for attempt in 1 2 3" in step
    assert "timeout 60s gh pr diff" in step
    assert 'if [[ -s "$patch_tmp" ]]' in step
    assert 'mv "$patch_tmp" artifacts/pr-audit/pr.patch' in step
    assert "exit 1" in step
    assert " > artifacts/pr-audit/pr.patch" not in step


def test_patch_fetch_executes_retry_then_atomic_promotion(tmp_path):
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(
        step["run"]
        for step in workflow["jobs"]["review-and-triage"]["steps"]
        if step["name"] == "Fetch PR patch without checking out PR code"
    )
    binary = tmp_path / "bin"
    binary.mkdir()
    fake = binary / "gh"
    fake.write_text(
        "#!/bin/bash\n"
        "echo partial\n"
        'if [[ "$ALWAYS_FAIL" == 1 || ! -f attempted ]]; then touch attempted; exit 1; fi\n'
        "echo complete\n"
    )
    sleep = binary / "sleep"
    sleep.write_text("#!/bin/bash\nexit 0\n")
    fake.chmod(0o755)
    sleep.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "PR_NUMBER": "1",
        "REPOSITORY": "example/example",
        "ALWAYS_FAIL": "0",
    }
    proc = subprocess.run(
        ["bash", "-c", step], cwd=tmp_path, env=env, capture_output=True, check=False
    )
    patch = tmp_path / "artifacts/pr-audit/pr.patch"
    assert proc.returncode == 0
    assert patch.read_text() == "partial\ncomplete\n"
    patch.unlink()
    env["ALWAYS_FAIL"] = "1"
    proc = subprocess.run(
        ["bash", "-c", step], cwd=tmp_path, env=env, capture_output=True, check=False
    )
    assert proc.returncode != 0
    assert not patch.exists()
