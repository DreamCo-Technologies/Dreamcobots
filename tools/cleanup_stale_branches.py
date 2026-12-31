"""Dry-run-first branch cleanup. Requires an exact repository confirmation to mutate refs."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request

from tools.github_api_safety import same_origin_open

PROTECTED = {"main", "master", "develop", "staging", "prod", "production"}
PREFIXES = ("release/", "hotfix/")


def request(method, url, token, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "DreamCo-Branch-Cleanup",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with same_origin_open(
            req, urllib.parse.urlsplit(url).netloc, timeout=45
        ) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and method == "GET":
            return None
        raise


def open_pr_refs(base, token):
    url = base + "/pulls?state=open&per_page=100"
    expected_origin = urllib.parse.urlsplit(base)
    heads = set()
    seen = set()
    while url:
        target_origin = urllib.parse.urlsplit(url)
        if (
            target_origin.scheme != "https"
            or target_origin.netloc != expected_origin.netloc
        ):
            raise RuntimeError(
                "Refusing to send GitHub token to a different or non-HTTPS open-PR pagination origin"
            )
        if url in seen:
            raise RuntimeError("Open-PR pagination loop; refusing cleanup")
        seen.add(url)
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "DreamCo-Branch-Cleanup",
            },
        )
        with same_origin_open(req, expected_origin.netloc, timeout=45) as response:
            rows = json.loads(response.read().decode("utf-8"))
            if not isinstance(rows, list) or any(
                not isinstance(row, dict) for row in rows
            ):
                raise RuntimeError(
                    "Open-PR inventory returned malformed page data; refusing cleanup"
                )
            for row in rows:
                head = (row.get("head") or {}).get("ref")
                base = (row.get("base") or {}).get("ref")
                if (
                    not isinstance(head, str)
                    or not head
                    or not isinstance(base, str)
                    or not base
                ):
                    raise RuntimeError(
                        "Open-PR inventory omitted a head or base branch; refusing cleanup"
                    )
                heads.add(head)
                heads.add(base)
            link = response.headers.get("Link", "")
        url = None
        for part in link.split(","):
            if 'rel="next"' in part:
                url = part[part.find("<") + 1 : part.find(">")]
                break
    return heads


def validate_git_inventory(git_inventory, repository, audit):
    if not isinstance(git_inventory, dict):
        message = "Git-native inventory must be a JSON object"
        raise ValueError(message)  # noqa: TRY004
    if (
        git_inventory.get("schema") != "dreamco.buddy.branch_recovery_inventory.v1"
        or git_inventory.get("repository") != repository
        or git_inventory.get("main_branch") != audit.get("default_branch")
        or git_inventory.get("main_sha") != audit.get("default_branch_sha")
        or git_inventory.get("inventory_complete") is not True
    ):
        raise ValueError(
            "Git-native inventory must be complete and match the exact repository, default branch, and pinned main SHA"
        )
    branches = git_inventory.get("branches")
    if not isinstance(branches, list):
        message = "Git-native inventory is missing its branch records"
        raise ValueError(message)  # noqa: TRY004
    rows = {}
    for row in branches:
        if not isinstance(row, dict):
            message = "Git-native inventory contains a malformed branch record"
            raise ValueError(message)  # noqa: TRY004
        name = row.get("branch")
        head_sha = row.get("head_sha")
        if not isinstance(name, str) or not name:
            raise ValueError("Git-native inventory contains a branch without a name")
        if name in rows:
            raise ValueError(f"Git-native inventory contains duplicate branch {name!r}")
        if not isinstance(head_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", head_sha):
            raise ValueError(
                f"Git-native inventory lacks an exact head SHA for {name!r}"
            )
        if row.get("main_sha") != audit.get("default_branch_sha"):
            raise ValueError(
                f"Git-native branch {name!r} was measured against a different main SHA"
            )
        if row.get("status") == "INSPECTION_INCOMPLETE":
            raise ValueError(
                f"Git-native inventory contains incomplete branch inspection for {name!r}"
            )
        rows[name] = row
    return rows


def delete_branch_with_lease(repository, branch, expected_sha, token):
    expected_remote = f"https://github.com/{repository}"
    remote = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    if remote.returncode:
        raise RuntimeError("could not verify the local origin remote")
    if remote.stdout.strip().removesuffix(".git") != expected_remote:
        raise RuntimeError("origin remote does not match the confirmed repository")
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode("ascii")
    env = os.environ.copy()
    env.update(
        {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
            "GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {basic}",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    result = subprocess.run(
        [
            "git",
            "push",
            f"--force-with-lease=refs/heads/{branch}:{expected_sha}",
            "origin",
            f":refs/heads/{branch}",
        ],
        text=True,
        capture_output=True,
        check=False,
        env=env,
        timeout=180,
    )
    if result.returncode:
        raise RuntimeError(
            (
                result.stderr
                or result.stdout
                or "lease-protected branch deletion failed"
            ).strip()[:700]
        )
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-json", default="audit_output/branch_audit_state.json")
    parser.add_argument("--min-behind", type=int, default=500)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--confirm-repository", default="")
    parser.add_argument("--git-inventory-json", default="")
    args = parser.parse_args()
    repository = os.getenv("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if not token:
        parser.error("GH_TOKEN or GITHUB_TOKEN is required even for a verified dry-run")
    if args.min_behind < 1 or args.limit < 1:
        parser.error("--min-behind and --limit must be positive")
    if args.execute and args.confirm_repository != repository:
        parser.error(
            "--execute requires --confirm-repository exactly equal to " + repository
        )
    with open(args.audit_json, encoding="utf-8") as stream:
        audit = json.load(stream)
    if (
        audit.get("schema_version") != "1.1"
        or audit.get("repository") != repository
        or not audit.get("inventory_complete")
        or not audit.get("completed_full_cycle")
        or audit.get("pending_count") != 0
        or not isinstance(audit.get("default_branch_sha"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", audit["default_branch_sha"])
        or not isinstance(audit.get("branch_heads"), dict)
    ):
        parser.error(
            "A complete schema 1.1 exact-SHA branch audit for this repository is required"
        )
    git_rows = {}
    if args.execute:
        if not args.git_inventory_json:
            parser.error(
                "--execute also requires --git-inventory-json from the tools/buddy_branch_recovery.py inventory"
            )
        with open(args.git_inventory_json, encoding="utf-8") as stream:
            git_inventory = json.load(stream)
        try:
            git_rows = validate_git_inventory(git_inventory, repository, audit)
        except ValueError as exc:
            parser.error(str(exc))
    owner, name = repository.split("/", 1)
    base = f"https://api.github.com/repos/{owner}/{name}"
    heads = open_pr_refs(base, token)
    protected = set(PROTECTED)
    protected.add(audit.get("default_branch", "main"))
    candidates = []
    for item in audit.get("results", {}).values():
        branch = item.get("name", "")
        if item.get("status") != "BEHIND_ONLY_NO_UNIQUE_COMMITS":
            continue
        if item.get("ahead_by") != 0 or item.get("behind_by", 0) < args.min_behind:
            continue
        if branch in protected or branch.startswith(PREFIXES) or branch in heads:
            continue
        if args.execute:
            git_row = git_rows.get(branch)
            if (
                not git_row
                or git_row.get("status") != "ALREADY_INTEGRATED_OLD_REF"
                or git_row.get("ahead_by") != 0
                or git_row.get("behind_by") != item.get("behind_by")
                or git_row.get("head_sha") != item.get("head_sha")
                or git_row.get("main_sha") != audit.get("default_branch_sha")
                or git_row.get("has_open_pr") is not False
            ):
                continue
        candidates.append(item)
    print(
        f"[{'EXECUTE' if args.execute else 'DRY-RUN'}] {len(candidates)} candidates; processing {min(len(candidates), args.limit)}"
    )
    if not args.execute:
        print(
            "Dry-run candidates are API-audit leads only; deletion requires matching tools/buddy_branch_recovery.py evidence."
        )
    for item in candidates[: args.limit]:
        branch = item["name"]
        encoded = urllib.parse.quote(branch, safe="")
        deployments = request(
            "GET",
            base + "/deployments?ref=" + encoded + "&per_page=1",
            token,
        )
        if not isinstance(deployments, list):
            print("  SKIP " + branch + ": deployment references could not be verified")
            continue
        if deployments:
            print("  SKIP " + branch + ": branch has a deployment reference")
            continue
        branch_data = request("GET", base + "/branches/" + encoded, token)
        if not branch_data or branch_data.get("protected"):
            print("  SKIP " + branch + ": protected or unavailable")
            continue
        print("  " + branch + ": 0 ahead, " + str(item["behind_by"]) + " behind")
        if not args.execute:
            continue
        current = request("GET", base + "/git/ref/heads/" + encoded, token)
        expected = item.get("head_sha")
        if not current or current.get("object", {}).get("sha") != expected:
            print("    SKIP: branch SHA differs from audited SHA")
            continue
        live_base = request(
            "GET",
            base
            + "/git/ref/heads/"
            + urllib.parse.quote(audit["default_branch"], safe=""),
            token,
        )
        if (
            not live_base
            or live_base.get("object", {}).get("sha") != audit["default_branch_sha"]
        ):
            print("    SKIP: default branch moved since the pinned audit")
            continue
        compare_spec = audit["default_branch_sha"] + "..." + expected
        compare = request(
            "GET",
            base + "/compare/" + urllib.parse.quote(compare_spec, safe="."),
            token,
        )
        if (
            compare.get("ahead_by") != 0
            or compare.get("behind_by", 0) < args.min_behind
            or (
                (compare.get("base_commit") or {}).get("sha")
                not in (None, audit["default_branch_sha"])
            )
            or ((compare.get("head_commit") or {}).get("sha") not in (None, expected))
        ):
            print("    SKIP: pinned divergence changed")
            continue
        tag = "archive/branches/" + branch
        tag_ref = request(
            "GET", base + "/git/ref/tags/" + urllib.parse.quote(tag, safe=""), token
        )
        if tag_ref and tag_ref.get("object", {}).get("sha") != expected:
            print("    SKIP: archive tag exists at a different SHA")
            continue
        if not tag_ref:
            request(
                "POST",
                base + "/git/refs",
                token,
                {"ref": "refs/tags/" + tag, "sha": expected},
            )
        verified = request(
            "GET", base + "/git/ref/tags/" + urllib.parse.quote(tag, safe="/"), token
        )
        if not verified or verified.get("object", {}).get("sha") != expected:
            print("    SKIP: archive tag verification failed")
            continue
        latest_heads = open_pr_refs(base, token)
        if branch in latest_heads:
            print("    SKIP: branch became the head of an open PR")
            continue
        latest_branch = request("GET", base + "/branches/" + encoded, token)
        if not latest_branch or latest_branch.get("protected"):
            print("    SKIP: branch became protected or unavailable")
            continue
        latest_base = request(
            "GET",
            base
            + "/git/ref/heads/"
            + urllib.parse.quote(audit["default_branch"], safe=""),
            token,
        )
        if (
            not latest_base
            or latest_base.get("object", {}).get("sha") != audit["default_branch_sha"]
        ):
            print("    SKIP: default branch moved before deletion")
            continue
        final = request("GET", base + "/git/ref/heads/" + encoded, token)
        if not final or final.get("object", {}).get("sha") != expected:
            print("    SKIP: branch changed before delete")
            continue
        final_deployments = request(
            "GET", base + "/deployments?ref=" + encoded + "&per_page=1", token
        )
        if not isinstance(final_deployments, list) or final_deployments:
            print(
                "    SKIP: deployment reference appeared or could not be verified before deletion"
            )
            continue
        try:
            delete_branch_with_lease(repository, branch, expected, token)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            print("    SKIP: lease-protected deletion failed: " + str(exc)[:300])
            continue
        print("    DELETED after verified archive tag and atomic SHA lease")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
