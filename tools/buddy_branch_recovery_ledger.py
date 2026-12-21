#!/usr/bin/env python3
"""Create a durable, machine-readable Buddy branch inventory history snapshot."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

def build_history_entry(snapshot: dict[str, Any], run_id: str, snapshot_bytes: bytes) -> dict[str, Any]:
    if snapshot.get("schema") != "dreamco.buddy.branch_recovery_inventory.v1":
        raise ValueError("unsupported branch inventory schema")
    if not isinstance(snapshot.get("main_sha"), str) or len(snapshot["main_sha"]) != 40:
        raise ValueError("snapshot must include an exact main commit SHA")
    return {
        "run_id": str(run_id),
        "generated_at": snapshot.get("generated_at"),
        "repository": snapshot.get("repository"),
        "main_branch": snapshot.get("main_branch"),
        "main_sha": snapshot["main_sha"],
        "branch_count": int(snapshot.get("branch_count", 0)),
        "status_counts": snapshot.get("status_counts", {}),
        "open_pr_count": int(snapshot.get("open_pr_count", 0)),
        "branches_with_open_pr": int(snapshot.get("branches_with_open_pr", 0)),
        "duplicate_head_groups": len(snapshot.get("duplicate_head_groups", [])),
        "recovery_queue_count": int(snapshot.get("recovery_queue_count", 0)),
        "snapshot_sha256": hashlib.sha256(snapshot_bytes).hexdigest(),
    }

def update_ledger(snapshot_path: Path, ledger_dir: Path, run_id: str) -> dict[str, Any]:
    raw = snapshot_path.read_bytes()
    snapshot = json.loads(raw)
    entry = build_history_entry(snapshot, run_id, raw)
    ledger_dir.mkdir(parents=True, exist_ok=True)
    history_path = ledger_dir / "history.jsonl"
    entries = []
    if history_path.exists():
        for line in history_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append(json.loads(line))
    entries = [row for row in entries if row.get("run_id") != str(run_id)]
    entries.append(entry)
    entries = entries[-3650:]
    (ledger_dir / "latest.json").write_text(
        json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    history_path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in entries),
        encoding="utf-8",
    )
    index = {
        "schema": "dreamco.buddy.branch_recovery_ledger_index.v1",
        "snapshot_count": len(entries),
        "latest_run_id": str(run_id),
        "latest_main_sha": entry["main_sha"],
        "latest_snapshot_sha256": entry["snapshot_sha256"],
    }
    (ledger_dir / "index.json").write_text(
        json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return index

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--ledger-dir", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    print(json.dumps(update_ledger(args.snapshot, args.ledger_dir, args.run_id), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
