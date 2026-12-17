import csv
import json
from pathlib import Path

import pytest

from buddy.data_science.quality import DataQualityError, load_contract, profile_csv


def write_csv(path: Path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)
    return path


def contract(**overrides):
    value = {
        "schema": "dreamco.data_quality_contract.v1",
        "dataset_id": "fixture-orders-v1",
        "required_columns": ["order_id", "amount"],
        "primary_key": ["order_id"],
        "numeric_columns": ["amount"],
        "numeric_ranges": {"amount": [0, 1000]},
        "sensitive_columns": ["email"],
        "max_null_rate": 0.0,
        "max_duplicate_rate": 0.0,
    }
    value.update(overrides)
    return value


def test_clean_csv_passes_and_reports_hash_without_cell_values(tmp_path):
    path = write_csv(tmp_path / "orders.csv", [
        ["order_id", "amount", "email"],
        ["A-1", "12.5", "alice@example.test"],
        ["A-2", "20", "bob@example.test"],
    ])
    report = profile_csv(path, contract(), evaluated_at="2026-12-16T12:00:00Z")
    assert report["status"] == "pass"
    assert report["shape"] == {"rows": 2, "columns": 3, "malformed_rows": 0}
    assert len(report["source"]["sha256"]) == 64
    rendered = json.dumps(report)
    assert "alice@example.test" not in rendered
    assert "bob@example.test" not in rendered
    assert report["columns"]["email"]["sensitive"] is True
    assert "numeric" not in report["columns"]["email"]


def test_duplicate_keys_missing_values_and_bad_numbers_fail(tmp_path):
    path = write_csv(tmp_path / "bad.csv", [
        ["order_id", "amount", "email"],
        ["A-1", "12.5", "a@example.test"],
        ["A-1", "not-a-number", "b@example.test"],
        ["", "", ""],
    ])
    report = profile_csv(path, contract(), evaluated_at="2026-12-16T12:00:00Z")
    assert report["status"] == "fail"
    assert {"required_completeness", "primary_key_uniqueness", "numeric_parse:amount"} <= set(report["failed_checks"])


def test_out_of_range_values_fail(tmp_path):
    path = write_csv(tmp_path / "range.csv", [
        ["order_id", "amount", "email"], ["A-1", "1001", "a@example.test"]
    ])
    report = profile_csv(path, contract(), evaluated_at="2026-12-16T12:00:00Z")
    assert "numeric_range:amount" in report["failed_checks"]


def test_freshness_requires_timezone_and_respects_max_age(tmp_path):
    path = write_csv(tmp_path / "events.csv", [
        ["event_id", "created_at"], ["E-00000001", "2026-12-15T12:00:00Z"]
    ])
    c = contract(
        required_columns=["event_id", "created_at"],
        primary_key=["event_id"],
        numeric_columns=[],
        numeric_ranges={},
        freshness_column="created_at",
        max_age_days=2,
    )
    assert profile_csv(path, c, "2026-12-16T12:00:00Z")["status"] == "pass"
    with pytest.raises(ValueError, match="timezone"):
        profile_csv(path, c, "2026-12-16T12:00:00")


def test_contract_rejects_unknown_fields_and_duplicate_json_keys(tmp_path):
    path = tmp_path / "contract.json"
    path.write_text(json.dumps(contract(extra=True)), encoding="utf-8")
    with pytest.raises(DataQualityError):
        load_contract(path)
    path.write_text('{"schema":"dreamco.data_quality_contract.v1","schema":"x"}', encoding="utf-8")
    with pytest.raises(DataQualityError, match="duplicate"):
        load_contract(path)


def test_rejects_duplicate_headers_and_missing_contract_columns(tmp_path):
    path = write_csv(tmp_path / "duplicate.csv", [["id", "id"], ["a", "b"]])
    with pytest.raises(DataQualityError, match="unique"):
        profile_csv(path, contract())
    path = write_csv(tmp_path / "missing.csv", [["id"], ["a"]])
    with pytest.raises(DataQualityError, match="missing CSV columns"):
        profile_csv(path, contract())


def test_malformed_rows_fail_without_echoing_input_values(tmp_path):
    path = write_csv(tmp_path / "shape.csv", [
        ["order_id", "amount", "email"], ["A-1", "1", "a@example.test"], ["A-2", "2"]
    ])
    report = profile_csv(path, contract(), evaluated_at="2026-12-16T12:00:00Z")
    assert report["status"] == "fail"
    assert "row_shape" in report["failed_checks"]
    assert "a@example.test" not in json.dumps(report)


