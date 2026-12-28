#!/usr/bin/env python3
"""Search Buddy's locally cached opportunities without network access."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from buddy.opportunities import (
    OpportunityCatalog,
    default_registry,
    validate_source_registry,
)  # isort: skip


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db",
        default=os.environ.get(
            "BUDDY_OPPORTUNITY_DB",
            str(Path.home() / ".local/share/buddy/opportunities.sqlite3"),
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("coverage")
    search = sub.add_parser("search")
    search.add_argument("--query", default="")
    search.add_argument("--state", default="")
    search.add_argument("--kind", action="append", default=[])
    args = parser.parse_args()
    if args.command == "coverage":
        registry = default_registry()
        print(
            json.dumps(
                {
                    "state_count": len(registry["state_coverage"]),
                    "errors": validate_source_registry(registry),
                    "status": registry["status"],
                },
                indent=2,
            )
        )
        return 0
    catalog = OpportunityCatalog(args.db)
    print(
        json.dumps(
            {
                "count": catalog.count(),
                "results": catalog.search(
                    query=args.query, state_code=args.state, kinds=args.kind
                ),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
