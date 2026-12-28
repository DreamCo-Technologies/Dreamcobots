#!/usr/bin/env python3
"""Validate a pinned O*NET import without assigning tasks or enabling training."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from typing import Any

EXPECTED_RELEASE = "31.0"
EXPECTED_TASK_COUNT = 18838
EXPECTED_DOWNLOAD_URL = "https://www.onetcenter.org/dl_files/database/db_31_0_csv/task_statements.csv"


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def validate_import(index_path: Path, candidates_path: Path, *,
                    expected_release: str = EXPECTED_RELEASE,
                    expected_count: int = EXPECTED_TASK_COUNT) -> dict[str, Any]:
    index = _read_json(index_path)
    if index.get("schema") != "dreamco.onet_task_index.v1":
        raise ValueError("unsupported O*NET task index schema")
    source, inventory, tasks = index.get("source"), index.get("inventory"), index.get("tasks")
    if not isinstance(source, dict) or not isinstance(inventory, dict) or not isinstance(tasks, list):
        raise ValueError("O*NET index source, inventory, and tasks are required")
    if source.get("version") != expected_release:
        raise ValueError("O*NET release does not match the pinned release")
    if source.get("official_download_url") != "https://www.onetcenter.org/database.html":
        raise ValueError("O*NET official release page is missing or unexpected")
    if source.get("task_statements_download_url") != EXPECTED_DOWNLOAD_URL:
        raise ValueError("O*NET task CSV URL does not match the pinned release")
    if source.get("license") != "CC BY 4.0" or "USDOL/ETA" not in str(source.get("attribution", "")):
        raise ValueError("O*NET license attribution is missing")
    source_hash = source.get("source_file_sha256")
    if not isinstance(source_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", source_hash):
        raise ValueError("O*NET source file SHA-256 is missing or malformed")
    if inventory.get("complete") is not True:
        raise ValueError("O*NET import inventory is not complete")
    if inventory.get("expected_count") != expected_count or inventory.get("observed_count") != expected_count:
        raise ValueError("O*NET task count does not match the pinned release")
    if inventory.get("skipped_incomplete_row_count") != 0:
        raise ValueError("O*NET import skipped incomplete rows")
    if inventory.get("unique_occupation_task_pair_count") != expected_count or len(tasks) != expected_count:
        raise ValueError("O*NET index contains missing or duplicate task identities")
    policy = index.get("dreamco_policy")
    if not isinstance(policy, dict) or policy.get("lane_mapping") != "pending" or policy.get("execution_tier_assignment") != "pending":
        raise ValueError("O*NET task mapping and tier assignment must remain pending")
    if policy.get("training_eligibility") != "false_until_separate_review" or policy.get("mastery_claimed") is not False:
        raise ValueError("O*NET import must not enable training or claim mastery")

    seen: set[tuple[str, str]] = set()
    index_records: dict[tuple[str, str], dict[str, Any]] = {}
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("O*NET index task must be an object")
        identity = (task.get("occupation_code"), task.get("task_id"))
        if not all(isinstance(part, str) and part.strip() for part in identity) or identity in seen:
            raise ValueError("O*NET index contains invalid or duplicate task identity")
        if not isinstance(task.get("task_statement"), str) or not task["task_statement"].strip():
            raise ValueError("O*NET index task statement is missing")
        if not isinstance(task.get("occupation_title"), str) or not task["occupation_title"].strip():
            raise ValueError("O*NET index occupation title is missing")
        if task.get("onet_release") != expected_release or not isinstance(task.get("source_record"), dict):
            raise ValueError("O*NET index task provenance is incomplete")
        seen.add(identity)
        index_records[identity] = task
        mapping = task.get("dreamco_mapping")
        if not isinstance(mapping, dict) or mapping.get("training_eligible") is not False:
            raise ValueError("O*NET task must remain training-ineligible")
        if mapping.get("masterbot_lane_id") is not None or mapping.get("execution_tier") is not None:
            raise ValueError("O*NET task must remain unmapped pending owner review")
        if mapping.get("mapping_status") != "pending_domain_and_tier_review":
            raise ValueError("O*NET task mapping must remain pending review")

    candidate_ids: set[tuple[str, str]] = set()
    with candidates_path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                raise ValueError(f"blank candidate row at line {line_number}")
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("schema") != "dreamco.onet_task_candidate.v1":
                raise ValueError(f"invalid O*NET candidate row at line {line_number}")
            row_source, mapping = row.get("source"), row.get("dreamco_mapping")
            if not isinstance(row_source, dict) or not isinstance(mapping, dict):
                raise ValueError(f"candidate source/mapping missing at line {line_number}")
            identity = (row_source.get("occupation_code"), row.get("task_id"))
            if not all(isinstance(part, str) and part.strip() for part in identity) or identity in candidate_ids:
                raise ValueError(f"invalid or duplicate candidate identity at line {line_number}")
            if row_source.get("version") != expected_release or row_source.get("source_file_sha256") != source_hash:
                raise ValueError(f"candidate provenance mismatch at line {line_number}")
            indexed = index_records.get(identity)
            if indexed is None or row_source != indexed.get("source_record"):
                raise ValueError(f"candidate source record does not match index at line {line_number}")
            if (
                row.get("task_statement") != indexed.get("task_statement")
                or row.get("title") != indexed.get("task_statement")
                or row.get("task_type") != indexed.get("task_type")
                or row_source.get("occupation_title") != indexed.get("occupation_title")
            ):
                raise ValueError(f"candidate task content does not match index at line {line_number}")
            if mapping.get("training_eligible") is not False or mapping.get("masterbot_lane_id") is not None:
                raise ValueError(f"candidate unexpectedly enabled or mapped at line {line_number}")
            if mapping.get("execution_tier") is not None or mapping.get("mapping_status") != "pending_domain_and_tier_review":
                raise ValueError(f"candidate tier/mapping state is not pending at line {line_number}")
            candidate_ids.add(identity)
    if len(candidate_ids) != expected_count or candidate_ids != seen:
        raise ValueError("candidate JSONL and task index do not contain the same complete identity set")
    return {
        "schema": "dreamco.onet_task_import_validation.v1",
        "status": "SOURCE_SNAPSHOT_VERIFIED_MAPPING_PENDING",
        "source_release": expected_release, "source_sha256": source_hash,
        "task_count": expected_count, "candidate_count": len(candidate_ids),
        "masterbot_lane_mappings": 0, "execution_tier_assignments": 0,
        "training_eligible_count": 0, "graduation_claimed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=Path("data/onet/onet-task-index.json"))
    parser.add_argument("--candidates", type=Path, default=Path("stages/02_curriculum/onet_task_candidates.jsonl"))
    parser.add_argument("--release", default=EXPECTED_RELEASE)
    parser.add_argument("--expected-count", type=int, default=EXPECTED_TASK_COUNT)
    args = parser.parse_args()
    print(json.dumps(validate_import(args.index, args.candidates,
          expected_release=args.release, expected_count=args.expected_count), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