def test_sensitive_numeric_columns_do_not_emit_numeric_summaries(tmp_path):
    path = write_csv(tmp_path / "private.csv", [
        ["account_number", "amount"], ["123456789", "5"]
    ])
    c = contract(required_columns=["account_number", "amount"], primary_key=["account_number"],
                 numeric_columns=["account_number", "amount"], numeric_ranges={})
    report = profile_csv(path, c, evaluated_at="2026-12-16T12:00:00Z")
    assert report["columns"]["account_number"]["sensitive"] is True
    assert "numeric" not in report["columns"]["account_number"]


def test_empty_dataset_is_rejected(tmp_path):
    path = write_csv(tmp_path / "empty.csv", [["order_id", "amount", "email"]])
    with pytest.raises(DataQualityError, match="no data rows"):
        profile_csv(path, contract())


def test_grouped_profile_has_no_raw_rows_or_examples(tmp_path):
    path = write_csv(tmp_path / "orders.csv", [
        ["order_id", "amount", "email"], ["A-1", "12", "alice@example.test"]
    ])
    report = profile_csv(path, contract(), evaluated_at="2026-12-16T12:00:00Z")
    assert "rows_data" not in report and "samples" not in report
    assert "alice@example.test" not in json.dumps(report)

def test_quoted_multiline_csv_fields_are_parsed_as_one_record(tmp_path):
    path = tmp_path / "multiline.csv"
    path.write_text(
        'order_id,amount,email,note\nA-1,12,a@example.test,"first line\nsecond line"\n',
        encoding="utf-8",
    )
    c = contract(required_columns=["order_id", "amount"], primary_key=["order_id"],
                 numeric_columns=["amount"], numeric_ranges={}, sensitive_columns=["email", "note"])
    report = profile_csv(path, c, evaluated_at="2026-12-16T12:00:00Z")
    assert report["status"] == "pass"
    assert report["shape"]["rows"] == 1
    assert report["shape"]["malformed_rows"] == 0
    assert "first line" not in json.dumps(report)


def test_declared_freshness_column_cannot_be_missing(tmp_path):
    path = write_csv(tmp_path / "events.csv", [
        ["event_id", "created_at"],
        ["E-00000001", "2026-12-15T12:00:00Z"],
        ["E-00000002", ""],
    ])
    c = contract(required_columns=["event_id"], primary_key=["event_id"],
                 numeric_columns=[], numeric_ranges={}, freshness_column="created_at", max_age_days=2)
    report = profile_csv(path, c, "2026-12-16T12:00:00Z")
    assert "freshness" in report["failed_checks"]
    freshness = next(item for item in report["checks"] if item["id"] == "freshness")
    assert "1 missing timestamps" in freshness["details"]


def test_cli_refuses_to_overwrite_source_csv(tmp_path):
    from buddy.data_science.quality import main

    source = write_csv(tmp_path / "orders.csv", [
        ["order_id", "amount", "email"], ["A-1", "12", "alice@example.test"]
    ])
    contract_path = tmp_path / "contract.json"
    contract_path.write_text(json.dumps(contract()), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(["--csv", str(source), "--contract", str(contract_path), "--output", str(source)])
    assert exc.value.code == 2
    assert "order_id" in source.read_text(encoding="utf-8")


def test_distinct_value_tracking_is_bounded(tmp_path):
    rows = [["row_id", "category"]]
    rows.extend([[f"R-{index:08d}", f"category-{index}"] for index in range(2_005)])
    path = write_csv(tmp_path / "categories.csv", rows)
    c = contract(required_columns=["row_id"], primary_key=["row_id"],
                 numeric_columns=[], numeric_ranges={}, sensitive_columns=[])
    report = profile_csv(path, c, evaluated_at="2026-12-16T12:00:00Z")
    assert report["status"] == "pass"
    assert report["columns"]["category"]["distinct_count_lower_bound"] == 2_000
    assert report["columns"]["category"]["distinct_count_capped"] is True
    assert "category-2004" not in json.dumps(report)


def test_contract_rejects_nonfinite_freshness_threshold(tmp_path):
    path = tmp_path / "contract.json"
    value = contract(freshness_column="created_at", max_age_days=float("nan"))
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(DataQualityError, match="max_age_days"):
        load_contract(path)
