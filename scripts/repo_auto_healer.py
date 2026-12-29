#!/usr/bin/env python3
"""Restricted PR-branch maintenance worker; never pushes main or executes project tests."""
from __future__ import annotations
import argparse, json, re, subprocess
from pathlib import Path

def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", "-C", str(repo), *args], text=True, capture_output=True, check=False)
    if check and result.returncode:
        raise RuntimeError((result.stderr or result.stdout)[-2000:])
    return result

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-path", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    repo, branch = Path(args.repo_path).resolve(), args.branch
    if branch == "main" or not re.fullmatch(r"[A-Za-z0-9._/-]{1,180}", branch):
        parser.error("A valid non-main branch name is required.")
    if git(repo, "rev-parse", "--git-dir", check=False).returncode:
        parser.error("--repo-path must be a Git working tree.")
    current_branch = git(repo, "branch", "--show-current").stdout.strip()
    if current_branch != branch:
        parser.error(f"Checked-out branch {current_branch!r} does not match requested branch {branch!r}.")
    if git(repo, "status", "--porcelain").stdout.strip():
        parser.error("Refusing to operate on a dirty working tree.")
    report = {
        "schema": "dreamco.repo_healer.v1", "branch": branch,
        "mode": "apply" if args.apply else "plan", "main_push": False,
        "conflict_policy": "abort_all_conflicts_for_human_review",
        "test_status": "DEFERRED_TO_PULL_REQUEST_CI", "automatic_repairs": [], "unresolved": []
    }
    if not args.apply:
        report["result"] = "PLAN_ONLY"
        print(json.dumps(report, indent=2))
        return 0
    merge = git(repo, "merge", "--no-edit", "origin/main", check=False)
    if merge.returncode:
        conflicts = git(repo, "diff", "--name-only", "--diff-filter=U", check=False).stdout.splitlines()
        git(repo, "merge", "--abort", check=False)
        report["unresolved"] = conflicts or ["main merge failed; inspect Git output"]
        report["result"] = "NEEDS_HUMAN_REVIEW"
        print(json.dumps(report, indent=2))
        return 2
    changed = git(repo, "diff", "--name-only", "origin/main...HEAD").stdout.splitlines()
    python_files = [str((repo / item).relative_to(repo)) for item in changed
                    if item.endswith(".py") and (repo / item).is_file()]
    if python_files:
        lint = subprocess.run(["ruff", "check", "--fix", *python_files], cwd=repo, text=True, capture_output=True, check=False)
        fmt = subprocess.run(["ruff", "format", *python_files], cwd=repo, text=True, capture_output=True, check=False)
        if lint.returncode not in (0, 1) or fmt.returncode:
            report["unresolved"].append("Ruff could not safely complete selected Python-file repair.")
            report["result"] = "NEEDS_HUMAN_REVIEW"
            print(json.dumps(report, indent=2))
            return 2
        report["automatic_repairs"].append({"type": "ruff", "files": python_files})
    if git(repo, "diff", "--check", check=False).returncode:
        report["unresolved"].append("git diff --check reported whitespace errors.")
        report["result"] = "NEEDS_HUMAN_REVIEW"
        print(json.dumps(report, indent=2))
        return 2
    if git(repo, "status", "--porcelain").stdout.strip():
        git(repo, "add", "--", *python_files) if python_files else None
        staged = git(repo, "diff", "--cached", "--name-only").stdout.splitlines()
        if staged:
            git(repo, "commit", "-m", "chore(healer): apply verified mechanical PR-branch repairs")
            report["automatic_repairs"].append({"type": "commit", "files": staged})
    report["result"] = "REPAIRED_PENDING_PR_CI"
    print(json.dumps(report, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
