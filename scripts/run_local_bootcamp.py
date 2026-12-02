#!/usr/bin/env python3
"""Build the self-contained local Bootcamp readiness plan without network access."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from buddy.bootcamp.local_first_orchestrator import write_readiness_plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--out",
        default="local_bootcamp_artifacts/local_bootcamp_readiness.json",
        help="Repository-relative readiness artifact path",
    )
    parser.add_argument(
        "--authorization-config",
        default="config/local-bootcamp-authorizations.json",
        help="Local, uncommitted lane-specific authorization configuration",
    )
    args = parser.parse_args(argv)
    plan = write_readiness_plan(
        args.root,
        output_path=args.out,
        authorization_config=args.authorization_config,
    )
    print(json.dumps({
        "schema": plan["schema"],
        "execution_mode": plan["execution_mode"],
        "division_count": plan["division_count"],
        "ready_for_foundry_preflight": plan["ready_for_foundry_preflight"],
        "blocked_divisions": plan["blocked_divisions"],
        "training_started": False,
        "output_path": plan["output_path"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
