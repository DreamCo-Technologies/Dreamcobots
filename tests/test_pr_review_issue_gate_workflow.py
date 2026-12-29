import re
from pathlib import Path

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
    assert "git init --bare" in job
    assert "git -C" in job
    assert "--no-ext-diff --no-textconv" in job
    assert "EXPECTED_HEAD_SHA: ${{ github.event.pull_request.head.sha }}" in job
    assert "gh pr diff" not in job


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


def test_reporting_sync_failure_is_visible_without_weakening_audit_gate():
    text = WORKFLOW.read_text(encoding="utf-8")
    report_step = text.split(
        "      - name: Update PR audit comment and deduplicated remediation issue", 1
    )[1].split("      - name: Summarize PR audit result", 1)[0]
    summary_step = text.split("      - name: Summarize PR audit result", 1)[1].split(
        "      - name: Enforce fail-closed result", 1
    )[0]
    assert "id: report_sync" in report_step
    assert "continue-on-error: true" not in report_step
    assert "REPORT_SYNC_OUTCOME: ${{ steps.report_sync.outcome }}" in summary_step
    assert "visible PR comment or remediation issue may be stale" in summary_step


def test_reporting_failure_does_not_bypass_fail_closed_audit_gate():
    text = WORKFLOW.read_text(encoding="utf-8")
    step = text.split(
        "      - name: Update PR audit comment and deduplicated remediation issue", 1
    )[1]
    step = step.split("      - name: Summarize PR audit result", 1)[0]
    assert "continue-on-error: true" not in step
    assert "      - name: Summarize PR audit result" in text
    assert "if: steps.audit.outputs.audit_exit_code != '0'" in text


def _git(repo, *args):
    import subprocess

    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def _fetch_step():
    import textwrap

    source = WORKFLOW.read_text(encoding="utf-8")
    step = source.split(
        "\n      - name: Fetch PR patch without checking out PR code\n", 1
    )[1].split("\n      - name:", 1)[0]
    return textwrap.dedent(step.split("        run: |\n", 1)[1])


def _exercise_patch(tmp_path, *, stale=False, odd_path=False, divergent=False):
    import os
    import subprocess

    source = tmp_path / "source"
    source.mkdir()
    _git(source, "init", "-q")
    _git(source, "config", "user.name", "Fixture")
    _git(source, "config", "user.email", "fixture@example.invalid")
    (source / "base.txt").write_text("initial\n")
    _git(source, "add", ".")
    _git(source, "commit", "-qm", "root")
    root = _git(source, "rev-parse", "HEAD")
    base = root
    if divergent:
        (source / "base.txt").write_text("base-only change\n")
        _git(source, "commit", "-qam", "base-only")
        base = _git(source, "rev-parse", "HEAD")
        _git(source, "checkout", "-q", "--detach", root)
    name = "odd\tname.txt" if odd_path else "exercise.txt"
    (source / name).write_text("".join(f"lesson {i}\n" for i in range(21001)))
    _git(source, "add", ".")
    _git(source, "commit", "-qm", "large patch")
    head = _git(source, "rev-parse", "HEAD")
    _git(source, "update-ref", "refs/pull/42/head", head)
    out = tmp_path / "output"
    out.mkdir()
    env = {
        **os.environ,
        "REPOSITORY": "fixture/repository",
        "PR_NUMBER": "42",
        "EXPECTED_BASE_SHA": base,
        "EXPECTED_HEAD_SHA": root if stale else head,
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": f"url.{source.as_uri()}.insteadOf",
        "GIT_CONFIG_VALUE_0": "https://github.com/fixture/repository.git",
    }
    result = subprocess.run(
        ["bash", "-c", _fetch_step()],
        cwd=out,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return result, out / "artifacts/pr-audit", (base, head, root)


def test_large_exact_patch_avoids_rest_diff_limit(tmp_path):
    from scripts.dreamco_pr_and_issue_auditor import parse_patch

    result, artifacts, (base, head, root) = _exercise_patch(tmp_path)
    assert result.returncode == 0, result.stderr
    patch = (artifacts / "pr.patch").read_text()
    files, additions, _ = parse_patch(patch)
    assert files == ["exercise.txt"]
    assert len(additions) == 21001
    assert (artifacts / "revisions.txt").read_text().split() == [base, head, root]


def test_patch_ref_race_fails_closed(tmp_path):
    result, artifacts, _ = _exercise_patch(tmp_path, stale=True)
    assert result.returncode != 0
    assert not (artifacts / "pr.patch").exists()


def test_unsupported_path_never_gets_partial_pass(tmp_path):
    result, artifacts, _ = _exercise_patch(tmp_path, odd_path=True)
    assert result.returncode != 0
    assert not (artifacts / "pr.patch").exists()


def test_divergent_base_uses_true_merge_base(tmp_path):
    result, artifacts, (base, head, root) = _exercise_patch(tmp_path, divergent=True)
    assert result.returncode == 0, result.stderr
    assert (artifacts / "revisions.txt").read_text().split() == [base, head, root]
    assert "base-only change" not in (artifacts / "pr.patch").read_text()
