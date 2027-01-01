#!/usr/bin/env python3
"""Build a complete, conservative repository and Markdown status catalog.

The existing repository browser remains the full-file inventory. This catalog
adds a four-state workflow to every tracked Markdown file. A document is only
"tested" when an override cites a verified commit, a completed GitHub Actions
run, and existing test paths that have not changed since verification. Filenames
never count as test evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OVERRIDES = ROOT / "config" / "documentation-status-overrides.json"
OUTPUTS = (
    ROOT / "command-center" / "data" / "documentation-status.json",
    ROOT / "website" / "data" / "command-center" / "documentation-status.json",
)
STATUSES = ("plan", "needs_work", "tested", "needs_testing")
IGNORED = {
    ".git",
    ".pytest_cache",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".venv",
    "venv",
    ".next",
}
PLAN_PARTS = {"plans", "planning", "proposals", "roadmaps"}
PLAN_STEMS = ("plan", "roadmap", "proposal", "blueprint", "strategy")
WORK_PARTS = {
    "draft",
    "drafts",
    "wip",
    "todo",
    "backlog",
    "incomplete",
    "unverified",
    "needs-work",
    "needs_work",
}


def tracked_paths(root: Path = ROOT) -> list[str]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True
        )
        values = [
            value.decode("utf-8") for value in result.stdout.split(b"\0") if value
        ]
    except (
        FileNotFoundError,
        subprocess.CalledProcessError,
        UnicodeDecodeError,
    ) as exc:
        raise RuntimeError(
            "git ls-files is required for a complete tracked-file catalog"
        ) from exc
    return sorted(
        path for path in values if not any(part in IGNORED for part in Path(path).parts)
    )


def classify_path(path: str) -> tuple[str, str]:
    parts = [part.lower() for part in Path(path).parts]
    stem = Path(path).stem.lower()
    stem_tokens = {
        token for token in re.split(r"[^a-z0-9]+", Path(path).stem.lower()) if token
    }
    if any(part in PLAN_PARTS for part in parts[:-1]) or stem_tokens.intersection(
        PLAN_STEMS
    ):
        return (
            "plan",
            "path identifies a plan, proposal, roadmap, blueprint, or strategy; review classification",
        )
    if any(part in WORK_PARTS for part in parts) or any(
        token in stem
        for token in (
            "incomplete",
            "unverified",
            "needs-work",
            "needs_work",
            "wip",
            "todo",
            "draft",
        )
    ):
        return (
            "needs_work",
            "path identifies draft, backlog, TODO, WIP, incomplete, or unverified work; review classification",
        )
    return "needs_testing", "no verified test evidence is registered for this document"


def validate_override(
    path: str,
    record: dict[str, Any],
    all_paths: set[str],
    current_commit: str,
    changed_paths: set[str] | None = None,
) -> dict[str, Any]:
    if path not in all_paths or not path.lower().endswith(".md"):
        raise ValueError(
            f"documentation override must reference a tracked Markdown file: {path}"
        )
    status = record.get("status")
    if status not in STATUSES:
        raise ValueError(f"unsupported documentation status for {path}")
    result = {
        "status": status,
        "reason": str(record.get("reason", "owner-reviewed status override"))[:500],
        "basis": "owner_override",
    }
    if status == "tested":
        commit = record.get("verified_commit")
        run_url = record.get("workflow_run_url")
        test_paths = record.get("test_paths")
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError(
                f"tested status for {path} requires a 40-character verified commit SHA"
            )
        if not isinstance(run_url, str) or not re.fullmatch(
            r"https://github\.com/[^/]+/[^/]+/actions/runs/[0-9]+", run_url
        ):
            raise ValueError(
                f"tested status for {path} requires a GitHub Actions run URL"
            )
        if (
            not isinstance(test_paths, list)
            or not test_paths
            or any(item not in all_paths for item in test_paths)
        ):
            raise ValueError(
                f"tested status for {path} requires existing tracked test_paths"
            )
        if any(not item.startswith("tests/") for item in test_paths):
            raise ValueError(
                f"tested status for {path} may reference only tracked tests/ paths"
            )
        changed = changed_paths or set()
        if path in changed or any(item in changed for item in test_paths):
            raise ValueError(
                f"tested status for {path} is stale because its document or test path changed after verification"
            )
        result["verification"] = {
            "verified_commit": commit,
            "workflow_run_url": run_url,
            "test_paths": sorted(set(test_paths)),
        }
    return result


def build_catalog(
    paths: list[str],
    overrides: dict[str, Any],
    current_commit: str,
    changed_since_verification: dict[str, set[str]] | None = None,
) -> dict[str, Any]:
    all_paths = set(paths)
    raw_overrides = overrides.get("overrides", [])
    if not isinstance(raw_overrides, list):
        raise ValueError("documentation status overrides must be a list")
    override_map: dict[str, dict[str, Any]] = {}
    for item in raw_overrides:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("each documentation override must contain a path")
        if item["path"] in override_map:
            raise ValueError(f"duplicate documentation override: {item['path']}")
        override_map[item["path"]] = item

    markdown = [path for path in paths if path.lower().endswith(".md")]
    items = []
    for path in markdown:
        if path in override_map:
            verified_commit = str(override_map[path].get("verified_commit", ""))
            changed = (changed_since_verification or {}).get(verified_commit, set())
            classification = validate_override(
                path, override_map[path], all_paths, current_commit, changed
            )
        else:
            status, reason = classify_path(path)
            classification = {
                "status": status,
                "reason": reason,
                "basis": "conservative_path_rule",
            }
        items.append({"path": path, **classification})

    counts = Counter(item["status"] for item in items)
    total = len(items)
    status_summary = {
        status: {
            "count": counts.get(status, 0),
            "percent_tenths": (
                round(counts.get(status, 0) * 1000 / total) if total else 0
            ),
        }
        for status in STATUSES
    }
    top_level = Counter(
        path.split("/", 1)[0] if "/" in path else "(root)" for path in paths
    )
    tree_digest = hashlib.sha256("\n".join(paths).encode("utf-8")).hexdigest()
    return {
        "schema": "dreamco.command_center.documentation_status.v1",
        "scope": "All Git-tracked Markdown files; full repository path inventory remains in repository-browser.json.",
        "classification_policy": {
            "statuses": list(STATUSES),
            "tested_requires": [
                "verified commit SHA with unchanged document/test paths",
                "completed successful GitHub Actions run whose head SHA matches verified_commit",
                "existing tracked tests/ paths",
            ],
            "path_rules_are_triage_only": True,
            "file_presence_is_not_implementation_or_test_evidence": True,
            "unknown_or_unverified_documents_default_to": "needs_testing",
        },
        "summary": {
            "repository_file_count": len(paths),
            "markdown_file_count": total,
            "status_counts": status_summary,
            "classified_markdown_count": sum(counts.values()),
            "classification_coverage_percent_tenths": (
                round(sum(counts.values()) * 1000 / total) if total else 1000
            ),
            "verified_tested_documents": counts.get("tested", 0),
            "top_level_areas": len(top_level),
        },
        "repository_areas": [
            {"path": name, "file_count": count}
            for name, count in sorted(top_level.items())
        ],
        "items": items,
        "tree_paths_sha256": tree_digest,
        "privacy": {"file_contents_exposed": False, "secret_values_exposed": False},
    }


def canonical(payload: dict[str, Any]) -> str:
    # Compact on purpose: the website copy counts toward the public-site size limit.
    return (
        json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        + "\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate the repository Markdown status catalog."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail when either committed catalog is stale",
    )
    args = parser.parse_args(argv)
    paths = tracked_paths()
    if not OVERRIDES.is_file():
        raise FileNotFoundError(f"missing status override registry: {OVERRIDES}")
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    if (
        not isinstance(overrides, dict)
        or overrides.get("schema") != "dreamco.documentation_status_overrides.v1"
    ):
        raise ValueError("invalid documentation status override registry")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    changed_since_verification: dict[str, set[str]] = {}
    for item in overrides.get("overrides", []):
        if isinstance(item, dict) and item.get("status") == "tested":
            verified_commit = item.get("verified_commit")
            if not isinstance(verified_commit, str) or not re.fullmatch(
                r"[0-9a-f]{40}", verified_commit
            ):
                raise ValueError("tested status requires a valid verified_commit")
            ancestor = subprocess.run(
                ["git", "merge-base", "--is-ancestor", verified_commit, head],
                cwd=ROOT,
                check=False,
                capture_output=True,
            )
            if ancestor.returncode != 0:
                raise ValueError(
                    f"verified commit is not an ancestor of HEAD: {verified_commit}"
                )
            diff = subprocess.run(
                ["git", "diff", "--name-only", f"{verified_commit}..{head}"],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            changed_since_verification[verified_commit] = set(diff.stdout.splitlines())
    payload = canonical(
        build_catalog(paths, overrides, head, changed_since_verification)
    )
    stale = []
    for output in OUTPUTS:
        if args.check:
            if not output.is_file() or output.read_text(encoding="utf-8") != payload:
                stale.append(output.relative_to(ROOT).as_posix())
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(payload, encoding="utf-8")
    if stale:
        print(
            "Documentation catalog is stale or missing:",
            *stale,
            sep="\n- ",
            file=sys.stderr,
        )
        return 1
    print(
        f"Documentation catalog {'validated' if args.check else 'generated'}: {len(paths)} tracked files, "
        f"{len(payload and json.loads(payload)['items'])} Markdown files."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
