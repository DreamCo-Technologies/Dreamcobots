import json

from scripts.export_funding_advisory_lessons import (
    build_candidate_records,
    write_candidate_jsonl,
)


def test_exporter_creates_review_only_candidate_records():
    records = build_candidate_records()
    assert len(records) >= 50
    assert len({row["record_id"] for row in records}) == len(records)
    assert all(row["training_eligible"] is False for row in records)
    assert all(row["training_status"] == "SPECIFIED_NOT_TRAINED" for row in records)
    assert all(row["approval_status"] == "PENDING_HUMAN_REVIEW" for row in records)
    assert all(row["training_permission"] is False for row in records)


def test_exporter_writes_deterministic_jsonl(tmp_path):
    path = tmp_path / "candidate.jsonl"
    first = write_candidate_jsonl(path)
    original = path.read_bytes()
    second = write_candidate_jsonl(path)
    assert path.read_bytes() == original
    assert first["sha256"] == second["sha256"]
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(rows) == first["record_count"]
    assert first["training_eligible_count"] == 0
    assert first["status"] == "CANDIDATE_ONLY_NOT_APPROVED_NOT_TRAINED"
