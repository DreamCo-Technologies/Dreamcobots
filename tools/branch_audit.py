"""Resumable, read-only branch divergence audit. Never changes GitHub refs."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import re
import urllib.error
import urllib.parse
import urllib.request

from tools.github_api_safety import same_origin_open

API = "https://api.github.com"
VALID_TERMINAL_STATUSES = {
    "UP_TO_DATE",
    "BEHIND_ONLY_NO_UNIQUE_COMMITS",
    "AHEAD_OF_MAIN",
    "DIVERGED_WITH_UNIQUE_WORK",
}


class GitHubRateLimitError(RuntimeError):
    """Raised when GitHub asks the audit to stop and retry after its quota resets."""

    def __init__(self, message, retry_after=None, reset_at=None):
        super().__init__(message)
        self.retry_after = retry_after
        self.reset_at = reset_at


def request(url, token):
    expected = urllib.parse.urlsplit(API)
    target = urllib.parse.urlsplit(url)
    if target.scheme != "https" or target.netloc != expected.netloc:
        raise RuntimeError(
            "Refusing to send GitHub token to a different or non-HTTPS API origin"
        )
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DreamCo-Branch-Audit",
        },
    )
    try:
        with same_origin_open(req, expected.netloc, timeout=45) as r:
            return json.loads(r.read().decode()), dict(r.headers)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        remaining = e.headers.get("X-RateLimit-Remaining")
        retry_after = e.headers.get("Retry-After")
        reset_at = e.headers.get("X-RateLimit-Reset")
        is_rate_limit = e.code == 429 or (
            e.code == 403 and (remaining == "0" or "rate limit" in detail.lower())
        )
        message = f"GitHub HTTP {e.code}: {detail}"
        if is_rate_limit:
            raise GitHubRateLimitError(
                message, retry_after=retry_after, reset_at=reset_at
            ) from e
        raise RuntimeError(message) from e


def paginate(url, token):
    rows = []
    seen = set()
    while url:
        if url in seen:
            raise RuntimeError("Pagination loop; refusing incomplete branch inventory")
        seen.add(url)
        data, headers = request(url, token)
        if not isinstance(data, list):
            raise RuntimeError("Unexpected branch-list response")  # noqa: TRY004
        rows.extend(data)
        link = headers.get("Link", "")
        url = None
        for part in link.split(","):
            if 'rel="next"' in part:
                url = part[part.find("<") + 1 : part.find(">")]
                break
    return rows


def initial_state(repo, base_sha, branches, default_branch="main"):
    if not isinstance(repo, str) or repo.count("/") != 1 or not all(repo.split("/", 1)):
        raise ValueError("repository must be in owner/name form")
    if not isinstance(default_branch, str) or not default_branch:
        raise ValueError("default branch must be a non-empty string")
    if not isinstance(base_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", base_sha):
        raise ValueError(
            "default branch must be pinned to an exact 40-character commit SHA"
        )
    branch_heads = {}
    for item in branches:
        name = item.get("name")
        sha = (item.get("commit") or {}).get("sha")
        if not isinstance(name, str) or not name:
            raise ValueError("Branch inventory contains an entry without a valid name")
        if name == default_branch:
            continue
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError(f"Branch inventory omitted an exact head SHA for {name!r}")
        if name in branch_heads:
            raise ValueError(
                f"Branch inventory returned duplicate branch name {name!r}"
            )
        branch_heads[name] = sha
    names = sorted(branch_heads)
    if not names:
        raise ValueError("Branch inventory is empty; refusing to mark audit complete")
    return {
        "schema_version": "1.1",
        "repository": repo,
        "default_branch": default_branch,
        "default_branch_sha": base_sha,
        "cycle_started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "branch_names": names,
        "branch_heads": branch_heads,
        "branch_count": len(names),
        "cursor": 0,
        "results": {},
        "inventory_complete": True,
    }


def capture_initial_state(repo, default_branch, token, api=API):
    owner, name = repo.split("/", 1)
    base = f"{api}/repos/{owner}/{name}"
    ref_url = f"{base}/git/ref/heads/{urllib.parse.quote(default_branch, safe='')}"

    def read_default_sha():
        response, _headers = request(ref_url, token)
        sha = (response.get("object") or {}).get("sha")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise RuntimeError("Default branch ref did not return an exact commit SHA")
        return sha

    sha_before = read_default_sha()
    first_rows = paginate(f"{base}/branches?per_page=100", token)
    sha_between = read_default_sha()
    second_rows = paginate(f"{base}/branches?per_page=100", token)
    sha_after = read_default_sha()
    if sha_before != sha_between or sha_between != sha_after:
        raise RuntimeError(
            "Default branch moved while the branch inventory was being captured"
        )
    first = initial_state(repo, sha_before, first_rows, default_branch)
    second = initial_state(repo, sha_after, second_rows, default_branch)
    if first["branch_heads"] != second["branch_heads"]:
        raise RuntimeError(
            "Branch names or exact head SHAs changed during inventory capture; retry the full inventory"
        )
    return second


def run_batch(repo, token, state, batch_size, api=API):
    owner, name = repo.split("/", 1)
    base = f"{api}/repos/{owner}/{name}"
    names = state["branch_names"]
    results = state["results"]
    pending = [
        n
        for n in names
        if results.get(n, {}).get("status") not in VALID_TERMINAL_STATUSES
    ]
    batch = pending[:batch_size]
    attempted = 0
    state.pop("rate_limit_pause", None)
    for branch in batch:
        expected_head_sha = state.get("branch_heads", {}).get(branch)
        if not isinstance(expected_head_sha, str) or not re.fullmatch(
            r"[0-9a-f]{40}", expected_head_sha
        ):
            results[branch] = {
                "name": branch,
                "status": "RETRY_REQUIRED",
                "error": "Pinned branch head SHA is missing or invalid",
            }
            attempted += 1
            continue
        compare_spec = f"{state['default_branch_sha']}...{expected_head_sha}"
        encoded = urllib.parse.quote(compare_spec, safe=".")
        try:
            data, _headers = request(f"{base}/compare/{encoded}", token)
            ahead = data.get("ahead_by")
            behind = data.get("behind_by")
            if not isinstance(ahead, int) or not isinstance(behind, int):
                raise RuntimeError(
                    "Compare response omitted ahead_by/behind_by"
                )  # noqa: TRY004
            reported_head = (data.get("head_commit") or {}).get("sha")
            if reported_head and reported_head != expected_head_sha:
                raise RuntimeError(
                    "Compare response head SHA differs from the pinned branch inventory"
                )
            reported_base = (data.get("base_commit") or {}).get("sha")
            if reported_base and reported_base != state["default_branch_sha"]:
                raise RuntimeError(
                    "Compare response base SHA differs from the pinned default-branch snapshot"
                )
            status = (
                "UP_TO_DATE"
                if ahead == 0 and behind == 0
                else (
                    "BEHIND_ONLY_NO_UNIQUE_COMMITS"
                    if ahead == 0 and behind > 0
                    else (
                        "AHEAD_OF_MAIN"
                        if ahead > 0 and behind == 0
                        else "DIVERGED_WITH_UNIQUE_WORK"
                    )
                )
            )
            results[branch] = {
                "name": branch,
                "ahead_by": ahead,
                "behind_by": behind,
                "status": status,
                "head_sha": expected_head_sha,
                "merge_base_sha": (data.get("merge_base_commit") or {}).get("sha"),
                "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            }
        except GitHubRateLimitError as exc:
            state["rate_limit_pause"] = {
                "message": str(exc)[:500],
                "retry_after": exc.retry_after,
                "reset_at": exc.reset_at,
                "paused_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            }
            attempted += 1
            break
        except Exception as exc:  # noqa: BLE001
            results[branch] = {
                "name": branch,
                "status": "RETRY_REQUIRED",
                "error": str(exc)[:500],
                "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            }
        attempted += 1
        state["cursor"] = len([x for x in names if x in results])
        state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    state["completed_full_cycle"] = (
        state.get("inventory_complete") is True
        and len(results) == len(names)
        and all(
            results.get(name, {}).get("status") in VALID_TERMINAL_STATUSES
            for name in names
        )
    )
    state["pending_count"] = sum(
        1
        for n in names
        if results.get(n, {}).get("status") not in VALID_TERMINAL_STATUSES
    )
    state["processed_this_run"] = attempted
    return state


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--repository",
        default=os.getenv("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"),
    )
    p.add_argument("--default-branch", default=os.getenv("DEFAULT_BRANCH", "main"))
    p.add_argument(
        "--batch-size", type=int, default=int(os.getenv("BATCH_SIZE", "400"))
    )
    p.add_argument("--state", default="audit_output/branch_audit_state.json")
    p.add_argument("--new-cycle", action="store_true")
    a = p.parse_args()
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if not token:
        p.error("GH_TOKEN or GITHUB_TOKEN is required")
    if a.batch_size < 1:
        p.error("--batch-size must be positive")
    owner, name = a.repository.split("/", 1)
    base = f"{API}/repos/{owner}/{name}"
    path = pathlib.Path(a.state)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not a.new_cycle:
        state = json.loads(path.read_text())
        if state.get("schema_version") != "1.1" or not isinstance(
            state.get("branch_heads"), dict
        ):
            p.error(
                "Existing audit state uses an obsolete or incomplete schema; archive it and start a new cycle with --new-cycle"
            )
        if (
            state.get("repository") != a.repository
            or state.get("default_branch") != a.default_branch
        ):
            p.error(
                "Existing state belongs to another repository/default branch; use --new-cycle after archiving it"
            )
        current_ref, _ = request(
            f"{base}/git/ref/heads/{urllib.parse.quote(a.default_branch, safe='')}",
            token,
        )
        if current_ref["object"]["sha"] != state.get("default_branch_sha"):
            p.error(
                "Default branch moved during this audit cycle; archive the state file and start a new cycle with --new-cycle"
            )
    else:
        try:
            state = capture_initial_state(a.repository, a.default_branch, token)
        except (RuntimeError, ValueError) as exc:
            p.error(f"Could not capture a consistent exact-SHA branch inventory: {exc}")
    state = run_batch(a.repository, token, state, a.batch_size)
    path.write_text(json.dumps(state, indent=2) + "\n")
    print(
        json.dumps(
            {
                "total": len(state["branch_names"]),
                "processed_this_run": state["processed_this_run"],
                "pending": state["pending_count"],
                "completed_full_cycle": state["completed_full_cycle"],
                "state_file": str(path),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
