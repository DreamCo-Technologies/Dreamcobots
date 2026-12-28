#!/usr/bin/env python3
"""Validate a dataset provenance manifest before submitting it to the training gate."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.source_rights_gate import evaluate


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    payload = json.loads(args.manifest.read_text(encoding="utf-8"))
    result = evaluate(payload)
    print(json.dumps(result, indent=2))
    return 0 if result["eligible_for_training_gate"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
