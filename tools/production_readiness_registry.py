"""Inventory every Git-tracked file without inventing readiness claims.

Outputs JSONL file records, coverage counts, heuristic review signals, and a
run manifest. Heuristic signals are triage hints only; they never change status.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import stat as stat_module
import subprocess
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

STATUSES = {
    "TESTED",
    "READY_FOR_TESTING",
    "INCOMPLETE",
    "FAILING",
    "BLOCKED_EXTERNAL",
    "BLOCKED_OWNER_DECISION",
    "SUPERSEDED",
    "UNASSESSED",
}
TEXT_SUFFIXES = {
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".md",
    ".rst",
    ".txt",
    ".html",
    ".css",
    ".scss",
    ".sh",
    ".bash",
    ".sql",
    ".tf",
    ".xml",
    ".properties",
    ".env.example",
}
SIGNAL_PATTERNS = {
    "todo": re.compile(r"\bTODO\b", re.IGNORECASE),
    "fixme": re.compile(r"\bFIXME\b", re.IGNORECASE),
    "xxx": re.compile(r"\bXXX\b"),
    "not_implemented": re.compile(r"NotImplementedError|NotImplemented"),
    "placeholder": re.compile(r"\bplaceholder\b", re.IGNORECASE),
}
MAX_TEXT_BYTES = 2_000_000


def run_git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        text=True,
        capture_output=True,
    )
    return proc.stdout.strip()


def classify_path(path: str) -> tuple[str, str]:
    p = path.replace("\\", "/").lower()
    name = p.rsplit("/", 1)[-1]
    if p.startswith((".github/workflows/", ".circleci/", ".buildkite/")):
        return "ci_release", "workflow"
    if p.startswith(("tests/", "test/", "__tests__/", "spec/")) or "/tests/" in p:
        return "quality", "test"
    if any(x in p for x in ("model", "foundry", "training", "checkpoint", "tokenizer")):
        return "model_fleet", "model_or_training"
    if any(
        x in p
        for x in (
            "auth",
            "security",
            "consent",
            "privacy",
            "secret",
            "permission",
            "rls",
        )
    ):
        return "security_privacy", "security_or_privacy"
    if any(
        x in p
        for x in ("integration", "provider", "oauth", "webhook", "adapter", "connector")
    ):
        return "integrations", "integration"
    if p.startswith(("docs/", "documentation/")) or name.endswith((".md", ".rst")):
        return "requirements_docs", "documentation"
    if p.startswith(("config/", "schemas/", "migrations/")):
        return "configuration_data", "configuration_or_schema"
    if p.startswith(("infra/", "deploy/", "deployment/", "terraform/")):
        return "infrastructure_ops", "infrastructure"
    if p.startswith(("scripts/", "script/", "tools/")):
        return "engineering_tooling", "tooling"
    if p.startswith(
        ("web/", "website/", "frontend/", "client/", "src/")
    ) or name.endswith((".html", ".tsx", ".jsx", ".css")):
        return "product_ui", "user_interface_or_source"
    if p.startswith(("server/", "api/", "backend/", "services/", "workers/")):
        return "backend_runtime", "backend_or_runtime"
    if any(
        x in p for x in ("dataset", "curriculum", "knowledge", "embedding", "retrieval")
    ):
        return "data_knowledge", "data_or_knowledge"
    if any(x in p for x in ("license", "copyright", "attribution", "notice")):
        return "legal_rights", "legal_or_rights"
    if name in {
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "requirements.txt",
        "pyproject.toml",
        "poetry.lock",
    }:
        return "dependencies_supply_chain", "dependency_manifest"
    return "repository_other", "other"


def tracked_paths(root: Path) -> list[str]:
    output = run_git(root, "ls-files", "-z")
    return sorted(x for x in output.split("\0") if x)


def inspect_signals(root: Path, relpath: str) -> tuple[list[dict], str]:
    root = root.resolve()
    path = root / relpath
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return [], "NOT_TEXT"
    try:
        if path.is_symlink():
            return [], "SKIPPED_SYMLINK"
        resolved = path.resolve(strict=True)
        if resolved != root and root not in resolved.parents:
            return [], "SKIPPED_OUTSIDE_ROOT"
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as handle:
            metadata = os.fstat(handle.fileno())
            if not stat_module.S_ISREG(metadata.st_mode):
                return [], "SKIPPED_NON_REGULAR_FILE"
            if metadata.st_size > MAX_TEXT_BYTES:
                return [], "SKIPPED_TOO_LARGE"
            raw = handle.read(MAX_TEXT_BYTES + 1)
            if len(raw) > MAX_TEXT_BYTES:
                return [], "SKIPPED_TOO_LARGE"
            text = raw.decode("utf-8", errors="replace")
    except FileNotFoundError:
        return [], "SKIPPED_MISSING"
    except OSError:
        return [], "SKIPPED_READ_ERROR"
    found = []
    for line_no, line in enumerate(text.splitlines(), 1):
        for signal, pattern in SIGNAL_PATTERNS.items():
            if pattern.search(line):
                found.append(
                    {
                        "path": relpath,
                        "line": line_no,
                        "signal": signal,
                        "review_required": True,
                        "classification": "HEURISTIC_ONLY",
                    }
                )
    return found, "SCANNED"


def build_inventory(
    root: Path, paths: Iterable[str], source_sha: str, branch: str
) -> tuple[list[dict], list[dict]]:
    records, signals = [], []
    for relpath in paths:
        subsystem, artifact_type = classify_path(relpath)
        record = {
            "path": relpath,
            "subsystem": subsystem,
            "artifact_type": artifact_type,
            "status": "UNASSESSED",
            "production_status": "NOT_READY",
            "source_sha": source_sha,
            "branch": branch,
            "evidence": [],
            "review_required": True,
            "note": "Tracked-file presence is not proof of implementation completeness or runtime behavior.",
        }
        file_signals, scan_status = inspect_signals(root, relpath)
        record["heuristic_scan_status"] = scan_status
        records.append(record)
        signals.extend(file_signals)
    return records, signals


def _atomic_write_text(path: Path, content: str) -> None:
    if path.is_symlink():
        raise ValueError(f"refusing symlink output file: {path}")
    temporary = path.with_name(path.name + ".tmp")
    if temporary.is_symlink():
        raise ValueError(f"refusing symlink temporary output file: {temporary}")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(temporary, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    os.replace(temporary, path)


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    content = "".join(
        json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows
    )
    _atomic_write_text(path, content)


def run_scan(root: Path, output_dir: Path) -> dict:
    root = root.resolve()
    requested_output = output_dir if output_dir.is_absolute() else root / output_dir
    if requested_output.is_symlink():
        raise ValueError("refusing symlink output directory")
    output_dir = requested_output.resolve(strict=False)
    if output_dir != root and root not in output_dir.parents:
        raise ValueError("output directory must remain inside the repository root")
    output_dir.mkdir(parents=True, exist_ok=True)
    source_sha = run_git(root, "rev-parse", "HEAD")
    branch = run_git(root, "branch", "--show-current") or "DETACHED"
    paths = tracked_paths(root)
    records, signals = build_inventory(root, paths, source_sha, branch)

    by_subsystem = defaultdict(Counter)
    by_type = Counter()
    for item in records:
        by_subsystem[item["subsystem"]][item["status"]] += 1
        by_type[item["artifact_type"]] += 1

    now = dt.datetime.now(dt.timezone.utc).isoformat()
    inventory_path = output_dir / "file_inventory.jsonl"
    signals_path = output_dir / "heuristic_signals.jsonl"
    write_jsonl(inventory_path, records)
    write_jsonl(signals_path, signals)

    coverage = {
        "schema_version": "1.0.0",
        "generated_at": now,
        "source_sha": source_sha,
        "branch": branch,
        "tracked_file_count": len(records),
        "unique_path_count": len({x["path"] for x in records}),
        "all_tracked_paths_accounted_for": len(records)
        == len(paths)
        == len({x["path"] for x in records}),
        "status_counts": dict(Counter(x["status"] for x in records)),
        "artifact_type_counts": dict(sorted(by_type.items())),
        "subsystem_counts": {
            key: dict(value) for key, value in sorted(by_subsystem.items())
        },
        "heuristic_signal_count": len(signals),
        "heuristic_policy": "Signals are review leads only; no signal automatically changes readiness status.",
    }
    _atomic_write_text(
        output_dir / "coverage.json",
        json.dumps(coverage, indent=2, sort_keys=True) + "\n",
    )

    manifest = {
        "schema_version": "1.0.0",
        "generated_at": now,
        "repository": "DreamCo-Technologies/Dreamcobots",
        "branch": branch,
        "source_sha": source_sha,
        "command": "python3 tools/production_readiness_registry.py --repo-root . --output-dir artifacts/production-readiness",
        "tracked_file_count": len(records),
        "all_tracked_paths_accounted_for": coverage["all_tracked_paths_accounted_for"],
        "outputs": [
            "file_inventory.jsonl",
            "coverage.json",
            "heuristic_signals.jsonl",
            "run_manifest.json",
            "scan_history.jsonl",
        ],
        "completeness": {
            "tracked_file_inventory_complete": True,
            "branches_complete": False,
            "pull_requests_complete": False,
            "issues_complete": False,
            "workflow_runs_complete": False,
            "limitations": [
                "This command inventories the current Git checkout only.",
                "Branch, PR, issue, workflow, integration, and production evidence require separate authenticated collectors.",
                "File classification and marker matches are heuristics and do not establish completeness.",
            ],
        },
    }
    _atomic_write_text(
        output_dir / "run_manifest.json",
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
    )
    history_path = output_dir / "scan_history.jsonl"
    if history_path.is_symlink():
        raise ValueError("refusing symlink scan history")
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(history_path, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        metadata = os.fstat(handle.fileno())
        if not stat_module.S_ISREG(metadata.st_mode):
            raise ValueError("scan history must be a regular file")
        handle.write(
            json.dumps(
                {
                    "generated_at": now,
                    "source_sha": source_sha,
                    "branch": branch,
                    "tracked_file_count": len(records),
                    "heuristic_signal_count": len(signals),
                    "all_tracked_paths_accounted_for": coverage[
                        "all_tracked_paths_accounted_for"
                    ],
                },
                sort_keys=True,
            )
            + "\n"
        )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--output-dir", default="artifacts/production-readiness")
    args = parser.parse_args()
    try:
        manifest = run_scan(Path(args.repo_root), Path(args.output_dir))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(f"registry scan failed: {exc}")
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0 if manifest["all_tracked_paths_accounted_for"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
