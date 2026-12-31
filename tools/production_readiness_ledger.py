"""Persist successful daily production-readiness scan summaries on a dedicated ledger branch."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

REQUIRED_FILES = (
    "file_inventory.jsonl",
    "coverage.json",
    "heuristic_signals.jsonl",
    "run_manifest.json",
    "scan_history.jsonl",
    "github-recovery-inventory.json",
    "recovery_queue.json",
    "branch_audit_state.json",
    "branch-cleanup-dry-run.txt",
)


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")  # noqa: TRY004
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_entry(
    artifact_dir: Path, repository: str, run_id: str, run_url: str = ""
) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("repository must be owner/name")
    if not isinstance(run_id, str) or not run_id.isdigit():
        raise ValueError("run_id must be a numeric GitHub Actions run ID")
    if artifact_dir.is_symlink() or not artifact_dir.is_dir():
        raise ValueError("artifact directory must be a real directory")

    missing = [name for name in REQUIRED_FILES if not (artifact_dir / name).is_file()]
    if missing:
        raise ValueError(
            "readiness artifact is incomplete; missing: " + ", ".join(missing)
        )

    manifest = _read_json(artifact_dir / "run_manifest.json")
    coverage = _read_json(artifact_dir / "coverage.json")
    github = _read_json(artifact_dir / "github-recovery-inventory.json")
    queue = _read_json(artifact_dir / "recovery_queue.json")
    branch_audit = _read_json(artifact_dir / "branch_audit_state.json")

    source_sha = manifest.get("source_sha")
    if not isinstance(source_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("run manifest must bind an exact source commit SHA")
    if (
        manifest.get("repository") != repository
        or github.get("repository") != repository
    ):
        raise ValueError("readiness artifacts belong to a different repository")
    if coverage.get("source_sha") != source_sha:
        raise ValueError("coverage and manifest source SHAs do not match")
    if (
        coverage.get("tracked_file_count") != manifest.get("tracked_file_count")
        or coverage.get("all_tracked_paths_accounted_for") is not True
        or manifest.get("all_tracked_paths_accounted_for") is not True
    ):
        raise ValueError("tracked-file coverage is incomplete or inconsistent")
    if (
        github.get("source_commit_sha") != source_sha
        or queue.get("source_commit_sha") != source_sha
        or queue.get("repository") != repository
    ):
        raise ValueError(
            "GitHub inventory and repair queue must bind the same repository and source commit SHA"
        )
    if (
        branch_audit.get("repository") != repository
        or branch_audit.get("schema_version") != "1.1"
    ):
        raise ValueError(
            "branch audit belongs to a different repository or unsupported schema"
        )
    if not isinstance(branch_audit.get("default_branch_sha"), str) or not re.fullmatch(
        r"[0-9a-f]{40}", branch_audit["default_branch_sha"]
    ):
        raise ValueError("branch audit must bind an exact default-branch SHA")
    source_head_sha = github.get("source_head_sha")
    source_tree_sha = github.get("source_tree_sha")
    if not isinstance(source_head_sha, str) or not re.fullmatch(
        r"[0-9a-f]{40}", source_head_sha
    ):
        raise ValueError("GitHub inventory must bind an exact source head SHA")
    if not isinstance(source_tree_sha, str) or not re.fullmatch(
        r"[0-9a-f]{40}", source_tree_sha
    ):
        raise ValueError("GitHub inventory must bind an exact source tree SHA")
    branch_count = branch_audit.get(
        "branch_count", len(branch_audit.get("branch_names", []))
    )
    pending_count = branch_audit.get("pending_count")
    if not isinstance(branch_count, int) or branch_count < 0:
        raise ValueError("branch audit branch_count must be a non-negative integer")
    if not isinstance(pending_count, int) or pending_count < 0:
        raise ValueError("branch audit pending_count must be a non-negative integer")
    if (
        not isinstance(manifest.get("tracked_file_count"), int)
        or manifest["tracked_file_count"] < 0
    ):
        raise ValueError("manifest tracked_file_count must be a non-negative integer")
    collection = github.get("collection")
    if not isinstance(collection, dict):
        message = "GitHub inventory omitted collection completeness metadata"
        raise ValueError(message)  # noqa: TRY004
    required_collections = (
        "branches",
        "open_pull_requests",
        "open_issues",
        "workflow_runs_in_window",
    )
    if any(
        not isinstance(collection.get(key), dict)
        or collection[key].get("complete") is not True
        for key in required_collections
    ):
        raise ValueError("GitHub recovery inventory is incomplete")
    if (
        not isinstance(queue.get("summary"), dict)
        or queue.get("safety", {}).get("mutations_performed") is not False
    ):
        raise ValueError(
            "recovery queue omitted its summary or read-only safety contract"
        )

    hashes = {name: _sha256(artifact_dir / name) for name in REQUIRED_FILES}
    return {
        "schema": "dreamco.production_readiness_history_entry.v1",
        "run_id": run_id,
        "run_url": run_url,
        "repository": repository,
        "generated_at": manifest.get("generated_at"),
        "source_sha": source_sha,
        "source_head_sha": source_head_sha,
        "source_tree_sha": source_tree_sha,
        "tracked_file_count": int(manifest.get("tracked_file_count", 0)),
        "all_tracked_paths_accounted_for": bool(
            manifest.get("all_tracked_paths_accounted_for")
        ),
        "heuristic_signal_count": int(coverage.get("heuristic_signal_count", 0)),
        "github_collection": collection,
        "github_open_pr_count": len(github.get("open_pull_requests", [])),
        "github_open_issue_count": len(github.get("open_issues", [])),
        "workflow_run_count": len(github.get("workflow_runs", [])),
        "recovery_queue_summary": queue["summary"],
        "branch_audit": {
            "default_branch": branch_audit.get("default_branch"),
            "default_branch_sha": branch_audit["default_branch_sha"],
            "branch_count": branch_count,
            "completed_full_cycle": branch_audit.get("completed_full_cycle") is True,
            "pending_count": branch_audit.get("pending_count"),
            "status_counts": branch_audit.get("status_counts", {}),
        },
        "artifact_sha256": hashes,
    }


def _atomic_write(path: Path, content: str) -> None:
    if path.is_symlink():
        raise ValueError(f"refusing symlink ledger file: {path.name}")
    temporary = path.with_name(path.name + ".tmp")
    if temporary.is_symlink():
        raise ValueError(f"refusing symlink temporary ledger file: {temporary.name}")
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
    os.replace(temporary, path)


def update_ledger(
    artifact_dir: Path,
    ledger_dir: Path,
    repository: str,
    run_id: str,
    run_url: str = "",
) -> dict[str, Any]:
    entry = build_entry(artifact_dir, repository, run_id, run_url)
    if ledger_dir.is_symlink():
        raise ValueError("refusing symlink ledger directory")
    ledger_dir.mkdir(parents=True, exist_ok=True)
    history_path = ledger_dir / "history.jsonl"
    entries: list[dict[str, Any]] = []
    if history_path.exists():
        if history_path.is_symlink():
            raise ValueError("refusing symlink ledger history")
        for line in history_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                if (
                    not isinstance(item, dict)
                    or item.get("schema")
                    != "dreamco.production_readiness_history_entry.v1"
                    or item.get("repository") != repository
                    or not isinstance(item.get("run_id"), str)
                    or not item["run_id"].isdigit()
                ):
                    raise ValueError(
                        "ledger history contains a malformed or cross-repository entry"
                    )
                entries.append(item)
    entries = [item for item in entries if item.get("run_id") != run_id]
    entries.append(entry)
    entries = entries[-3650:]
    index = {
        "schema": "dreamco.production_readiness_ledger_index.v1",
        "snapshot_count": len(entries),
        "latest_run_id": run_id,
        "latest_source_sha": entry["source_sha"],
        "latest_artifact_sha256": entry["artifact_sha256"],
    }
    _atomic_write(
        history_path,
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in entries),
    )
    _atomic_write(
        ledger_dir / "latest.json", json.dumps(entry, indent=2, sort_keys=True) + "\n"
    )
    _atomic_write(
        ledger_dir / "index.json", json.dumps(index, indent=2, sort_keys=True) + "\n"
    )
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", required=True, type=Path)
    parser.add_argument("--ledger-dir", required=True, type=Path)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-url", default="")
    args = parser.parse_args()
    try:
        result = update_ledger(
            args.artifact_dir,
            args.ledger_dir,
            args.repository,
            args.run_id,
            args.run_url,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(f"production readiness ledger update failed closed: {exc}")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
