import json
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
    assert '["gh", "pr", "diff"' in job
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
    assert "range(3)" in step
    assert "timeout=120" in step
    assert "temporary.replace(output)" in step
    assert "Diff file inventory differs from API" in step
    assert "Patch file count differs from API" in step
    assert '"merge-base", "--all"' in step
    assert '"--no-ext-diff"' in step
    assert '"--no-textconv"' in step


def test_patch_fetch_executes_retry_then_atomic_promotion(tmp_path):
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(
        step["run"]
        for step in workflow["jobs"]["review-and-triage"]["steps"]
        if step["name"] == "Fetch PR patch without checking out PR code"
    )
    binary = tmp_path / "bin"
    binary.mkdir()
    identity = {
        "number": 1,
        "base": {"sha": "a" * 40, "repo": {"full_name": "example/example"}},
        "head": {"sha": "b" * 40, "repo": {"full_name": "example/example"}},
        "changed_files": 1,
    }
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": identity}))
    fake = binary / "gh"
    fake.write_text(
        "#!/bin/bash\n"
        'if [[ "$1" == api ]]; then cat "$METADATA"; exit 0; fi\n'
        'echo "diff --git a/file b/file"\n'
        'if [[ "$ALWAYS_FAIL" == 1 || ! -f attempted ]]; then touch attempted; exit 1; fi\n'
        "echo complete\n"
    )
    fake.chmod(0o755)
    metadata = tmp_path / "meta.json"
    metadata.write_text(json.dumps(identity))
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "PR_NUMBER": "1",
        "REPOSITORY": "example/example",
        "GITHUB_EVENT_PATH": str(event),
        "METADATA": str(metadata),
        "ALWAYS_FAIL": "0",
    }
    proc = subprocess.run(
        ["bash", "-c", step], cwd=tmp_path, env=env, capture_output=True, check=False
    )
    patch = tmp_path / "artifacts/pr-audit/pr.patch"
    assert proc.returncode == 0, proc.stderr
    assert patch.read_text() == "diff --git a/file b/file\ncomplete\n"
    patch.unlink()
    env["ALWAYS_FAIL"] = "1"
    proc = subprocess.run(
        ["bash", "-c", step], cwd=tmp_path, env=env, capture_output=True, check=False
    )
    assert proc.returncode != 0
    assert not patch.exists()
    identity["head"]["sha"] = "c" * 40
    metadata.write_text(json.dumps(identity))
    env["ALWAYS_FAIL"] = "0"
    proc = subprocess.run(
        ["bash", "-c", step], cwd=tmp_path, env=env, capture_output=True, check=False
    )
    assert proc.returncode != 0
    assert not patch.exists()


def test_large_patch_uses_exact_git_objects_without_checkout(tmp_path):
    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=tmp_path, check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init")
    git("config", "user.email", "ci@example.invalid")
    git("config", "user.name", "CI")
    (tmp_path / "seed").write_text("base")
    git("add", "seed")
    git("commit", "-m", "base")
    base = git("rev-parse", "HEAD")
    for i in range(301):
        (tmp_path / f"file-{i}").write_text("candidate data")
    git("add", ".")
    git("commit", "-m", "candidate")
    head = git("rev-parse", "HEAD")
    git("update-ref", "refs/pull/1/head", head)
    git("checkout", "--detach", base)
    git("config", f"url.{tmp_path}.insteadOf", "https://github.com/example/example.git")
    identity = {
        "number": 1,
        "base": {"sha": base, "repo": {"full_name": "example/example"}},
        "head": {"sha": head, "repo": {"full_name": "example/example"}},
        "changed_files": 301,
    }
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": identity}))
    metadata = tmp_path / "metadata.json"
    metadata.write_text(json.dumps(identity))
    fake = tmp_path / "gh"
    fake.write_text(
        '#!/bin/bash\nif [[ "$2" == *compare/* ]]; then echo "$MERGE_BASE"; elif [[ "$1" == api ]]; then cat "$METADATA"; else exit 99; fi\n'
    )
    fake.chmod(0o755)
    workflow = yaml.safe_load(WORKFLOW.read_text())
    step = next(
        s["run"]
        for s in workflow["jobs"]["review-and-triage"]["steps"]
        if s["name"] == "Fetch PR patch without checking out PR code"
    )
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "PR_NUMBER": "1",
        "REPOSITORY": "example/example",
        "GITHUB_EVENT_PATH": str(event),
        "METADATA": str(metadata),
        "MERGE_BASE": base,
    }
    result = subprocess.run(
        ["bash", "-c", step], cwd=tmp_path, env=env, capture_output=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert git("rev-parse", "HEAD") == base
    assert not (tmp_path / "file-0").exists()
    patch = tmp_path / "artifacts/pr-audit/pr.patch"
    assert patch.read_text().count("diff --git ") == 301
    patch.unlink()
    identity["changed_files"] = 302
    metadata.write_text(json.dumps(identity))
    result = subprocess.run(
        ["bash", "-c", step], cwd=tmp_path, env=env, capture_output=True, check=False
    )
    assert result.returncode != 0 and not patch.exists()
