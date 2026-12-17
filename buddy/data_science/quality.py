"""Privacy-conscious, offline CSV quality profiler for DreamCo data workflows.

This module measures structural/data-quality properties only. It does not grant
rights, authorize training, validate model quality, or approve commercial use.
It never includes source-cell values in its report.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "dreamco.data_quality_contract.v1"
REPORT_SCHEMA = "dreamco.data_quality_report.v1"
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_CONTRACT_BYTES = 1024 * 1024
MAX_ROWS = 500_000
MAX_COLUMNS = 500
MAX_DISTINCT_TRACKED = 2_000
MAX_DISTINCT_TRACKED_TOTAL = 50_000
ALLOWED_CONTRACT_KEYS = {
    "schema", "dataset_id", "required_columns", "primary_key",
    "numeric_columns", "numeric_ranges", "sensitive_columns",
    "freshness_column", "max_age_days", "max_null_rate",
    "max_duplicate_rate",
}
SENSITIVE_NAME_PARTS = (
    "email", "phone", "mobile", "ssn", "social_security", "address",
    "birth", "dob", "token", "secret", "password", "credential",
    "account_number", "customer_name", "person_name",
)
MISSING_MARKERS = {"", "null", "none", "n/a", "na"}


class DataQualityError(ValueError):
    """Input is malformed, unsafe, or inconsistent with its data contract."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DataQualityError("duplicate JSON object key")
        result[key] = value
    return result


def load_contract(path: Path) -> dict[str, Any]:
    with path.open("rb") as stream:
        payload = stream.read(MAX_CONTRACT_BYTES + 1)
    if len(payload) > MAX_CONTRACT_BYTES:
        raise DataQualityError("contract exceeds 1 MiB limit")
    try:
        raw = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DataQualityError("contract must be UTF-8") from exc
    try:
        contract = json.loads(raw, object_pairs_hook=_unique_object)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise DataQualityError("contract is not valid JSON") from exc
    if not isinstance(contract, dict) or set(contract) - ALLOWED_CONTRACT_KEYS:
        raise DataQualityError("contract has an invalid shape or unknown fields")
    if contract.get("schema") != SCHEMA:
        raise DataQualityError(f"contract schema must be {SCHEMA}")
    dataset_id = contract.get("dataset_id")
    if not isinstance(dataset_id, str) or not dataset_id.strip() or len(dataset_id) > 128:
        raise DataQualityError("dataset_id must be a non-empty string of at most 128 characters")
    for key in ("required_columns", "primary_key", "numeric_columns", "sensitive_columns"):
        value = contract.get(key, [])
        if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
            raise DataQualityError(f"{key} must be an array of non-empty column names")
        if len(value) != len(set(value)):
            raise DataQualityError(f"{key} must not contain duplicates")
    pk = contract.get("primary_key", [])
    if not contract.get("required_columns"):
        raise DataQualityError("required_columns must declare at least one field")
    if not pk:
        raise DataQualityError("primary_key must declare at least one column")
    ranges = contract.get("numeric_ranges", {})
    if not isinstance(ranges, dict):
        raise DataQualityError("numeric_ranges must be an object")
    for name, bounds in ranges.items():
        if not isinstance(name, str) or not isinstance(bounds, list) or len(bounds) != 2:
            raise DataQualityError("each numeric_ranges entry must be [minimum, maximum]")
        lo, hi = bounds
        if (lo is not None and (isinstance(lo, bool) or not isinstance(lo, (int, float)) or not math.isfinite(lo))
                or hi is not None and (isinstance(hi, bool) or not isinstance(hi, (int, float)) or not math.isfinite(hi))
                or lo is not None and hi is not None and lo > hi):
            raise DataQualityError(f"invalid numeric range for {name}")
    for key in ("max_null_rate", "max_duplicate_rate"):
        value = contract.get(key, 0.0)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise DataQualityError(f"{key} must be between 0 and 1")
    max_age = contract.get("max_age_days")
    if max_age is not None and (isinstance(max_age, bool) or not isinstance(max_age, (int, float)) or not math.isfinite(max_age) or max_age < 0):
        raise DataQualityError("max_age_days must be a non-negative number")
    freshness = contract.get("freshness_column")
    if (freshness is None) != (max_age is None):
        raise DataQualityError("freshness_column and max_age_days must be declared together")
    if freshness is not None and not isinstance(freshness, str):
        raise DataQualityError("freshness_column must be a string")
    return contract


def _is_missing(value: str | None) -> bool:
    return value is None or value.strip().lower() in MISSING_MARKERS


def _sensitive(name: str, explicit: set[str]) -> bool:
    lowered = name.lower()
    return name in explicit or any(part in lowered for part in SENSITIVE_NAME_PARTS)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


def _quantile(sorted_values: list[float], q: float) -> float | None:
    if not sorted_values:
        return None
    position = (len(sorted_values) - 1) * q
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    return sorted_values[lower] * (upper - position) + sorted_values[upper] * (position - lower)


