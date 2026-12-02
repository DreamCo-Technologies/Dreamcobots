"""Safe plan-only entry point for DreamCo Media Studio.

Real execution requires separately configured, local adapters and verified rights.
This script never creates biometric identities from random tensors and never auto-grants
consent. Without a production request it exits with usage guidance.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Sequence


def _load_director():
    path = Path(__file__).resolve().parent / "director.py"
    spec = importlib.util.spec_from_file_location("dreamco_media_control_plane", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("media_control_plane_unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", help="JSON shot-list request; see shot-list.example.json")
    parser.add_argument("--output", default="media-plan.json")
    args = parser.parse_args(argv)
    control = _load_director()
    request = control.load_request(args.request)
    plan = control.build_production_plan(request)
    output = control.write_plan(plan, args.output)
    print(json.dumps({"job_id": plan.job_id, "status": "planned_not_rendered",
                      "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
