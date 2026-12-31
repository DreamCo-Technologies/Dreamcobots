#!/usr/bin/env python3
"""Heavy, evidence-first repository and Actions inventory for Run Everything Now."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}
SOURCE_SUFFIXES = {
    ".py",
    ".pyi",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".rs",
    ".swift",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".html",
    ".css",
}
TEST_HINTS = ("test", "spec", "e2e", "benchmark")


def git(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def inventory(root: Path) -> dict:
    files = []
    extensions = Counter()
    source_count = 0
    test_candidates = []
    unreadable = []
    total_bytes = 0
    for directory, dirs, names in os.walk(root):
        dirs[:] = sorted(
            d
            for d in dirs
            if d not in SKIP_DIRS and (not d.startswith(".") or d == ".github")
        )
        for name in sorted(names):
            path = Path(directory) / name
            try:
                stat = path.stat()
                relative = path.relative_to(root).as_posix()
                suffix = path.suffix.lower() or "[no-extension]"
                extensions[suffix] += 1
                total_bytes += stat.st_size
                is_source = suffix in SOURCE_SUFFIXES
                source_count += int(is_source)
                if is_source and any(
                    hint in name.lower() or hint in relative.lower().split("/")
                    for hint in TEST_HINTS
                ):
                    test_candidates.append(relative)
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                files.append(
                    {
                        "path": relative,
                        "bytes": stat.st_size,
                        "sha256": digest.hexdigest(),
                    }
                )
            except (OSError, PermissionError) as exc:
                unreadable.append(
                    {"path": str(path.relative_to(root)), "reason": type(exc).__name__}
                )
    return {
        "file_count": len(files),
        "source_file_count": source_count,
        "total_bytes": total_bytes,
        "extension_counts": dict(sorted(extensions.items())),
        "test_candidate_count": len(test_candidates),
        "test_candidates": test_candidates,
        "unreadable_count": len(unreadable),
        "unreadable": unreadable,
        "inventory_sha256": hashlib.sha256(
            json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
    }


def classify_workflow(name: str, path: str) -> str:
    value = (name + " " + path).lower()
    groups = {
        "security_and_supply_chain": (
            "security",
            "secret",
            "dependabot",
            "codeql",
            "supply",
            "license",
            "sbom",
        ),
        "testing_and_verification": (
            "test",
            "verify",
            "verification",
            "e2e",
            "smoke",
            "quality",
            "matrix",
            "benchmark",
        ),
        "training_and_model_evaluation": (
            "train",
            "model",
            "distill",
            "learning",
            "bootcamp",
            "curriculum",
            "masterbot",
        ),
        "release_and_deployment": (
            "deploy",
            "release",
            "publish",
            "pages",
            "package",
            "production",
        ),
        "observability_and_recovery": (
            "health",
            "monitor",
            "watch",
            "failure",
            "incident",
            "recovery",
            "repair",
            "audit",
        ),
        "data_and_curriculum": (
            "data",
            "dataset",
            "onet",
            "catalog",
            "course",
            "lesson",
        ),
        "maintenance_and_automation": (
            "sync",
            "cleanup",
            "stale",
            "automation",
            "schedule",
            "refresh",
        ),
        "pull_request_and_ci": ("pull", "pr-", "ci", "build", "lint", "typecheck"),
    }
    for group, keywords in groups.items():
        if any(word in value for word in keywords):
            return group
    return "specialized_or_unclassified"


def workflow_inventory(root: Path) -> dict:
    directory = root / ".github" / "workflows"
    rows = []
    if directory.is_dir():
        for path in sorted(directory.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".yml", ".yaml"}:
                continue
            raw = path.read_text(encoding="utf-8", errors="replace")
            rows.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "sha256": hashlib.sha256(raw.encode()).hexdigest(),
                    "system_group": classify_workflow(
                        path.stem, path.relative_to(root).as_posix()
                    ),
                    "lines": len(raw.splitlines()),
                    "name": next(
                        (
                            line.split(":", 1)[1].strip().strip("'\\\"")
                            for line in raw.splitlines()
                            if line.startswith("name:")
                        ),
                        path.stem,
                    ),
                    "has_schedule": "schedule:" in raw,
                    "has_workflow_dispatch": "workflow_dispatch:" in raw,
                    "has_pull_request": "pull_request:" in raw
                    or "pull_request_target:" in raw,
                    "has_concurrency": "concurrency:" in raw,
                    "has_timeout": "timeout-minutes:" in raw,
                    "has_artifact_upload": "upload-artifact" in raw,
                }
            )
    names = Counter(row["name"] for row in rows)
    return {
        "workflow_count": len(rows),
        "duplicate_name_groups": {
            name: count for name, count in sorted(names.items()) if count > 1
        },
        "without_concurrency": [
            row["path"] for row in rows if not row["has_concurrency"]
        ],
        "without_timeout": [row["path"] for row in rows if not row["has_timeout"]],
        "without_artifact_upload": [
            row["path"] for row in rows if not row["has_artifact_upload"]
        ],
        "system_groups": {
            group: sum(1 for row in rows if row["system_group"] == group)
            for group in sorted({row["system_group"] for row in rows})
        },
        "workflows": rows,
        "consolidation_policy": "Inventory and classify before changing triggers or disabling workflows; preserve branch protection, required checks, schedules, secrets, permissions, and unique release duties.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "artifacts" / "run-all" / "control-plane-audit.json",
    )
    args = parser.parse_args()
    report = {
        "schema": "dreamco.control_plane_audit.v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "commit_sha": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current"),
        "repository": inventory(ROOT),
        "github_actions": workflow_inventory(ROOT),
        "truth_boundary": "Static inventory and policy findings only. This report does not claim runtime tests, sandbox execution, deployment health, model mastery, or production readiness.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "report": str(args.output.relative_to(ROOT)),
                "commit_sha": report["commit_sha"],
                "file_count": report["repository"]["file_count"],
                "source_file_count": report["repository"]["source_file_count"],
                "workflow_count": report["github_actions"]["workflow_count"],
                "duplicate_workflow_name_groups": len(
                    report["github_actions"]["duplicate_name_groups"]
                ),
                "without_concurrency": len(
                    report["github_actions"]["without_concurrency"]
                ),
                "without_timeout": len(report["github_actions"]["without_timeout"]),
                "truth_boundary": report["truth_boundary"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
