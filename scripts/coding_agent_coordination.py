"""Validate owner-reviewed coding-agent assignments and untrusted GitHub handoffs.

Local only: no GitHub API, credential discovery, command execution, or writes.
A valid record is a reported coordination receipt, not authenticated authority.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dreamco.coding_agent_coordination.v1"
HANDOFF_SCHEMA = "dreamco.coding_agent_handoff.v1"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER = ROOT / "config/coding-agent-coordination.json"
PROVIDERS = ("codex", "claude_code", "github_copilot", "google_antigravity")
STATUSES = (
    "awaiting_owner",
    "assigned",
    "in_progress",
    "blocked",
    "ready_for_review",
    "released",
    "completed",
)
ACTIVE = {"assigned", "in_progress", "blocked", "ready_for_review"}
HANDOFFS = (
    "not_started",
    "work_in_progress",
    "blocked_dependency",
    "blocked_tests",
    "needs_owner",
    "review_requested",
    "released",
    "completed",
)
TEST_RESULTS = ("passed", "failed", "blocked", "not_run", "unknown")
MAX_BYTES = 512_000
MAX_ASSIGNMENTS = 100
MAX_PATHS = 100
MAX_TESTS = 50
SHA = re.compile(r"[0-9a-f]{40}")
HANDLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,127}")
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")
PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/?")
ASSIGNMENT_FIELDS = {
    "task_id",
    "provider",
    "repository",
    "issue",
    "pr",
    "branch",
    "status",
    "head_sha",
    "base_sha",
    "allowed_paths",
    "changed_paths",
    "tests",
    "handoff",
    "next_owner",
    "owner_review",
}
HANDOFF_FIELDS = ASSIGNMENT_FIELDS - {"owner_review", "allowed_paths"} | {"schema"}


class CoordinationError(ValueError):
    """A malformed or conflicting receipt, safe to show without input text."""


def require(condition: bool, label: str) -> None:
    if not condition:
        raise CoordinationError(label)


def exact_keys(value: Any, keys: set[str], label: str) -> None:
    require(
        isinstance(value, dict) and set(value) == keys, f"{label}: unexpected fields"
    )


def safe_value(value: Any, pattern: re.Pattern[str]) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse_json(raw: str) -> Any:
    try:
        require(len(raw.encode("utf-8")) <= MAX_BYTES, "input exceeds byte limit")
    except UnicodeError as exc:
        raise CoordinationError("input is invalid UTF-8") from exc
    try:
        return json.loads(raw, object_pairs_hook=unique_keys)
    except CoordinationError:
        raise
    except (ValueError, RecursionError) as exc:
        raise CoordinationError("invalid JSON document") from exc


def load_json(path: Path) -> Any:
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "input exceeds byte limit")
        return parse_json(raw.decode("utf-8"))
    except (OSError, UnicodeError) as exc:
        raise CoordinationError("input unavailable or invalid UTF-8") from exc


def valid_branch(value: Any) -> bool:
    if not safe_value(value, PATH):
        return False
    parts = value.split("/")
    return (
        len(value) <= 200
        and not value.endswith("/")
        and not value.startswith((".", "-"))
        and ".." not in value
        and all(not p.startswith(".") and not p.endswith((".", ".lock")) for p in parts)
        and parts[0].lower()
        not in {
            "main",
            "master",
            "develop",
            "development",
            "staging",
            "production",
            "prod",
            "release",
            "hotfix",
        }
    )


def valid_path(value: Any, *, allow_directory: bool) -> bool:
    return (
        safe_value(value, PATH)
        and len(value) <= 240
        and (allow_directory or not value.endswith("/"))
        and all(
            p.lower() not in {"", ".", "..", ".git"}
            for p in value.rstrip("/").split("/")
        )
    )


def path_list(value: Any, label: str, *, allow_directory: bool) -> None:
    require(
        isinstance(value, list) and len(value) <= MAX_PATHS, f"{label}: invalid list"
    )
    require(
        all(valid_path(p, allow_directory=allow_directory) for p in value),
        f"{label}: invalid path",
    )
    require(len(value) == len(set(value)), f"{label}: duplicate path")


def contains_path(scope: str, path: str) -> bool:
    return path == scope.rstrip("/") or (scope.endswith("/") and path.startswith(scope))


def overlaps(left: str, right: str) -> bool:
    return contains_path(
        left.casefold(), right.casefold().rstrip("/")
    ) or contains_path(right.casefold(), left.casefold().rstrip("/"))


def target_number(value: Any) -> bool:
    return type(value) is int and 0 < value <= 2**31 - 1


def comment_url(value: Any, row: dict[str, Any]) -> bool:
    if not isinstance(value, str):
        return False
    repository = re.escape(row["repository"])
    issue = row["issue"]
    pr = row["pr"]
    targets = []
    if issue is not None:
        targets.append(rf"issues/{issue}#issuecomment-[1-9][0-9]*")
    if pr is not None:
        targets.append(
            rf"pull/{pr}#(?:issuecomment|discussion_r|pullrequestreview)-[1-9][0-9]*"
        )
        targets.append(rf"pull/{pr}#discussion_r[1-9][0-9]*")
    return (
        re.fullmatch(
            rf"https://github\.com/{repository}/(?:{'|'.join(targets)})", value
        )
        is not None
    )


def test_url(value: Any, repository: str) -> bool:
    return value is None or (
        isinstance(value, str)
        and re.fullmatch(
            rf"https://github\.com/{re.escape(repository)}/actions/runs/[1-9][0-9]*(?:/job/[1-9][0-9]*)?",
            value,
        )
        is not None
    )


def validate_tests(tests: Any, row: dict[str, Any]) -> None:
    require(isinstance(tests, list) and len(tests) <= MAX_TESTS, "tests: invalid list")
    ids: set[str] = set()
    for test in tests:
        exact_keys(test, {"id", "result", "head_sha", "url"}, "test")
        require(safe_value(test["id"], TOKEN), "test: invalid id")
        require(test["id"] not in ids, "test: duplicate id")
        ids.add(test["id"])
        require(test["result"] in TEST_RESULTS, "test: invalid result")
        require(
            safe_value(test["head_sha"], SHA) and test["head_sha"] == row["head_sha"],
            "test: mismatched head",
        )
        require(test_url(test["url"], row["repository"]), "test: invalid run URL")


def validate_record(row: Any, *, handoff: bool = False) -> None:
    exact_keys(row, HANDOFF_FIELDS if handoff else ASSIGNMENT_FIELDS, "record")
    if handoff:
        require(row["schema"] == HANDOFF_SCHEMA, "handoff: unsupported schema")
    require(safe_value(row["task_id"], TOKEN), "record: invalid task id")
    require(row["provider"] in PROVIDERS, "record: invalid provider")
    require(safe_value(row["repository"], REPO), "record: invalid repository")
    require(
        all(v is None or target_number(v) for v in (row["issue"], row["pr"])),
        "record: invalid issue/PR",
    )
    require(
        row["issue"] is not None or row["pr"] is not None,
        "record: issue or PR required",
    )
    require(valid_branch(row["branch"]), "record: invalid or protected branch")
    require(row["status"] in STATUSES, "record: invalid status")
    require(row["handoff"] in HANDOFFS, "record: invalid handoff state")
    require(
        row["next_owner"] is None or row["next_owner"] in (*PROVIDERS, "maintainer"),
        "record: invalid next owner",
    )
    require(
        all(
            safe_value(row[k], SHA)
            or (row["status"] == "awaiting_owner" and row[k] is None)
            for k in ("head_sha", "base_sha")
        ),
        "record: exact head and base required",
    )
    path_list(row["changed_paths"], "changed paths", allow_directory=False)
    validate_tests(row["tests"], row)
    if row["status"] == "awaiting_owner":
        require(
            not row["changed_paths"] and not row["tests"],
            "unassigned task cannot report work",
        )
        require(row["handoff"] == "not_started", "unassigned handoff mismatch")
    if row["status"] == "assigned":
        require(row["handoff"] == "not_started", "assigned handoff mismatch")
    if row["status"] == "in_progress":
        require(row["handoff"] == "work_in_progress", "in-progress handoff mismatch")
    if row["status"] == "blocked":
        require(
            row["handoff"] in {"blocked_dependency", "blocked_tests", "needs_owner"},
            "blocked handoff mismatch",
        )
    if row["status"] in {"ready_for_review", "completed"}:
        require(
            bool(row["tests"]) and all(t["result"] == "passed" for t in row["tests"]),
            "review/completion requires reported passing tests",
        )
    if row["status"] == "ready_for_review":
        require(
            row["next_owner"] is not None and row["next_owner"] != row["provider"],
            "review requires independent next owner",
        )
        require(row["handoff"] == "review_requested", "review handoff mismatch")
    if row["status"] in {"released", "completed"}:
        require(row["handoff"] == row["status"], "terminal handoff mismatch")
    if handoff:
        return
    path_list(row["allowed_paths"], "allowed paths", allow_directory=True)
    require(
        all(
            any(contains_path(scope, path) for scope in row["allowed_paths"])
            for path in row["changed_paths"]
        ),
        "changed path outside owner scope",
    )
    if row["status"] != "awaiting_owner":
        require(bool(row["allowed_paths"]), "owner scope required")
        exact_keys(row["owner_review"], {"reviewer", "comment_url"}, "owner review")
        require(
            safe_value(row["owner_review"]["reviewer"], HANDLE),
            "owner review: invalid reviewer",
        )
        require(
            comment_url(row["owner_review"]["comment_url"], row),
            "owner review: invalid comment URL",
        )
    else:
        require(row["owner_review"] is None, "awaiting owner cannot carry approval")


def validate_ledger(ledger: Any) -> dict[str, Any]:
    exact_keys(ledger, {"schema", "assignments"}, "ledger")
    require(ledger["schema"] == SCHEMA, "ledger: unsupported schema")
    rows = ledger["assignments"]
    require(
        isinstance(rows, list) and len(rows) <= MAX_ASSIGNMENTS,
        "ledger: invalid assignment list",
    )
    active: list[dict[str, Any]] = []
    ids: set[tuple[str, str]] = set()
    for row in rows:
        validate_record(row)
        repo = row["repository"].lower()
        key = (repo, row["task_id"].lower())
        require(key not in ids, "ledger: duplicate task id")
        ids.add(key)
        if row["status"] not in ACTIVE:
            continue
        for other in active:
            if other["repository"].lower() != repo:
                continue
            require(
                other["branch"].lower() != row["branch"].lower(),
                "ledger: duplicate active branch",
            )
            require(
                not any(
                    row[k] is not None and row[k] == other[k] for k in ("issue", "pr")
                ),
                "ledger: duplicate active issue/PR",
            )
            require(
                not any(
                    overlaps(a, b)
                    for a in row["allowed_paths"]
                    for b in other["allowed_paths"]
                ),
                "ledger: overlapping active path scope",
            )
        active.append(row)
    return {
        "schema": SCHEMA,
        "mode": "offline_read_only",
        "authority": "owner_reviewed_records_not_independently_authenticated",
        "assignment_count": len(rows),
        "active_count": len(active),
        "status_counts": {
            status: sum(row["status"] == status for row in rows) for status in STATUSES
        },
        "provider_counts": {
            provider: sum(row["provider"] == provider for row in active)
            for provider in PROVIDERS
        },
        "assignments": rows,
        "live_github_verified": False,
        "execution_authorized": False,
    }


def validate_comment(comment: Any, ledger: Any) -> dict[str, Any]:
    """Parse only an exact fenced JSON handoff; never interpret comment prose."""
    report = validate_ledger(ledger)
    exact_keys(comment, {"comment_url", "body"}, "comment")
    body = comment["body"]
    require(isinstance(body, str), "comment: invalid body")
    try:
        require(len(body.encode("utf-8")) <= MAX_BYTES, "comment: invalid body")
    except UnicodeError as exc:
        raise CoordinationError("comment: invalid UTF-8") from exc
    match = re.fullmatch(r"```buddy-handoff\n([\s\S]+)\n```\n?", body)
    require(match is not None, "comment: exact buddy-handoff JSON block required")
    assert match is not None
    candidate = parse_json(match.group(1))
    validate_record(candidate, handoff=True)
    require(
        comment_url(comment["comment_url"], candidate), "comment: invalid target URL"
    )
    matching = [
        row
        for row in report["assignments"]
        if row["repository"].lower() == candidate["repository"].lower()
        and row["task_id"].lower() == candidate["task_id"].lower()
    ]
    require(len(matching) == 1, "comment: no owner-reviewed assignment")
    row = matching[0]
    require(row["status"] in ACTIVE, "comment: assignment not active")
    for key in (
        "repository",
        "task_id",
        "provider",
        "issue",
        "pr",
        "branch",
        "base_sha",
        "head_sha",
    ):
        require(candidate[key] == row[key], f"comment: mismatched {key}")
    require(
        all(
            any(contains_path(scope, path) for scope in row["allowed_paths"])
            for path in candidate["changed_paths"]
        ),
        "comment: changed path outside owner scope",
    )
    transitions = {
        "assigned": {"in_progress", "blocked", "released"},
        "in_progress": {"in_progress", "blocked", "ready_for_review", "released"},
        "blocked": {"blocked", "in_progress", "released"},
        "ready_for_review": {"ready_for_review", "blocked", "released"},
    }
    require(
        candidate["status"] in transitions[row["status"]],
        "comment: proposed status requires owner decision",
    )
    return {
        "schema": HANDOFF_SCHEMA,
        "status": "candidate_requires_owner_review",
        "comment_url": comment["comment_url"],
        "candidate": candidate,
        "ledger_changed": False,
        "execution_authorized": False,
        "live_github_verified": False,
    }


def public_summary(path: Path = DEFAULT_LEDGER) -> dict[str, Any]:
    """Aggregate only; never publish tasks, branches, identities or comments."""
    result: dict[str, Any] = {
        "schema": "dreamco.coding_agent_coordination_summary.v1",
        "coverage": "unavailable",
        "source": "local_owner_reviewed_ledger_only",
        "provider_activation": {provider: "unknown" for provider in PROVIDERS},
        "live_github_verified": False,
        "execution_authorized": False,
        "assignment_count": None,
        "active_count": None,
        "status_counts": None,
        "provider_counts": None,
    }
    try:
        ledger = validate_ledger(load_json(path))
    except CoordinationError:
        return result
    result["coverage"] = "local_ledger_valid"
    for key in ("assignment_count", "active_count", "status_counts", "provider_counts"):
        result[key] = ledger[key]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument(
        "--comment", type=Path, help="Local JSON export of one GitHub comment"
    )
    args = parser.parse_args(argv)
    try:
        ledger = load_json(args.ledger)
        result = (
            validate_ledger(ledger)
            if args.comment is None
            else validate_comment(load_json(args.comment), ledger)
        )
    except CoordinationError as exc:
        print(
            json.dumps(
                {"status": "invalid", "reason": str(exc), "execution_authorized": False}
            ),
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
