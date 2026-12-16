#!/usr/bin/env python3
"""Evaluate Buddy's five-prerequisite training gate without starting a training job."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from buddy.training.training_gate import TrainingReadinessGate, trusted_key_fingerprints_from_env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-id", required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--source-commit-sha", required=True)
    parser.add_argument("--estimated-cost-usd", type=float, required=True)
    parser.add_argument("--estimated-gpu-hours", type=float, required=True)
    parser.add_argument("--workspace-root", type=Path, default=Path("."))
    args = parser.parse_args()

    result = TrainingReadinessGate(
        args.workspace_root,
        trusted_key_sha256=trusted_key_fingerprints_from_env(),
    ).evaluate(
        args.target_id,
        args.config,
        source_commit_sha=args.source_commit_sha,
        estimated_cost_usd=args.estimated_cost_usd,
        estimated_gpu_hours=args.estimated_gpu_hours,
    )
    print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    return 0 if result.unlocked else 1


if __name__ == "__main__":
    raise SystemExit(main())
