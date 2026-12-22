"""Read-only inventory and safe recovery classification for every remote Git branch."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MAX_BRANCHES = 10000


class GitCommandError(RuntimeError):
    pass


def git(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args], text=True, capture_output=True, check=False, timeout=180
    )
    if check and result.returncode:
        raise GitCommandError(
            (result.stderr or result.stdout or "git failed").strip()[:600]
        )
    return result.stdout.strip()


def classify_branch(
    ahead_by: int | None, behind_by: int | None, has_merge_base: bool = True
) -> tuple[str, str]:
    if not has_merge_base:
        return "UNRELATED_HISTORY", "MANUAL_HISTORY_REVIEW"
    if not isinstance(ahead_by, int) or not isinstance(behind_by, int):
        return "INSPECTION_INCOMPLETE", "RETRY_INVENTORY"
    if ahead_by == 0 and behind_by == 0:
        return "UP_TO_DATE", "NO_ACTION"
    if ahead_by == 0:
        return (
            "ALREADY_INTEGRATED_OLD_REF",
            "VERIFY_PR_AND_CONTENT_THEN_ARCHIVE_CANDIDATE",
        )
    if behind_by == 0:
        return "AHEAD_OF_MAIN", "CHECK_LINKED_PR_AND_EXACT_HEAD_TESTS"
    return "DIVERGED_WITH_UNIQUE_WORK", "ISOLATED_REBASE_OR_CHERRY_PICK_REVIEW"


def list_remote_branches() -> list[tuple[str, str]]:
    raw = git(
        "for-each-ref",
        "--format=%(refname:short)%09%(objectname)",
        "refs/remotes/origin",
    )
    rows = []
    for line in raw.splitlines():
        if "\t" not in line:
            raise GitCommandError(
                "remote branch inventory row omitted its exact ref/SHA separator"
            )
        ref, sha = line.split("\t", 1)
        if ref == "origin/HEAD":
            continue
        if not ref.startswith("origin/"):
            raise GitCommandError(f"unexpected remote ref in branch inventory: {ref!r}")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise GitCommandError(f"remote branch {ref!r} omitted an exact commit SHA")
        name = ref[len("origin/") :]
        if name in {"HEAD", "buddy/branch-recovery-ledger"}:
            continue
        if name:
            rows.append((name, sha))
    return sorted(rows, key=lambda x: x[0].casefold())


def find_merge_base(main_sha: str, head_sha: str) -> str | None:
    result = subprocess.run(
        ["git", "merge-base", main_sha, head_sha],
        text=True,
        capture_output=True,
        check=False,
        timeout=180,
    )
    if result.returncode == 1:
        return None
    if result.returncode != 0:
        raise GitCommandError(
            (result.stderr or result.stdout or "git merge-base failed").strip()[:600]
        )
    merge_base = result.stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", merge_base):
        raise GitCommandError("git merge-base did not return an exact commit SHA")
    return merge_base


def inspect_branch(name: str, head_sha: str, main_sha: str) -> dict[str, Any]:
    row = {
        "branch": name,
        "head_sha": head_sha,
        "main_sha": main_sha,
        "ahead_by": None,
        "behind_by": None,
    }
    try:
        merge_base = find_merge_base(main_sha, head_sha)
        if not merge_base:
            state, action = classify_branch(None, None, False)
        else:
            counts = git(
                "rev-list", "--left-right", "--count", f"{main_sha}...{head_sha}"
            ).split()
            if len(counts) != 2 or not all(x.isdigit() for x in counts):
                raise GitCommandError("unexpected rev-list output")
            behind, ahead = int(counts[0]), int(counts[1])
            state, action = classify_branch(ahead, behind)
            row.update(ahead_by=ahead, behind_by=behind)
        row.update(status=state, recommended_action=action)
    except (GitCommandError, subprocess.TimeoutExpired) as exc:
        row.update(
            status="INSPECTION_INCOMPLETE",
            recommended_action="RETRY_INVENTORY",
            inspection_error=str(exc)[:400],
        )
    return row


def build_report(
    repository: str,
    main_branch: str,
    main_sha: str,
    branches: list[dict[str, Any]],
    generated_at: str | None = None,
    open_prs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    pr_by_branch = defaultdict(list)
    for pr in open_prs or []:
        branch_name = str(pr.get("headRefName") or pr.get("head_branch") or "")
        if branch_name:
            pr_by_branch[branch_name].append(
                {
                    "number": pr.get("number"),
                    "title": str(pr.get("title") or "")[:240],
                    "url": str(pr.get("url") or pr.get("html_url") or ""),
                    "base_branch": str(pr.get("baseRefName") or pr.get("base") or ""),
                    "base_sha": str(pr.get("baseRefOid") or pr.get("base_sha") or ""),
                    "head_sha": str(pr.get("headRefOid") or pr.get("head_sha") or ""),
                    "draft": bool(pr.get("isDraft", pr.get("draft", False))),
                }
            )
    branches = [
        dict(
            row,
            open_prs=sorted(
                pr_by_branch.get(row["branch"], []),
                key=lambda pr: pr.get("number") or 0,
            ),
            has_open_pr=bool(pr_by_branch.get(row["branch"])),
        )
        for row in branches
    ]
    counts = Counter(x.get("status", "INSPECTION_INCOMPLETE") for x in branches)
    by_head = defaultdict(list)
    for row in branches:
        by_head[row["head_sha"]].append(row["branch"])
    duplicate_head_groups = [
        {"head_sha": sha, "branch_count": len(names), "branches": sorted(names)}
        for sha, names in sorted(by_head.items())
        if len(names) > 1
    ]
    unique_work_statuses = {"AHEAD_OF_MAIN", "DIVERGED_WITH_UNIQUE_WORK"}
    recovery_queue = sorted(
        [row for row in branches if row.get("status") in unique_work_statuses],
        key=lambda row: (
            0 if row.get("has_open_pr") else 1,
            row.get("ahead_by", MAX_BRANCHES + 1),
            row.get("behind_by", MAX_BRANCHES + 1),
            row["branch"].casefold(),
        ),
    )
    return {
        "schema": "dreamco.buddy.branch_recovery_inventory.v1",
        "repository": repository,
        "main_branch": main_branch,
        "main_sha": main_sha,
        "generated_at": generated_at or datetime.now(UTC).isoformat(),
        "branch_count": len(branches),
        "inventory_complete": all(
            row.get("status") != "INSPECTION_INCOMPLETE" for row in branches
        ),
        "status_counts": dict(sorted(counts.items())),
        "open_pr_count": len(open_prs or []),
        "branches_with_open_pr": sum(1 for row in branches if row.get("has_open_pr")),
        "branches": branches,
        "duplicate_head_groups": duplicate_head_groups,
        "duplicate_branch_count": sum(
            group["branch_count"] for group in duplicate_head_groups
        ),
        "recovery_queue_count": len(recovery_queue),
        "recovery_queue": recovery_queue,
        "mutation_policy": {
            "branches_updated": False,
            "branches_deleted": False,
            "rebases_performed": False,
            "cherry_picks_performed": False,
            "pull_requests_created": False,
            "merges_performed": False,
            "deployments_performed": False,
        },
        "truth_boundary": (
            "Ahead/behind counts are computed from Git ancestry against this exact main SHA. "
            "A stale branch may already be integrated; a diverged branch may contain unique work. "
            "Neither condition authorizes deletion, force-push, wholesale merge, or automatic discard."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Buddy Branch Recovery Inventory",
        "",
        f"- Repository: {report['repository']}",
        f"- Main: {report['main_branch']} at {report['main_sha']}",
        f"- Generated: {report['generated_at']}",
        f"- Branches inspected: **{report['branch_count']}**",
        f"- Open PRs mapped: **{report.get('open_pr_count', 0)}**",
        f"- Branches with open PRs: **{report.get('branches_with_open_pr', 0)}**",
        "",
        "## Status counts",
        "",
        "| State | Branches |",
        "|---|---:|",
    ]
    for state, count in report["status_counts"].items():
        lines.append(f"| {state} | {count} |")
    lines += ["", "## Duplicate branch tips", ""]
    for group in report.get("duplicate_head_groups", [])[:50]:
        lines.append(
            f"- {group['branch_count']} branches share tip {group['head_sha']}: "
            + ", ".join(group["branches"])
        )
    lines += [
        "",
        "## Recovery queue (open PRs first, then smallest unique changes)",
        "",
        "| Branch | Open PRs | Ahead | Behind |",
        "|---|---:|---:|---:|",
    ]
    for row in report.get("recovery_queue", [])[:100]:
        lines.append(
            f"| {row['branch']} | {len(row.get('open_prs', []))} "
            f"| {row['ahead_by']} | {row['behind_by']} |"
        )
    lines += [
        "",
        "## Branch details",
        "",
        "| Branch | State | Ahead | Behind | Open PRs | Next step |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in report["branches"]:
        lines.append(
            f"| {row['branch']} | {row['status']} | {row.get('ahead_by', '—')} "
            f"| {row.get('behind_by', '—')} | {len(row.get('open_prs', []))} "
            f"| {row['recommended_action']} |"
        )
    lines += [
        "",
        "## Safety",
        "",
        "Read-only remote inventory. No branch is rebased, pushed, deleted, merged, or discarded.",
        "",
        "Diverged work requires an isolated recovery branch, exact-SHA tests, and human review.",
        "",
    ]
    return "\n".join(lines)


def write_report(report: dict[str, Any], out: Path) -> tuple[Path, Path]:
    if out.is_symlink():
        raise ValueError("refusing symlink output directory")
    out.mkdir(parents=True, exist_ok=True)
    paths = (out / "buddy_branch_recovery.json", out / "buddy_branch_recovery.md")
    contents = (
        json.dumps(report, sort_keys=True, indent=2) + "\n",
        render_markdown(report),
    )
    for path, content in zip(paths, contents):
        if path.is_symlink():
            raise ValueError("refusing symlink report path")
        tmp = path.with_name(path.name + ".tmp")
        if tmp.is_symlink():
            raise ValueError("refusing symlink temporary path")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, path)
    return paths


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", ""))
    p.add_argument("--main-branch", default="main")
    p.add_argument("--max-branches", type=int, default=MAX_BRANCHES)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--open-prs-json", type=Path)
    p.add_argument("--output-dir", type=Path, default=Path("artifacts"))
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", a.repository):
        p.error("--repository must be owner/name")
    if not 1 <= a.max_branches <= MAX_BRANCHES:
        p.error(f"--max-branches must be 1..{MAX_BRANCHES}")
    if not 1 <= a.workers <= 16:
        p.error("--workers must be 1..16")
    try:
        git(
            "fetch",
            "--filter=blob:none",
            "--prune",
            "--no-tags",
            "origin",
            "+refs/heads/*:refs/remotes/origin/*",
        )
        main_sha = git("rev-parse", f"refs/remotes/origin/{a.main_branch}")
        if not re.fullmatch(r"[0-9a-f]{40}", main_sha):
            raise GitCommandError("main ref is not a full commit SHA")
        refs = list_remote_branches()
        if len(refs) > a.max_branches:
            raise GitCommandError(
                f"found {len(refs)} branches, over safety limit {a.max_branches}"
            )
        rows = []
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            futures = [pool.submit(inspect_branch, n, s, main_sha) for n, s in refs]
            for future in as_completed(futures):
                rows.append(future.result())
        rows.sort(key=lambda x: x["branch"].casefold())
        open_prs = (
            json.loads(a.open_prs_json.read_text(encoding="utf-8"))
            if a.open_prs_json and a.open_prs_json.exists()
            else []
        )
        report = build_report(
            a.repository, a.main_branch, main_sha, rows, open_prs=open_prs
        )
        jp, mp = write_report(report, a.output_dir)
    except (GitCommandError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(
            f"Buddy branch inventory failed closed: {str(exc)[:500]}", file=sys.stderr
        )
        return 2
    print(
        json.dumps(
            {
                "branch_count": report["branch_count"],
                "main_sha": main_sha,
                "status_counts": report["status_counts"],
                "json_report": str(jp),
                "markdown_report": str(mp),
                "remote_mutations": False,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
