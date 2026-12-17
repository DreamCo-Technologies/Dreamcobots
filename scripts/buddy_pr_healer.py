#!/usr/bin/env python3
"""Evidence-gated PR repair batcher. Never edits an existing PR branch or main."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from buddy.learning.repair_distiller import distill_verified_repair  # noqa: E402

API = "https://api.github.com"
REPO = os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
def resolve_token() -> str | None:
    """Resolve the dedicated healer secret first, then standard GitHub token names."""
    return (
        os.environ.get("BUDDY_HEALER_TOKEN")
        or os.environ.get("GH_TOKEN")
        or os.environ.get("GITHUB_TOKEN")
    )


TOKEN = resolve_token()
OUT = ROOT / "artifacts/pr_healing_receipt.json"
LESSONS = Path("data/training/self_healing_lessons.jsonl")
FAILURES = {"failure", "timed_out"}
SECRET_PATTERNS = [
    re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[A-Za-z0-9._~+/=-]+"),
    re.compile(r"(?i)((?:api[_-]?key|token|password|secret)\s*[=:]\s*)[^\s,;]+"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
]

class HealerError(RuntimeError):
    pass

def redact(value: str) -> str:
    for pattern in SECRET_PATTERNS:
        value = pattern.sub(r"\1[REDACTED]" if pattern.groups else "[REDACTED]", value)
    return value[:12000]

def api(path: str, method: str = "GET", payload: dict | None = None) -> Any:
    if not TOKEN:
        raise HealerError("BUDDY_HEALER_TOKEN, GH_TOKEN, or GITHUB_TOKEN is required.")
    url = path if path.startswith("https://") else f"{API}/repos/{REPO}{path}"
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=body, method=method, headers={
        "Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1000]
        raise HealerError(f"GitHub API {exc.code} for {path}: {detail}") from exc

def git(args: list[str], cwd: Path, check: bool = False) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=True, timeout=180)
    if check and result.returncode:
        raise HealerError(f"git {' '.join(args)} failed: {result.stderr[-2000:]}")
    return result

def pytest_gate(worktree: Path) -> tuple[bool, str, int, int, int]:
    """Run untrusted PR tests in a source snapshot with an independent local Git repo."""
    with tempfile.TemporaryDirectory(prefix="buddy-pytest-sandbox-") as tmp:
        sandbox = Path(tmp) / "repository"
        ignored = shutil.ignore_patterns(
            ".git", ".venv", ".venv-*", "__pycache__", ".pytest_cache",
            ".ruff_cache", ".mypy_cache", "node_modules",
        )
        shutil.copytree(worktree, sandbox, ignore=ignored, symlinks=True)
        root = sandbox.resolve()
        for directory, directories, files in os.walk(sandbox):
            for name in [*directories, *files]:
                candidate = Path(directory) / name
                if candidate.is_symlink():
                    try:
                        candidate.resolve(strict=True).relative_to(root)
                    except (OSError, ValueError):
                        return False, "SANDBOX_REJECTED_EXTERNAL_SYMLINK: " + str(candidate), 0, 0, 0
        init = subprocess.run(["git", "init", "-b", "main"], cwd=sandbox,
                              text=True, capture_output=True, timeout=60)
        if init.returncode:
            return False, "SANDBOX_GIT_INIT_FAILED: " + init.stderr[-3000:], 0, 0, 0
        subprocess.run(["git", "config", "user.name", "Buddy Test Sandbox"], cwd=sandbox, check=True)
        subprocess.run(["git", "config", "user.email", "sandbox@invalid.local"], cwd=sandbox, check=True)
        subprocess.run(["git", "add", "-A"], cwd=sandbox, check=True)
        snapshot = subprocess.run(["git", "commit", "-m", "isolated candidate snapshot"],
                                  cwd=sandbox, text=True, capture_output=True, timeout=120)
        if snapshot.returncode:
            return False, "SANDBOX_SNAPSHOT_FAILED: " + snapshot.stderr[-3000:], 0, 0, 0
        # Use an allowlist rather than trying to enumerate every possible secret prefix.
        # The test process gets no GitHub/cloud credentials or runner control-plane variables.
        home = Path(tmp) / "home"
        temp_dir = Path(tmp) / "tmp"
        home.mkdir()
        temp_dir.mkdir()
        safe_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(home),
            "TMPDIR": str(temp_dir),
            "TEMP": str(temp_dir),
            "TMP": str(temp_dir),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        collect = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=sandbox, env=safe_env, text=True, capture_output=True, timeout=900)
        output = collect.stdout + "\n" + collect.stderr
        match = re.search(r"(\d+)\s+tests?\s+collected", output)
        count = int(match.group(1)) if match else 0
        if collect.returncode != 0 or count < 1:
            return False, "TEST_COLLECTION_FAILED\n" + output[-8000:], count, 0, 0
        if subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                          cwd=sandbox, capture_output=True, text=True).stdout:
            return False, "TEST_COLLECTION_MODIFIED_SANDBOX\n" + output[-4000:], count, 0, 0
        run = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=short"],
            cwd=sandbox, env=safe_env, text=True, capture_output=True, timeout=2400)
        final_status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=sandbox, capture_output=True, text=True).stdout
        if final_status:
            return False, "TEST_EXECUTION_MODIFIED_SANDBOX\n" + final_status[-4000:] + "\n" + run.stdout[-4000:], count, 0, 0
        run_output = run.stdout + "\n" + run.stderr
        passed_match = re.search(r"(\d+)\s+passed", run_output)
        skipped_match = re.search(r"(\d+)\s+skipped", run_output)
        passed_count = int(passed_match.group(1)) if passed_match else 0
        skipped_count = int(skipped_match.group(1)) if skipped_match else 0
        # Pytest exits 0 when every test is skipped. Such a run is not proof
        # that the candidate behavior was exercised.
        verified = run.returncode == 0 and passed_count > 0
        if run.returncode == 0 and passed_count == 0:
            run_output += "\nVERIFICATION_REJECTED: no test actually passed"
        return verified, redact(run_output), count, passed_count, skipped_count

def is_healer_owned_pr(branch: str, title: str) -> bool:
    """Prevent recursive self-repair of the healer that owns this workflow."""
    return (
        branch.startswith("buddy-healer/")
        or "pr-healer" in branch.lower()
        or "pr healer" in title.lower()
        or "autonomous pr healer" in title.lower()
    )


def triage_signal_sha(
    check_runs: list[dict[str, Any]], merge_conflict: bool, behind_main_by: int
) -> str:
    signal = {
        "checks": sorted(
            (
                str(item.get("id", "")),
                str(item.get("name", "")),
                str(item.get("status", "")),
                str(item.get("conclusion", "")),
            )
            for item in check_runs
        ),
        "merge_conflict": bool(merge_conflict),
        "behind_main_by": int(behind_main_by),
    }
    encoded = json.dumps(signal, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]


def triage_marker(head_sha: str, main_sha: str, signal_sha: str) -> str:
    return (
        f"<!-- buddy-pr-healer-triage:v1 head={head_sha} "
        f"main={main_sha} signal={signal_sha} -->"
    )


def has_triage_marker(
    pr_number: int, head_sha: str, main_sha: str, signal_sha: str
) -> bool:
    marker = triage_marker(head_sha, main_sha, signal_sha)
    comments = api(
        f"/issues/{pr_number}/comments?per_page=100&sort=updated&direction=desc"
    )
    return any(marker in str(comment.get("body", "")) for comment in comments)


def record_triage_marker(pr: dict[str, Any], result: dict[str, Any]) -> None:
    """Persist a non-sensitive exact-head receipt so later 50-item batches can advance."""
    reason = str(result.get("reason", ""))
    retryable = {
        "failed_workflow_logs_unavailable_no_repair_or_distillation",
        "main_advanced_during_repair_retry_against_latest_main",
        "pr_head_changed_since_triage",
        "original_pr_closed_or_head_changed_during_repair",
        "batch_time_budget_exhausted",
    }
    if result.get("status") == "deferred" or reason in retryable:
        return
    marker = triage_marker(pr["sha"], pr["main_sha"], pr["triage_signal_sha"])
    status = str(result.get("status", "unknown"))
    summary = str(result.get("reason", "No additional reason supplied."))
    repair_pr = result.get("repair_pr")
    body = (
        f"{marker}\n"
        "Buddy PR healer exact-SHA triage receipt.\n\n"
        f"- Source head: `{pr['sha']}`\n"
        f"- Main at triage: `{pr['main_sha']}`\n"
        f"- Result: `{status}`\n"
        f"- Reason: {summary}\n"
        + (f"- Draft repair PR: #{repair_pr}\n" if repair_pr else "")
        + "\nThis receipt prevents the same source-head/main-SHA pair from occupying "
        "later 50-item batches. A new PR head or new main SHA is eligible for re-triage."
    )
    api(f"/issues/{pr['number']}/comments", "POST", {"body": body})


def list_broken(limit: int) -> list[dict[str, Any]]:
    """Return up to limit untriaged main-target PRs, paging past prior batch receipts."""
    main_sha = api("/branches/main")["commit"]["sha"]
    broken: list[dict[str, Any]] = []
    page = 1
    while len(broken) < limit:
        prs = api(
            f"/pulls?state=open&per_page=100&page={page}&sort=updated&direction=asc"
        )
        if not prs:
            break
        for item in prs:
            number = item["number"]
            detail = api(f"/pulls/{number}")
            head = detail["head"]
            if head.get("repo", {}).get("full_name", "").lower() != REPO.lower():
                continue
            if is_healer_owned_pr(head.get("ref", ""), detail.get("title", "")):
                continue
            # This healer reconciles only PRs whose actual target is main.
            if detail.get("base", {}).get("ref") != "main":
                continue
            head_sha = head["sha"]
            checks = api(f"/commits/{head_sha}/check-runs?per_page=100")
            runs = checks.get("check_runs", [])
            failed = [c for c in runs if c.get("conclusion") in FAILURES]
            blocked = [c for c in runs if c.get("conclusion") == "action_required"]
            conflict = detail.get("mergeable") is False
            comparison = api(f"/compare/{main_sha}...{head_sha}")
            behind_main_by = int(comparison.get("behind_by") or 0)
            signal_sha = triage_signal_sha(runs, conflict, behind_main_by)
            if failed or conflict or blocked or behind_main_by > 0:
                if has_triage_marker(number, head_sha, main_sha, signal_sha):
                    continue
                broken.append({
                    "number": number,
                    "title": detail["title"],
                    "branch": head["ref"],
                    "base": detail["base"]["ref"],
                    "reconcile_base": "main",
                    "main_sha": main_sha,
                    "triage_signal_sha": signal_sha,
                    "behind_main_by": behind_main_by,
                    "sha": head_sha,
                    "failed_checks": [c["name"] for c in failed],
                    "blocked_checks": [c["name"] for c in blocked],
                    "merge_conflict": conflict,
                    "draft": detail.get("draft", False),
                })
                if len(broken) >= limit:
                    break
        if len(prs) < 100:
            break
        page += 1
    return broken

def resolve_jsonl_conflicts(worktree: Path) -> list[str]:
    unresolved = git(["diff", "--name-only", "--diff-filter=U"], worktree).stdout.splitlines()
    resolved = []
    for rel in unresolved:
        if not rel.endswith(".jsonl"):
            continue
        sides = []
        for stage in ("2", "3"):
            blob = git(["show", f":{stage}:{rel}"], worktree)
            if blob.returncode:
                sides = []
                break
            sides.append(blob.stdout)
        if not sides:
            continue
        records = {}
        try:
            for side in sides:
                for line in side.splitlines():
                    if not line.strip():
                        continue
                    value = json.loads(line)
                    if not isinstance(value, dict):
                        raise ValueError("JSONL rows must be objects")
                    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                    records[hashlib.sha256(canonical.encode()).hexdigest()] = canonical
        except (ValueError, json.JSONDecodeError, UnicodeError):
            continue
        path = worktree / rel
        root = worktree.resolve()
        if path.is_symlink():
            continue
        unsafe_parent = False
        for parent in (path.parent, *path.parent.parents):
            if parent == worktree.parent:
                break
            if parent.is_symlink():
                unsafe_parent = True
                break
            try:
                parent.resolve(strict=False).relative_to(root)
            except ValueError:
                unsafe_parent = True
                break
        if unsafe_parent:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(records[k] for k in sorted(records)) + "\n", encoding="utf-8")
        git(["add", "--", rel], worktree, check=True)
        resolved.append(rel)
    return resolved

def fetch_failure_logs(pr: dict[str, Any]) -> str:
    runs = api(f"/actions/runs?head_sha={pr['sha']}&per_page=100").get("workflow_runs", [])
    failed = [run for run in runs if run.get("conclusion") in FAILURES]
    chunks = []
    for run in failed:
        command = subprocess.run(
            ["gh", "run", "view", str(run["id"]), "--repo", REPO, "--log-failed"],
            text=True, capture_output=True, timeout=180,
            env={**os.environ, "GH_TOKEN": TOKEN or ""},
        )
        if command.returncode == 0 and command.stdout.strip():
            chunks.append(f"RUN {run['id']} {run.get('name', '')}\n{command.stdout[-16000:]}")
    return redact("\n\n".join(chunks))


def root_cause(pr: dict[str, Any], log: str) -> list[str]:
    text = log.lower()
    categories = []
    if pr["merge_conflict"]:
        categories.append("merge_conflict")
    if int(pr.get("behind_main_by", 0)) > 0:
        categories.append("mainline_drift")
    if "modulenotfounderror" in text or "no module named" in text:
        categories.append("missing_dependency_or_import")
    if "ruff" in text or "format" in text or "lint" in text:
        categories.append("format_or_lint")
    if "assertionerror" in text or "failed" in text:
        categories.append("test_regression")
    return categories or (["blocked_workflow_approval"] if pr["blocked_checks"] else ["unclassified_ci_failure"])

def worktree_status(worktree: Path) -> str:
    return git(["status", "--porcelain", "--untracked-files=all"], worktree).stdout


def git_authenticated(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    if not TOKEN:
        raise HealerError("Repair token is unavailable for authenticated Git operations.")
    with tempfile.TemporaryDirectory(prefix="buddy-git-auth-") as tmp:
        askpass = Path(tmp) / "askpass.sh"
        askpass.write_text(
            "#!/bin/sh" + chr(10)
            + 'case "$1" in *Username*) echo x-access-token ;; *) echo "$BUDDY_GIT_TOKEN" ;; esac'
            + chr(10),
            encoding="utf-8",
        )
        askpass.chmod(0o700)
        env = {**os.environ, "GIT_ASKPASS": str(askpass), "GIT_TERMINAL_PROMPT": "0",
               "BUDDY_GIT_TOKEN": TOKEN}
        return subprocess.run(["git", *args], cwd=cwd, env=env, text=True,
                              capture_output=True, timeout=180)


def push_repair_branch(repo_root: Path, branch_name: str) -> None:
    result = git_authenticated(["push", "origin", f"{branch_name}:{branch_name}"], repo_root)
    if result.returncode:
        raise HealerError("Isolated repair branch push failed: " + result.stderr[-1500:])



def format_python_files(worktree: Path, changed_files: list[str]) -> tuple[bool, str]:
    """Apply deterministic Ruff/Black formatting and lint checks to changed Python files."""
    root = worktree.resolve()
    py_files = []
    for rel in sorted(set(changed_files)):
        if not rel.endswith(".py"):
            continue
        candidate = worktree / rel
        if candidate.is_symlink():
            return False, f"refusing to format symlinked Python path: {rel}"
        if not candidate.is_file():
            continue
        try:
            candidate.resolve(strict=True).relative_to(root)
        except (OSError, ValueError):
            return False, f"refusing Python path outside worktree: {rel}"
        py_files.append(rel)
    if not py_files:
        return True, "no changed Python files"
    commands = [
        ["ruff", "format", *py_files],
        ["ruff", "check", "--fix", *py_files],
        ["ruff", "check", *py_files],
        ["black", "--check", *py_files],
    ]
    output = []
    for command in commands:
        completed = subprocess.run(
            command,
            cwd=worktree,
            text=True,
            capture_output=True,
            timeout=300,
        )
        output.append(completed.stdout + "\\n" + completed.stderr)
        if completed.returncode:
            return (
                False,
                f"{command[0]} failed with exit {completed.returncode}: "
                + "\\n".join(output)[-6000:],
            )
    return True, "\\n".join(output)[-6000:]

def heal(pr: dict[str, Any], repo_root: Path) -> dict[str, Any]:
    result = {"pr": pr["number"], "status": "escalated", "strategies": []}
    if pr["blocked_checks"]:
        result["reason"] = "workflow_approval_required_not_a_code_failure"
        return result
    if pr["base"] == pr["branch"] or pr["base"].startswith("buddy-healer/"):
        result["reason"] = "unsafe_base_or_healer_branch"
        return result
    with tempfile.TemporaryDirectory(prefix=f"buddy-heal-{pr['number']}-") as tmp:
        wt = Path(tmp) / "worktree"
        repair_branch = f"buddy-healer/pr-{pr['number']}-{pr['sha'][:8]}-{hashlib.sha256(pr['base'].encode()).hexdigest()[:8]}"
        owner = REPO.split("/", 1)[0]
        query = urllib.parse.urlencode({"state": "open", "head": f"{owner}:{repair_branch}",
                                        "base": pr["branch"]})
        existing = api(f"/pulls?{query}")
        if existing:
            result.update(status="repair_pr_already_open", repair_pr=existing[0]["number"],
                          repair_branch=repair_branch)
            return result
        branch_ref = urllib.parse.quote(repair_branch, safe="")
        try:
            api(f"/branches/{branch_ref}")
        except HealerError as exc:
            if "404" not in str(exc):
                raise
        else:
            result.update(reason="orphaned_repair_branch_requires_review", repair_branch=repair_branch)
            return result
        fetch = git_authenticated(["fetch", "origin", pr["branch"], "main"], repo_root)
        if fetch.returncode:
            raise HealerError("Could not fetch PR and base refs: " + fetch.stderr[-1500:])
        fetched_head = git(["rev-parse", f"origin/{pr['branch']}"], repo_root, check=True).stdout.strip()
        if fetched_head != pr["sha"]:
            result["reason"] = "pr_head_changed_since_triage"
            return result
        git(["worktree", "add", "--detach", str(wt), f"origin/{pr['branch']}"], repo_root, check=True)
        try:
            merge = git(["merge", "--no-edit", "origin/main"], wt)
            trace = fetch_failure_logs(pr)
            if pr["failed_checks"] and not trace:
                result["reason"] = "failed_workflow_logs_unavailable_no_repair_or_distillation"
                return result
            if not trace and int(pr.get("behind_main_by", 0)) > 0:
                trace = (
                    f"PR branch {pr['branch']} is {pr['behind_main_by']} commits behind "
                    f"main at {pr.get('main_sha', 'unknown SHA')}."
                )
            if merge.returncode:
                trace = redact(trace + "\n" + merge.stdout + "\n" + merge.stderr)
                resolved = resolve_jsonl_conflicts(wt)
                remaining = git(["diff", "--name-only", "--diff-filter=U"], wt).stdout.strip()
                if remaining:
                    git(["merge", "--abort"], wt)
                    result.update(reason="manual_conflict_review_required", conflicted_files=remaining.splitlines())
                    return result
                if resolved:
                    result["strategies"].append("validated_jsonl_union:" + ",".join(resolved))
                git(["commit", "-m", f"chore(healer): reconcile PR #{pr['number']} with {pr['base']}"], wt, check=True)
            changed = git(["diff", "--name-only", "origin/main...HEAD"], wt).stdout.splitlines()
            quality_ok, quality_log = format_python_files(wt, changed)
            if not quality_ok:
                result.update(
                    reason="python_format_or_lint_gate_failed",
                    detail=redact(quality_log)[-6000:],
                )
                return result
            if git(["diff", "--quiet"], wt).returncode != 0:
                result["strategies"].append("ruff_format_and_lint_changed_python_files")
            candidate_status = worktree_status(wt)
            passed, test_log, count, passed_count, skipped_count = pytest_gate(wt)
            if worktree_status(wt) != candidate_status:
                result["reason"] = "test_execution_modified_worktree"
                return result
            if not passed:
                result.update(reason="sandbox_test_gate_failed_or_empty",
                              root_causes=root_cause(pr, test_log), trace_tail=test_log[-3000:])
                return result
            patch = git(["diff", f"origin/{pr['branch']}...HEAD"], wt).stdout
            if not patch.strip():
                if pr["failed_checks"]:
                    result.update(
                        status="escalated",
                        reason="no_patch_generated_for_failed_checks",
                        root_causes=root_cause(pr, trace + "\\n" + test_log),
                        collected_tests=count,
                    )
                else:
                    result.update(status="already_current_and_green", collected_tests=count)
                return result
            categories = root_cause(pr, trace + "\n" + test_log)
            base_sha = git(["rev-parse", "origin/main"], wt, check=True).stdout.strip()
            verified_sha = git(["rev-parse", "HEAD"], wt, check=True).stdout.strip()
            lesson = distill_verified_repair(
                output_path=wt / LESSONS, repository=REPO, pr_number=pr["number"],
                source_head_sha=pr["sha"], base_sha=base_sha,
                verified_commit_sha=verified_sha, root_cause_categories=categories,
                failure_traceback=trace, verified_patch=patch,
                collected_tests=count, passed_tests=passed_count, skipped_tests=skipped_count, pytest_exit_code=0)
            final_status = worktree_status(wt)
            passed, final_log, final_count, final_passed_count, final_skipped_count = pytest_gate(wt)
            if worktree_status(wt) != final_status:
                result["reason"] = "post_distillation_tests_modified_worktree"
                return result
            if not passed:
                result.update(reason="post_distillation_test_gate_failed", trace_tail=final_log[-3000:])
                return result
            git(["add", "--", str(LESSONS)], wt, check=True)
            git(["add", "-u"], wt, check=True)
            git(["commit", "-m", f"fix(healer): verified repair for PR #{pr['number']}"], wt, check=True)
            latest_pr = api(f"/pulls/{pr['number']}")
            latest_main_sha = api("/branches/main")["commit"]["sha"]
            if latest_pr.get("state") != "open" or latest_pr.get("head", {}).get("sha") != pr["sha"]:
                result["reason"] = "original_pr_closed_or_head_changed_during_repair"
                return result
            if latest_main_sha != base_sha:
                result["reason"] = "main_advanced_during_repair_retry_against_latest_main"
                return result
            git(["branch", "-f", repair_branch, "HEAD"], repo_root, check=True)
            push_repair_branch(repo_root, repair_branch)
            created = api("/pulls", "POST", {"title": f"Verified repair for PR #{pr['number']}: {', '.join(categories)}",
                "head": repair_branch, "base": pr["branch"], "draft": True,
                "body": (f"Isolated repair for PR #{pr['number']}.\n\n"
                         f"- Root causes: {', '.join(categories)}\n"
                         f"- Sandbox: {final_count} tests collected; pytest exit 0 after repair and distillation.\n"
                         f"- Lesson: {lesson['lesson_id']} (candidate only; not yet trained).\n"
                         "- Draft PR; the original PR branch and base branch were not force-pushed.")})
            result.update(status="verified_repair_pr_opened", repair_pr=created["number"],
                          repair_branch=repair_branch, lesson_id=lesson["lesson_id"],
                          collected_tests=final_count, passed_tests=final_passed_count,
                          skipped_tests=final_skipped_count)
            return result
        finally:
            git(["worktree", "remove", "--force", str(wt)], repo_root)

def strip_process_secrets() -> None:
    """Remove credentials from the parent environment before running PR-controlled tests."""
    secret_suffixes = (
        "_TOKEN", "_API_KEY", "_SECRET", "_PASSWORD", "_CREDENTIALS",
        "_PRIVATE_KEY", "_ACCESS_KEY",
    )
    for credential_name in list(os.environ):
        if (
            credential_name.startswith(("GH_", "GITHUB_", "ACTIONS_", "AWS_", "AZURE_", "GOOGLE_"))
            or credential_name.endswith(secret_suffixes)
            or credential_name == "BUDDY_HEALER_TOKEN"
        ):
            os.environ.pop(credential_name, None)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--max-seconds", type=int, default=16200)
    args = parser.parse_args()
    if not 1 <= args.limit <= 50:
        parser.error("--limit must be between 1 and 50")
    if args.max_seconds < 60:
        parser.error("--max-seconds must be at least 60")
    if not TOKEN:
        parser.error("Set BUDDY_HEALER_TOKEN, GH_TOKEN, or GITHUB_TOKEN.")
    strip_process_secrets()
    deadline = time.monotonic() + args.max_seconds
    results = []
    candidates = list_broken(args.limit)
    for pr in candidates:
        if time.monotonic() >= deadline:
            results.extend({"pr": item["number"], "status": "deferred",
                            "reason": "batch_time_budget_exhausted"}
                           for item in candidates[len(results):])
            break
        try:
            outcome = heal(pr, args.repo_root)
            record_triage_marker(pr, outcome)
            results.append(outcome)
        except Exception as exc:
            results.append({"pr": pr["number"], "status": "escalated",
                            "reason": type(exc).__name__, "detail": redact(str(exc))[:1500]})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    summary = {"created_at": datetime.now(timezone.utc).isoformat(), "repository": REPO,
               "scanned_limit": args.limit, "processed": len(results),
               "deferred": sum(x["status"] == "deferred" for x in results), "results": results}
    OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"processed": len(results),
        "verified_repair_prs": sum(x["status"] == "verified_repair_pr_opened" for x in results),
        "escalated": sum(x["status"] == "escalated" for x in results)}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
