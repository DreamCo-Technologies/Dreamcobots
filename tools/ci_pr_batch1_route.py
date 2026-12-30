"""Route batch-one CI checks using their original PR path scopes and exact commits.

No provider API, untrusted PR commands, or credentials are needed. Missing or
ambiguous revision evidence fails the routing job rather than marking checks pass.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "config/ci/pr-consolidation-batch1.json"
_SHA = re.compile(r"[0-9a-f]{40}")


def path_matches(pattern: str, path: str) -> bool:
    """GitHub's positive path patterns used by this batch; reject new syntax."""
    if not pattern or any(char in pattern for char in "!+?[]{}\\"):
        raise ValueError(f"unsupported batch-one path glob: {pattern!r}")
    if pattern.startswith("/") or ".." in pattern.split("/"):
        raise ValueError("invalid batch-one path glob")
    expression = ""
    index = 0
    while index < len(pattern):
        if pattern[index : index + 3] == "**/":
            expression += "(?:.*/)?"
            index += 3
        elif pattern[index : index + 2] == "**":
            expression += ".*"
            index += 2
        elif pattern[index] == "*":
            expression += "[^/]*"
            index += 1
        else:
            expression += re.escape(pattern[index])
            index += 1
    return re.fullmatch(expression, path, flags=re.DOTALL) is not None


def route(group: dict, paths: list[str], base_branch: str) -> dict[str, bool]:
    if not paths:
        raise ValueError("PR changed-path evidence is empty")
    infrastructure_changed = any(path in group["infrastructure"] for path in paths)
    selected = {}
    originals = {}
    for name, lane in group["lanes"].items():
        branch_matches = not lane["branches"] or base_branch in lane["branches"]
        matched = branch_matches and any(
            path_matches(pattern, path) for pattern in lane["paths"] for path in paths
        )
        originals[name] = matched
        selected[name] = branch_matches and (matched or infrastructure_changed)
    if "docs" in selected:
        # Privileged existing review-branch job must not be widened by migration-only validation.
        selected["docs_original"] = originals["docs"]
    if not any(selected.values()):
        raise ValueError(
            "triggered PR has no matching original scope; refusing silent success"
        )
    return selected


def changed_paths(base_sha: str, head_sha: str) -> list[str]:
    if not _SHA.fullmatch(base_sha) or not _SHA.fullmatch(head_sha):
        raise ValueError("exact PR base and head SHAs required")
    # The workflow checks out a full history. The PR path trigger uses a three-dot comparison.
    raw = subprocess.check_output(
        [
            "git",
            "diff",
            "--name-only",
            "--no-renames",
            "-z",
            f"{base_sha}...{head_sha}",
            "--",
        ],
        cwd=ROOT,
        timeout=120,
    )
    return [os.fsdecode(value) for value in raw.split(b"\0") if value]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--group", required=True, choices=("actions", "documentation", "fleet")
    )
    args = parser.parse_args()
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        raise ValueError("batch-one routing requires a pull-request event")
    event = json.loads(
        Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8")
    )
    pr = event["pull_request"]
    outputs = route(
        policy["groups"][args.group],
        changed_paths(pr["base"]["sha"], pr["head"]["sha"]),
        pr["base"]["ref"],
    )
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        stream.writelines(
            f"{name}={str(selected).lower()}\n" for name, selected in outputs.items()
        )
    print(json.dumps(outputs, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
