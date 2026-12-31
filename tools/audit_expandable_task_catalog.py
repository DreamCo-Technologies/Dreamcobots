"""Offline, read-only validation and search of Buddy's expandable task catalog."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def audit(catalog, reference):
    rows = catalog["task_families"]
    ids = [row["id"] for row in rows]
    preserved = {row["id"] for row in reference["task_families"]}
    errors = []
    if len(ids) != len(set(ids)) or catalog["task_family_count"] != len(rows):
        errors.append("duplicate ID or count mismatch")
    if not preserved <= set(ids):
        errors.append("existing categories lost")
    if len(rows) < catalog["baseline_count"]:
        errors.append("baseline coverage reduced")
    for row in rows:
        if (
            row.get("status") != "cataloged_not_executed"
            or row.get("training_authorized") is not False
        ):
            errors.append("unsupported execution or rights assertion")
        if not row.get("acceptance_task") or not row.get("evaluation_metric"):
            errors.append("missing acceptance task or metric")
        if (
            row.get("source_scope")
            in {"hub_dataset_filter_not_model_pipeline", "native_capability_proposal"}
            and row.get("pipeline_tag") is not None
        ):
            errors.append("native or dataset-only tag treated as a model pipeline")
    return {
        "count": len(rows),
        "preserved": len(preserved & set(ids)),
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default="")
    parser.add_argument("--list", action="store_true", help="List all category rows")
    args = parser.parse_args()
    catalog = json.loads(
        (ROOT / "config/buddy-expandable-task-catalog.json").read_text()
    )
    reference = json.loads((ROOT / "config/huggingface-task-taxonomy.json").read_text())
    report = audit(catalog, reference)
    if not report["errors"] and (args.query or args.list):
        report["matches"] = [
            row
            for row in catalog["task_families"]
            if args.query.casefold() in json.dumps(row).casefold()
        ]
    print(json.dumps(report, indent=2))
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
