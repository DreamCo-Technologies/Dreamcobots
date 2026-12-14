#!/usr/bin/env python3
"""Collect and verify signed receipts from already-produced domain artifacts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evidence.ledger.four_domain_gate import (
    EvidenceGateError, FourDomainEvidenceGate, REQUIRED_ARTIFACTS, REQUIRED_DOMAINS,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", choices=(*REQUIRED_DOMAINS, "all"), default="all")
    parser.add_argument("--artifacts-dir", default="evidence/artifacts")
    parser.add_argument("--ledger-dir", default="evidence/ledger")
    parser.add_argument("--commit-sha", required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    artifacts_dir = Path(args.artifacts_dir)
    gate = FourDomainEvidenceGate(
        ledger_dir=args.ledger_dir,
        artifacts_dir=artifacts_dir,
    )
    domains = REQUIRED_DOMAINS if args.domain == "all" else (args.domain,)
    try:
        for domain in domains:
            artifact_paths = {
                name: artifacts_dir / name for name in REQUIRED_ARTIFACTS[domain]
            }
            gate.record_receipt(domain, args.commit_sha, artifact_paths)
        if args.verify:
            result = gate.assert_production_ready(args.commit_sha)
            print(json.dumps(result, sort_keys=True, indent=2))
        else:
            print(json.dumps({"recorded_domains": list(domains), "commit_sha": args.commit_sha}))
        return 0
    except (EvidenceGateError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"EVIDENCE GATE BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
