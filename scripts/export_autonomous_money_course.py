#!/usr/bin/env python3
"""Export the Autonomous Revenue Bootcamp catalog and SFT candidate JSONL.

The exporter deliberately marks all rows ineligible for training until the
canonical dataset rights review approves them. Exporting is not training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import importlib
import os
from pathlib import Path
import sys
import tempfile
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
AutonomousMoneyBootcampCourse = importlib.import_module(
    "buddy.bootcamp.autonomous_money_course"
).AutonomousMoneyBootcampCourse
DEFAULT_JSONL = ROOT / "data/bootcamp/candidates/autonomous_money_course.jsonl"
DEFAULT_CATALOG = ROOT / "data/bootcamp/autonomous_money_course_catalog.json"


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary_name = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, path)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def export_course(jsonl_path: Path = DEFAULT_JSONL, catalog_path: Path = DEFAULT_CATALOG) -> dict[str, Any]:
    course = AutonomousMoneyBootcampCourse()
    catalog = course.get_course_catalog()
    pairs = course.export_sft_training_pairs()
    if not pairs or any(row.get("training_eligible") is not False for row in pairs):
        raise ValueError("course export must remain blocked pending rights review")
    if len({row["sample_id"] for row in pairs}) != len(pairs):
        raise ValueError("duplicate sample_id in course export")

    serialized = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in pairs
    )
    catalog_text = json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    _atomic_write(catalog_path, catalog_text)
    _atomic_write(jsonl_path, serialized)

    return {
        "course_id": course.COURSE_ID,
        "modules_count": len(course.MODULES),
        "training_pairs_count": len(pairs),
        "teach_back_pairs_count": sum(row["item_id"].startswith("teach-back-") for row in pairs),
        "training_eligible": False,
        "training_eligibility_reason": "Rights and legal-topic review has not been recorded.",
        "jsonl_path": str(jsonl_path),
        "catalog_path": str(catalog_path),
        "jsonl_sha256": hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
        "catalog_sha256": hashlib.sha256(catalog_text.encode("utf-8")).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    args = parser.parse_args()
    print(json.dumps(export_course(args.jsonl, args.catalog), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
