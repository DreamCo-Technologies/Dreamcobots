"""Verify registered documentation test evidence against GitHub Actions run metadata."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OVERRIDES = ROOT / "config" / "documentation-status-overrides.json"
RUN_URL = re.compile(r"https://github\\.com/([^/]+)/([^/]+)/actions/runs/([0-9]+)$")


def verify_run_record(record: dict[str, Any], run: dict[str, Any], repository: str) -> None:
    url = record.get("workflow_run_url")
    match = RUN_URL.fullmatch(url) if isinstance(url, str) else None
    if not match or f"{match.group(1)}/{match.group(2)}" != repository:
        raise ValueError("documentation test evidence must reference a run in the canonical repository")
    if str(run.get("url", "")).rstrip("/") != url.rstrip("/"):
        raise ValueError("GitHub Actions run URL does not match the registered evidence")
    if run.get("headSha") != record.get("verified_commit"):
        raise ValueError("GitHub Actions run head SHA does not match verified_commit")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        raise ValueError("documentation test evidence requires a completed successful GitHub Actions run")


def verify_registered_evidence(repository: str, overrides: dict[str, Any]) -> int:
    records = [row for row in overrides.get("overrides", [])
               if isinstance(row, dict) and row.get("status") == "tested"]
    for record in records:
        url = record.get("workflow_run_url")
        match = RUN_URL.fullmatch(url) if isinstance(url, str) else None
        if not match or f"{match.group(1)}/{match.group(2)}" != repository:
            raise ValueError("invalid or non-canonical GitHub Actions run URL")
        result = subprocess.run(
            ["gh", "run", "view", match.group(3), "--repo", repository,
             "--json", "headSha,status,conclusion,url"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        verify_run_record(record, json.loads(result.stdout), repository)
    return len(records)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify every registered tested-document run.")
    parser.add_argument("--repository", default="DreamCo-Technologies/Dreamcobots")
    args = parser.parse_args(argv)
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    count = verify_registered_evidence(args.repository, overrides)
    print(f"Verified {count} successful GitHub Actions evidence records.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