def profile_csv(
    source: Path,
    contract: dict[str, Any],
    evaluated_at: str | None = None,
) -> dict[str, Any]:
    """Profile a CSV against a contract and return a value-redacted JSON report."""
    if not source.is_file():
        raise DataQualityError("source CSV does not exist or is not a regular file")
    size = source.stat().st_size
    if size > MAX_FILE_BYTES:
        raise DataQualityError(f"source exceeds {MAX_FILE_BYTES} byte limit")
    with source.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise DataQualityError(f"source exceeds {MAX_FILE_BYTES} byte limit")
    digest = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DataQualityError("source CSV must be UTF-8") from exc
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        header = next(reader, None)
        if not header:
            raise DataQualityError("CSV has no header")
        if len(header) > MAX_COLUMNS:
            raise DataQualityError(f"CSV exceeds {MAX_COLUMNS} column limit")
        if any(not name.strip() for name in header) or len(header) != len(set(header)):
            raise DataQualityError("CSV headers must be non-empty and unique")
        missing_columns = sorted(set(contract.get("required_columns", []) + contract["primary_key"]
                                      + contract.get("numeric_columns", [])
                                      + list(contract.get("numeric_ranges", {}))
                                      + ([contract["freshness_column"]] if contract.get("freshness_column") else [])
                                      ) - set(header))
        if missing_columns:
            raise DataQualityError("contract references missing CSV columns: " + ", ".join(missing_columns))
        numeric_columns = set(contract.get("numeric_columns", [])) | set(contract.get("numeric_ranges", {}))
        explicit_sensitive = set(contract.get("sensitive_columns", []))
        unknown_sensitive = sorted(explicit_sensitive - set(header))
        if unknown_sensitive:
            raise DataQualityError("contract references missing sensitive columns: " + ", ".join(unknown_sensitive))
        sensitive = {name for name in header if _sensitive(name, explicit_sensitive)}
        stats = {name: {"count": 0, "invalid": 0, "mean": 0.0, "m2": 0.0,
                        "min": None, "max": None, "range_violations": 0}
                 for name in numeric_columns}
        missing_counts = {name: 0 for name in header}
        distinct = {name: set() for name in header if name not in sensitive}
        distinct_capped = set()
        distinct_total = 0
        primary_seen: set[tuple[str, ...]] = set()
        duplicate_keys = 0
        malformed_rows = 0
        row_count = 0
        freshness_values: list[datetime] = []
        freshness_invalid = 0
        freshness_missing = 0
        ranges = contract.get("numeric_ranges", {})
        for row_number, row in enumerate(reader, start=2):
            if not row or (len(row) == 1 and not row[0].strip()):
                continue
            row_count += 1
            if row_count > MAX_ROWS:
                raise DataQualityError(f"CSV exceeds {MAX_ROWS} data-row limit")
            if len(row) != len(header):
                malformed_rows += 1
                continue
            record = dict(zip(header, row))
            for name, value in record.items():
                if _is_missing(value):
                    missing_counts[name] += 1
                elif name in distinct:
                    values = distinct[name]
                    if value not in values:
                        if len(values) < MAX_DISTINCT_TRACKED and distinct_total < MAX_DISTINCT_TRACKED_TOTAL:
                            values.add(value)
                            distinct_total += 1
                        else:
                            distinct_capped.add(name)
            key = tuple(record[name].strip() for name in contract["primary_key"])
            if any(_is_missing(value) for value in key):
                duplicate_keys += 1
            elif key in primary_seen:
                duplicate_keys += 1
            else:
                primary_seen.add(key)
            for name in numeric_columns:
                value = record[name].strip()
                if _is_missing(value):
                    continue
                try:
                    number = float(value)
                    if not math.isfinite(number):
                        raise ValueError
                except ValueError:
                    stats[name]["invalid"] += 1
                    continue
                item = stats[name]
                item["count"] += 1
                delta = number - item["mean"]
                item["mean"] += delta / item["count"]
                item["m2"] += delta * (number - item["mean"])
                item["min"] = number if item["min"] is None else min(item["min"], number)
                item["max"] = number if item["max"] is None else max(item["max"], number)
                bounds = ranges.get(name)
                if bounds and ((bounds[0] is not None and number < bounds[0])
                               or (bounds[1] is not None and number > bounds[1])):
                    item["range_violations"] += 1
            freshness_column = contract.get("freshness_column")
            if freshness_column:
                if _is_missing(record[freshness_column]):
                    freshness_missing += 1
                else:
                    try:
                        freshness_values.append(_parse_timestamp(record[freshness_column]))
                    except ValueError:
                        freshness_invalid += 1
    except (csv.Error, StopIteration) as exc:
        raise DataQualityError("CSV parsing failed") from exc
    if row_count == 0:
        raise DataQualityError("CSV contains no data rows")
    null_rates = {name: missing_counts[name] / row_count for name in header}
    key_rate = duplicate_keys / row_count
    column_profiles = {}
    for name in header:
        p: dict[str, Any] = {
            "missing_count": missing_counts[name],
            "missing_rate": round(null_rates[name], 6),
            "sensitive": name in sensitive,
        }
        if name not in sensitive:
            if name in distinct:
                p["distinct_count_lower_bound"] = len(distinct[name])
                p["distinct_count_capped"] = name in distinct_capped
            if name in stats:
                s = stats[name]
                p["numeric"] = {
                    "valid_count": s["count"],
                    "invalid_count": s["invalid"],
                    "mean": round(s["mean"], 8) if s["count"] else None,
                    "sample_stddev": round(math.sqrt(s["m2"] / (s["count"] - 1)), 8) if s["count"] > 1 else None,
                    "minimum": s["min"],
                    "maximum": s["max"],
                    "range_violation_count": s["range_violations"],
                }
        column_profiles[name] = p
    checks = []
    def add(check_id: str, observed: float | int, threshold: float | int, passed: bool, details: str) -> None:
        checks.append({"id": check_id, "status": "pass" if passed else "fail",
                       "observed": observed, "threshold": threshold, "details": details})
    required = contract.get("required_columns", [])
    required_nulls = sum(missing_counts[name] for name in required)
    required_cells = row_count * len(required)
    null_rate = required_nulls / required_cells if required_cells else 0.0
    add("required_completeness", round(null_rate, 6), contract.get("max_null_rate", 0.0),
        null_rate <= contract.get("max_null_rate", 0.0), "Required-field missingness rate.")
    add("primary_key_uniqueness", round(key_rate, 6), contract.get("max_duplicate_rate", 0.0),
        key_rate <= contract.get("max_duplicate_rate", 0.0), "Rows with missing or duplicate primary keys.")
    add("row_shape", malformed_rows, 0, malformed_rows == 0, "Rows with a column count different from the header.")
    for name, s in stats.items():
        add("numeric_parse:" + name, s["invalid"], 0, s["invalid"] == 0,
            "Non-empty values that could not be parsed as finite numbers.")
        if name in ranges:
            add("numeric_range:" + name, s["range_violations"], 0, s["range_violations"] == 0,
                "Values outside the declared inclusive range.")
    if contract.get("freshness_column"):
        now = _parse_timestamp(evaluated_at) if evaluated_at else datetime.now(timezone.utc)
        if freshness_values:
            latest = max(freshness_values)
            age_days = (now - latest).total_seconds() / 86400
            max_age = contract["max_age_days"]
            add("freshness", round(age_days, 6), max_age,
                age_days >= 0 and age_days <= max_age and freshness_invalid == 0 and freshness_missing == 0,
                f"Latest timestamp age in days; {freshness_invalid} invalid and {freshness_missing} missing timestamps.")
        else:
            add("freshness", None, contract["max_age_days"], False, "No valid timestamps found.")
    if malformed_rows:
        checks.append({"id": "row_parse", "status": "fail", "observed": malformed_rows,
                       "threshold": 0, "details": "Malformed rows were excluded from field-level profiles."})
    failed = [c["id"] for c in checks if c["status"] == "fail"]
    warnings = []
    if any(name in sensitive for name in header):
        warnings.append("Sensitive-looking columns were detected; cell values are never emitted.")
    if distinct_capped:
        warnings.append("Distinct counts are lower bounds for columns reaching the tracking cap.")
    if evaluated_at:
        evaluated_dt = _parse_timestamp(evaluated_at)
    else:
        evaluated_dt = datetime.now(timezone.utc)
    report = {
        "schema": REPORT_SCHEMA,
        "dataset_id": contract["dataset_id"],
        "status": "fail" if failed else "pass",
        "evaluated_at": evaluated_dt.isoformat(),
        "source": {"file_name": source.name, "size_bytes": size, "sha256": digest, "format": "csv"},
        "contract": {"schema": contract["schema"], "sha256": hashlib.sha256(
            json.dumps(contract, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()},
        "shape": {"rows": row_count, "columns": len(header), "malformed_rows": malformed_rows},
        "columns": column_profiles,
        "checks": checks,
        "failed_checks": failed,
        "warnings": warnings,
        "truth_boundary": (
            "Data-quality assessment only. Does not verify ownership, license, consent, privacy approval, "
            "training authorization, holdout independence, model quality, production readiness, or commercial rights."
        ),
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run an offline, value-redacted CSV data-quality assessment.")
    parser.add_argument("--csv", type=Path, required=True, help="CSV source file")
    parser.add_argument("--contract", type=Path, required=True, help="dreamco.data_quality_contract.v1 JSON")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    parser.add_argument("--evaluated-at", help="Timezone-aware ISO-8601 timestamp for reproducible freshness checks")
    args = parser.parse_args(argv)
    try:
        contract = load_contract(args.contract)
        report = profile_csv(args.csv, contract, args.evaluated_at)
    except (OSError, DataQualityError, ValueError) as exc:
        parser.exit(2, f"data-quality assessment blocked: {exc}\n")
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        if args.output.resolve() in {args.csv.resolve(), args.contract.resolve()}:
            parser.error("--output must not overwrite the source CSV or contract")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 1 if report["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
