#!/usr/bin/env python3
"""Build ephemeral production evidence bound to the current commit and completed checks."""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "config/production-readiness-evidence-map.json"
SCHEMA = "dreamco.production_readiness_area_evidence.v1"
MAX_CHECK_PAGES = 10
MAX_RESPONSE_BYTES = 4 * 1024 * 1024


class CheckSnapshotError(RuntimeError):
    """A check snapshot was unavailable or incomplete; never certify from it."""


def build_manifest(
    evidence_map: dict[str, Any],
    sha: str,
    check_runs: list[dict[str, Any]],
    root: Path = ROOT,
) -> dict[str, Any]:
    """Resolve only existing files backed by successful checks on the exact SHA."""
    if evidence_map.get("schema") != "dreamco.production_readiness_evidence_map.v1":
        raise ValueError("unsupported production evidence map schema")

    areas: dict[str, Any] = {}
    for area_id, items in (evidence_map.get("areas") or {}).items():
        refs: list[dict[str, str]] = []
        errors: list[str] = []

        for item in items:
            relative = Path(str(item.get("path", "")))
            if not relative.parts or relative.is_absolute() or ".." in relative.parts:
                errors.append("unsafe or empty evidence path")
                continue

            artifact = (root / relative).resolve()
            try:
                artifact.relative_to(root.resolve())
            except ValueError:
                errors.append(f"evidence path escapes repository: {relative}")
                continue

            if not artifact.is_file():
                errors.append(f"evidence artifact missing: {relative.as_posix()}")
                continue

            allowed_names = set(item.get("check_names") or [])
            matching_check = next(
                (
                    run
                    for run in check_runs
                    if run.get("name") in allowed_names
                    and run.get("head_sha") == sha
                    and run.get("status") == "completed"
                    and run.get("conclusion") == "success"
                ),
                None,
            )
            if not matching_check:
                errors.append(
                    f"no successful exact-revision check for {relative.as_posix()} "
                    f"({sorted(allowed_names)})"
                )
                continue

            refs.append(
                {
                    "path": relative.as_posix(),
                    "sha": sha,
                    "check_id": str(matching_check["id"]),
                }
            )

        if items and len(refs) == len(items):
            status = "VERIFIED"
        elif refs:
            status = "PARTIAL"
        else:
            status = "UNVERIFIED"

        areas[area_id] = {
            "status": status,
            "evidence": refs,
            "resolution_errors": errors,
        }

    return {
        "schema": SCHEMA,
        "revision": sha,
        "areas": areas,
        "truth_boundary": (
            "Only existing repository artifacts linked to successful completed "
            "checks on this exact revision are included."
        ),
    }


def fetch_check_runs(repository: str, sha: str, token: str) -> list[dict[str, Any]]:
    """Fetch all check runs for one commit, including additional API pages."""
    results: list[dict[str, Any]] = []
    total = None
    seen = set()
    for page in range(1, MAX_CHECK_PAGES + 1):
        url = (
            f"https://api.github.com/repos/{repository}/commits/{sha}/check-runs"
            f"?filter=latest&per_page=100&page={page}"
        )
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "DreamCo-Production-Readiness-Evidence/1.0",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise CheckSnapshotError("response_too_large")
            payload = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # Do not retry an exhausted quota or disclose request headers/body.
            if exc.code == 429 or (
                exc.code == 403
                and (
                    (exc.headers or {}).get("X-RateLimit-Remaining") == "0"
                    or (exc.headers or {}).get("Retry-After") is not None
                )
            ):
                raise CheckSnapshotError("rate_limited") from None
            raise CheckSnapshotError(f"http_{exc.code}") from None
        except (OSError, ValueError) as exc:
            raise CheckSnapshotError("response_unavailable") from exc

        if not isinstance(payload, dict):
            raise CheckSnapshotError("invalid_payload")
        count = payload.get("total_count")
        batch = payload.get("check_runs")
        if (
            not isinstance(count, int)
            or isinstance(count, bool)
            or count < 0
            or not isinstance(batch, list)
            or len(batch) > 100
        ):
            raise CheckSnapshotError("invalid_payload")
        if total is None:
            total = count
        if total != count or total > MAX_CHECK_PAGES * 100:
            raise CheckSnapshotError("incomplete_snapshot")
        for run in batch:
            if (
                not isinstance(run, dict)
                or not isinstance(run.get("id"), int)
                or isinstance(run.get("id"), bool)
                or run["id"] <= 0
                or run["id"] in seen
                or run.get("head_sha") != sha
                or not isinstance(run.get("name"), str)
                or not isinstance(run.get("status"), str)
            ):
                raise CheckSnapshotError("invalid_check_identity")
            seen.add(run["id"])
        results.extend(batch)
        if len(results) == total:
            return results
        if len(results) > total or len(batch) < 100:
            raise CheckSnapshotError("incomplete_snapshot")

    raise CheckSnapshotError("incomplete_snapshot")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--wait-seconds", type=int, default=0)
    parser.add_argument("--poll-seconds", type=int, default=15)
    args = parser.parse_args()

    repository = os.getenv("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
    sha = os.getenv("GITHUB_SHA") or os.getenv("GITHUB_COMMIT")
    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if not sha or not token:
        parser.error("GITHUB_SHA and GITHUB_TOKEN (or GH_TOKEN) are required")

    evidence_map = json.loads(MAP.read_text(encoding="utf-8"))
    required_names = {
        name
        for items in evidence_map.get("areas", {}).values()
        for item in items
        for name in item.get("check_names", [])
    }

    deadline = time.monotonic() + max(args.wait_seconds, 0)
    check_runs: list[dict[str, Any]] = []
    snapshot_error = None
    while True:
        try:
            check_runs = fetch_check_runs(repository, sha, token)
        except CheckSnapshotError as exc:
            check_runs = []
            snapshot_error = str(exc)
            break
        present_names = {run.get("name") for run in check_runs}
        pending = [
            run
            for run in check_runs
            if run.get("name") in required_names and run.get("status") != "completed"
        ]
        missing_names = required_names - present_names

        if (not pending and not missing_names) or time.monotonic() >= deadline:
            break
        time.sleep(max(args.poll_seconds, 1))

    manifest = build_manifest(evidence_map, sha, check_runs)
    if snapshot_error:
        manifest["check_snapshot"] = {"status": "UNAVAILABLE", "reason": snapshot_error}
        for area in manifest["areas"].values():
            area["resolution_errors"].append(
                "complete exact-revision check snapshot unavailable"
            )
    else:
        manifest["check_snapshot"] = {"status": "COMPLETE"}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    summary = {
        area: {
            "status": item["status"],
            "evidence_count": len(item["evidence"]),
            "errors": item["resolution_errors"],
        }
        for area, item in manifest["areas"].items()
    }
    print(
        json.dumps(
            {
                "revision": sha,
                "check_snapshot": manifest["check_snapshot"],
                "areas": summary,
            },
            indent=2,
        )
    )
    return 2 if snapshot_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
