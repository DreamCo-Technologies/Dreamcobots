#!/usr/bin/env python3
"""Decide whether a completed 256-shard workflow needs a bounded continuation."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any

def decide(artifact_root: Path, depth: int | None = None, max_depth: int = 5) -> dict[str, Any]:
    reports = list(artifact_root.rglob("report.json")) if artifact_root.exists() else []
    slots, timeout_slots, failed_slots, depths = set(), [], [], []
    for path in reports:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            slot = int(report["slot"])
            slots.add(slot)
            if report.get("pending_work") is True and report.get("timed_out_or_budget_exhausted") is True:
                timeout_slots.append(slot)
            elif report.get("pending_work") is True:
                failed_slots.append(slot)
            depths.append(int(report.get("continuation_depth", 0)))
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            continue
    current_depth = max(depths, default=0) if depth is None else depth
    missing_slots = sorted(set(range(256)) - slots)
    timeout_slots = sorted(set(timeout_slots))
    failed_slots = sorted(set(failed_slots))
    needs_resume = bool(timeout_slots or missing_slots)
    should_continue = needs_resume and current_depth < max_depth
    if not needs_resume and not failed_slots:
        reason = "all 256 shard reports are present and all test phases passed"
    elif current_depth >= max_depth and needs_resume:
        reason = "continuation limit reached; unfinished shards require human diagnosis"
    elif needs_resume:
        reason = "time-budget-exhausted or missing shards will resume from saved checkpoints"
    else:
        reason = "tests failed after in-run retries; stop automatic reruns and diagnose or repair before a fresh pass"
    return {"schema": "dreamco.resumable_test_continuation.v1",
            "should_continue": should_continue, "current_depth": current_depth,
            "next_depth": current_depth + 1, "max_depth": max_depth,
            "reports_found": len(reports), "reported_slots": len(slots),
            "timeout_slots": timeout_slots, "failed_slots": failed_slots,
            "missing_slots": missing_slots, "reason": reason}

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--depth", type=int)
    parser.add_argument("--max-depth", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    result = decide(args.artifact_root, args.depth, args.max_depth)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.github_output:
        with args.github_output.open("a", encoding="utf-8") as stream:
            stream.write(f"continue={str(result['should_continue']).lower()}\n")
            stream.write(f"next_depth={result['next_depth']}\n")
    print(json.dumps(result, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
