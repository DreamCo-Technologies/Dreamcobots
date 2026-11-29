#!/usr/bin/env python3
"""Import an authorized O*NET Task Statements CSV into reviewable DreamCo indexes.

The importer preserves O*NET provenance and attribution. It does not assign
DreamCo lanes or execution tiers, authorize model-weight training, or claim
course completion. The Buddy-compatible index is marked complete only when
the observed row count matches the expected count for the pinned release.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = (
    "O*NET-SOC Code",
    "Title",
    "Task ID",
    "Task",
    "Task Type",
    "Date",
    "Domain Source",
)
SOURCE_URL = "https://www.onetcenter.org/database.html"
TASK_CSV_URL = "https://www.onetcenter.org/dl_files/database/db_31_0_csv/task_statements.csv"
LICENSE_URL = "https://www.onetcenter.org/license_db.html"
ATTRIBUTION = (
    "This record includes information from the O*NET {version} Database by "
    "the U.S. Department of Labor, Employment and Training Administration "
    "(USDOL/ETA). Used under the CC BY 4.0 license. O*NET® is a trademark "
    "of USDOL/ETA. DreamCo has normalized the record for internal task mapping; "
    "USDOL/ETA has not approved, endorsed, or tested DreamCo's modifications."
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def import_tasks(
    input_path: Path,
    output_path: Path,
    version: str = "31.0",
    index_output: Path | None = None,
    expected_count: int = 18838,
) -> dict[str, Any]:
    if not version.strip():
        raise ValueError("O*NET database version must be specified")
    if expected_count < 1:
        raise ValueError("expected_count must be positive")
    index_path = index_output or Path("data/onet/onet-task-index.json")
    resolved_input = input_path.resolve()
    if resolved_input == output_path.resolve() or resolved_input == index_path.resolve():
        raise ValueError("source CSV cannot be overwritten by an output path")

    source_hash = sha256_file(input_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    seen: set[tuple[str, str]] = set()
    index_tasks: list[dict[str, Any]] = []
    imported = 0
    skipped = 0

    if output_path.resolve() == index_path.resolve():
        raise ValueError("JSONL candidates and Buddy index must use different output paths")
    temp_output_path = output_path.with_name(output_path.name + ".tmp")
    try:
        with input_path.open("r", encoding="utf-8-sig", newline="") as source, temp_output_path.open(
            "w", encoding="utf-8"
        ) as target:
            reader = csv.DictReader(source)
            headers = set(reader.fieldnames or [])
            missing = [column for column in REQUIRED_COLUMNS if column not in headers]
            if missing:
                raise ValueError(f"O*NET task CSV is missing required columns: {', '.join(missing)}")

            for line_number, row in enumerate(reader, start=2):
                occupation_code = (row.get("O*NET-SOC Code") or "").strip()
                task_id = (row.get("Task ID") or "").strip()
                occupation_title = (row.get("Title") or "").strip()
                task_text = (row.get("Task") or "").strip()
                if not occupation_code or not task_id or not occupation_title or not task_text:
                    skipped += 1
                    continue
                key = (occupation_code, task_id)
                if key in seen:
                    raise ValueError(f"Duplicate occupation/task identifier at CSV line {line_number}: {key}")
                seen.add(key)

                task_type = (row.get("Task Type") or "").strip() or None
                source_record = {
                    "system": "O*NET Database",
                    "version": version,
                    "record_id": task_id,
                    "occupation_code": occupation_code,
                    "occupation_title": occupation_title,
                    "source_url": SOURCE_URL,
                    "task_statements_download_url": TASK_CSV_URL,
                    "license_url": LICENSE_URL,
                    "license": "CC BY 4.0",
                    "rights_review_status": "approved",
                    "source_file_sha256": source_hash,
                    "source_domain": (row.get("Domain Source") or "").strip() or None,
                    "source_updated": (row.get("Date") or "").strip() or None,
                    "attribution": ATTRIBUTION.format(version=version),
                }
                dreamco_mapping = {
                    "masterbot_lane_id": None,
                    "execution_tier": None,
                    "mapping_status": "pending_domain_and_tier_review",
                    "training_eligible": False,
                }
                candidate = {
                    "schema": "dreamco.onet_task_candidate.v1",
                    "task_id": task_id,
                    "title": task_text,
                    "task_statement": task_text,
                    "task_type": task_type,
                    "source": source_record,
                    "dreamco_mapping": dreamco_mapping,
                }
                target.write(json.dumps(candidate, ensure_ascii=False) + "\n")
                index_tasks.append({
                    "occupation_code": occupation_code,
                    "occupation_title": occupation_title,
                    "task_id": task_id,
                    "task_statement": task_text,
                    "task_type": task_type,
                    "onet_release": version,
                    "source_record": source_record,
                    "dreamco_mapping": dreamco_mapping,
                })
                imported += 1
    except Exception:
        temp_output_path.unlink(missing_ok=True)
        raise
    temp_output_path.replace(output_path)

    index_complete = imported == expected_count and skipped == 0
    index_document = {
        "schema": "dreamco.onet_task_index.v1",
        "source": {
            "name": "O*NET Database",
            "version": version,
            "official_download_url": SOURCE_URL,
            "task_statements_download_url": TASK_CSV_URL,
            "license": "CC BY 4.0",
            "license_url": LICENSE_URL,
            "source_file_sha256": source_hash,
            "attribution": ATTRIBUTION.format(version=version),
        },
        "inventory": {
            "complete": index_complete,
            "expected_count": expected_count,
            "observed_count": imported,
            "skipped_incomplete_row_count": skipped,
            "unique_occupation_task_pair_count": len(seen),
        },
        "tasks": index_tasks,
        "dreamco_policy": {
            "lane_mapping": "pending",
            "execution_tier_assignment": "pending",
            "training_eligibility": "false_until_separate_review",
            "mastery_claimed": False,
        },
    }
    temp_index_path = index_path.with_name(index_path.name + ".tmp")
    temp_index_path.write_text(
        json.dumps(index_document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temp_index_path.replace(index_path)

    return {
        "schema": "dreamco.onet_task_import_report.v1",
        "source_version": version,
        "source_file": str(input_path),
        "source_file_sha256": source_hash,
        "source_url": SOURCE_URL,
        "license": "CC BY 4.0",
        "output_file": str(output_path),
        "index_file": str(index_path),
        "expected_task_count": expected_count,
        "imported_task_count": imported,
        "index_complete": index_complete,
        "skipped_incomplete_row_count": skipped,
        "duplicate_policy": "fail_closed",
        "execution_tier_assignment_count": 0,
        "training_eligible_count": 0,
        "graduation_claimed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Authorized O*NET Task Statements CSV")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("stages/02_curriculum/onet_task_candidates.jsonl"),
    )
    parser.add_argument("--version", default="31.0")
    parser.add_argument("--index-output", type=Path, default=Path("data/onet/onet-task-index.json"))
    parser.add_argument("--expected-count", type=int, default=18838)
    args = parser.parse_args()
    report = import_tasks(args.input, args.output, args.version, args.index_output, args.expected_count)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
