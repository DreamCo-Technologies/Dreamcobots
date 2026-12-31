"""Verify or import an explicitly selected public synthetic receipt offline.

Examples:
  python tools/buddy_donated_compute_receipts.py verify ~/Downloads/receipt.json
  python tools/buddy_donated_compute_receipts.py import ~/Downloads/receipt.json --db ~/buddy-evidence.sqlite3

Neither command runs donated code, accepts repository credentials, publishes
data, trains a model or certifies actual donor device/time. The evidence DB is
an owner-selected local file outside a Git checkout.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from buddy.donated_compute import (
    ReceiptError,
    import_document,
    read_document,
    verification_report,
    verify_document,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    verify = subparsers.add_parser("verify", help="Recompute output; write no database")
    verify.add_argument("receipt_file", type=Path)
    importer = subparsers.add_parser(
        "import", help="Recompute and import into owner-selected local evidence DB"
    )
    importer.add_argument("receipt_file", type=Path)
    importer.add_argument("--db", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        document = read_document(args.receipt_file)
        if args.command == "verify":
            report = verification_report(verify_document(document))
        else:
            if (
                args.receipt_file.expanduser().resolve()
                == args.db.expanduser().resolve()
            ):
                raise ReceiptError("receipt_and_evidence_db_must_differ")
            report = import_document(document, args.db)
    except ReceiptError as exc:
        print(
            json.dumps({"verification_status": "REJECTED", "error": str(exc)}),
            file=sys.stderr,
        )
        return 2
    except (OSError, sqlite3.Error):
        print(
            json.dumps(
                {
                    "verification_status": "NOT_IMPORTED",
                    "error": "evidence_storage_error",
                }
            ),
            file=sys.stderr,
        )
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
