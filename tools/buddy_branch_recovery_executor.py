"""Prepare an isolated, non-destructive rebase of one stale branch for CI review."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


def run_git(args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", *args],
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"git command could not complete: {exc}") from exc


def git(*args: str, check: bool = True) -> str:
    result = run_git(list(args), timeout=240)
    if check and result.returncode:
        raise RuntimeError(
            (result.stderr or result.stdout or "git command failed").strip()[:700]
        )
    return result.stdout.strip()


def validate_source_branch(value: str) -> str:
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}", value)
        or ".." in value
        or "//" in value
        or value.endswith("/")
        or "@{" in value
    ):
        raise ValueError("source branch name is not a valid safe Git ref")
    return value


def recovery_branch_name(source_branch: str, source_sha: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", source_branch).strip("-")[:56] or "branch"
    return f"buddy/recovery/{slug}-{source_sha[:10]}"


def find_merge_base(main_sha: str, source_sha: str) -> str | None:
    result = run_git(["merge-base", main_sha, source_sha], timeout=180)
    if result.returncode == 1:
        return None
    if result.returncode != 0:
        raise RuntimeError(
            (result.stderr or result.stdout or "git merge-base failed").strip()[:600]
        )
    merge_base = result.stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", merge_base):
        raise RuntimeError("git merge-base did not return an exact commit SHA")
    return merge_base


def classify_recovery(
    ahead_by: int | None,
    behind_by: int | None,
    has_merge_base: bool = True,
    max_unique_commits: int = 100,
) -> str:
    if not has_merge_base:
        return "UNRELATED_HISTORY"
    if not isinstance(ahead_by, int) or not isinstance(behind_by, int):
        return "INSPECTION_INCOMPLETE"
    if ahead_by == 0 and behind_by == 0:
        return "UP_TO_DATE"
    if ahead_by == 0:
        return "ALREADY_IN_MAIN"
    if ahead_by > max_unique_commits:
        return "MANUAL_REVIEW_TOO_MANY_COMMITS"
    if behind_by == 0:
        return "AHEAD_OF_MAIN"
    return "READY_FOR_REBASE"


def render_report(report: dict[str, Any]) -> str:
    lines = [
        "# Buddy Isolated Branch Recovery",
        "",
        f"- Source branch: `{report['source_branch']}`",
        f"- Source SHA: `{report['source_sha']}`",
        f"- Main branch: `{report['main_branch']}`",
        f"- Main SHA: `{report['main_sha']}`",
        f"- Status: **{report['status']}**",
        f"- Unique commits: {report.get('ahead_by')}",
        f"- Main-only commits: {report.get('behind_by')}",
        f"- Recovery branch: `{report.get('recovery_branch') or 'not created'}`",
        f"- Recovery SHA: `{report.get('recovery_head_sha') or 'not created'}`",
        "",
        "## Changed paths",
        "",
    ]
    lines.extend(f"- `{path}`" for path in report.get("changed_paths", []))
    if not report.get("changed_paths"):
        lines.append("- None recorded.")
    lines.extend(
        [
            "",
            "## Safety",
            "",
            "- The source branch was not pushed, rebased, deleted, or modified.",
            "- The recovery rebase ran only in an isolated local branch.",
            "- Conflicts or syntax/whitespace failures stop publication.",
            "- This workflow creates a draft PR only when explicitly requested.",
            "- It never merges or deploys.",
            "",
        ]
    )
    return "\n".join(lines)


def write_report(report: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "buddy_branch_recovery_execution.json"
    markdown_path = output_dir / "buddy_branch_recovery_execution.md"
    json_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    markdown_path.write_text(render_report(report), encoding="utf-8")
    return json_path, markdown_path


def prepare_recovery(
    source_branch: str,
    main_branch: str = "main",
    max_unique_commits: int = 100,
    output_dir: Path = Path("artifacts"),
) -> dict[str, Any]:
    source_branch = validate_source_branch(source_branch)
    main_branch = validate_source_branch(main_branch)
    if source_branch == main_branch:
        raise ValueError("source branch must not be the default branch")
    if not 1 <= max_unique_commits <= 500:
        raise ValueError("max_unique_commits must be between 1 and 500")
    git(
        "fetch", "--prune", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*"
    )
    main_ref = f"refs/remotes/origin/{main_branch}"
    source_ref = f"refs/remotes/origin/{source_branch}"
    main_sha = git("rev-parse", "--verify", main_ref)
    source_sha = git("rev-parse", "--verify", source_ref)
    merge_base = find_merge_base(main_sha, source_sha)
    if not merge_base:
        status = classify_recovery(None, None, False, max_unique_commits)
        report = {
            "schema": "dreamco.buddy.branch_recovery_execution.v1",
            "source_branch": source_branch,
            "source_sha": source_sha,
            "main_branch": main_branch,
            "main_sha": main_sha,
            "merge_base": None,
            "ahead_by": None,
            "behind_by": None,
            "status": status,
            "recovery_branch": None,
            "recovery_head_sha": None,
            "changed_paths": [],
            "conflict_paths": [],
            "source_branch_mutated": False,
            "merge_performed": False,
        }
        write_report(report, output_dir)
        return report
    behind, ahead = map(
        int,
        git(
            "rev-list", "--left-right", "--count", f"{main_sha}...{source_sha}"
        ).split(),
    )
    status = classify_recovery(ahead, behind, True, max_unique_commits)
    report = {
        "schema": "dreamco.buddy.branch_recovery_execution.v1",
        "source_branch": source_branch,
        "source_sha": source_sha,
        "main_branch": main_branch,
        "main_sha": main_sha,
        "merge_base": merge_base,
        "ahead_by": ahead,
        "behind_by": behind,
        "status": status,
        "recovery_branch": None,
        "recovery_head_sha": None,
        "changed_paths": [],
        "conflict_paths": [],
        "source_branch_mutated": False,
        "merge_performed": False,
    }
    if status not in {"READY_FOR_REBASE", "AHEAD_OF_MAIN"}:
        write_report(report, output_dir)
        return report
    recovery_ref = recovery_branch_name(source_branch, source_sha)
    git("switch", "--create", recovery_ref, source_sha)
    if status == "READY_FOR_REBASE":
        result = subprocess.run(
            ["git", "rebase", "--rebase-merges", "--onto", main_sha, merge_base],
            text=True,
            capture_output=True,
            check=False,
            timeout=900,
        )
        if result.returncode:
            conflict_paths = git(
                "diff", "--name-only", "--diff-filter=U", check=False
            ).splitlines()
            git("rebase", "--abort", check=False)
            report.update(
                status="CONFLICTED",
                conflict_paths=conflict_paths,
                rebase_error="Rebase conflict; inspect conflict paths and resolve manually.",
            )
            write_report(report, output_dir)
            return report
    diff_check = subprocess.run(
        ["git", "diff", "--check", f"{main_sha}...HEAD"],
        text=True,
        capture_output=True,
        check=False,
        timeout=180,
    )
    if diff_check.returncode:
        report.update(status="PATCH_CHECK_FAILED")
        write_report(report, output_dir)
        return report
    changed_paths = git("diff", "--name-only", f"{main_sha}...HEAD").splitlines()
    python_paths = [
        path for path in changed_paths if path.endswith(".py") and Path(path).is_file()
    ]
    if python_paths:
        syntax = subprocess.run(
            [sys.executable, "-m", "py_compile", *python_paths],
            text=True,
            capture_output=True,
            check=False,
            timeout=180,
        )
        if syntax.returncode:
            report.update(status="SYNTAX_CHECK_FAILED")
            write_report(report, output_dir)
            return report
    recovery_sha = git("rev-parse", "HEAD")
    output_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = output_dir / "buddy_branch_recovery.bundle"
    git("bundle", "create", str(bundle_path), f"refs/heads/{recovery_ref}")
    report.update(
        status="READY_FOR_CI",
        recovery_branch=recovery_ref,
        recovery_head_sha=recovery_sha,
        changed_paths=changed_paths,
        bundle_path=str(bundle_path),
        rebase_performed=(status == "READY_FOR_REBASE"),
    )
    write_report(report, output_dir)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-branch", required=True)
    parser.add_argument("--main-branch", default="main")
    parser.add_argument("--max-unique-commits", type=int, default=100)
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    try:
        report = prepare_recovery(
            args.source_branch,
            args.main_branch,
            args.max_unique_commits,
            args.output_dir,
        )
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(
            f"Buddy recovery preparation failed closed: {str(exc)[:500]}",
            file=sys.stderr,
        )
        return 2
    output = Path(os.environ.get("GITHUB_OUTPUT", "/dev/null"))
    if output != Path("/dev/null"):
        with output.open("a", encoding="utf-8") as stream:
            stream.write(f"status={report['status']}\n")
            stream.write(f"recovery_branch={report.get('recovery_branch') or ''}\n")
            stream.write(f"recovery_head_sha={report.get('recovery_head_sha') or ''}\n")
    print(
        json.dumps(
            {
                "status": report["status"],
                "source_branch": report["source_branch"],
                "ahead_by": report.get("ahead_by"),
                "behind_by": report.get("behind_by"),
                "recovery_branch": report.get("recovery_branch"),
                "recovery_head_sha": report.get("recovery_head_sha"),
                "source_branch_mutated": False,
                "merge_performed": False,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
