import json

from scripts.export_funding_advisory_lessons import (
    build_candidate_records,
    write_candidate_jsonl,
)
from tools.compile_dataset_families import compile_families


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


def test_candidate_export_is_rejected_by_approved_dataset_compiler(tmp_path):
    candidate_path = tmp_path / "funding-advisory.candidate.jsonl"
    export = write_candidate_jsonl(candidate_path)

    receipt = compile_families(
        [candidate_path],
        tmp_path / "compiled",
    )

    assert export["training_eligible_count"] == 0
    assert receipt["accepted_unique_records"] == 0
    assert receipt["rejected_records"] == export["record_count"]
    assert receipt["training_status"] == "NOT_AUTHORIZED_BY_COMPILATION"
    assert receipt["rejection_reasons"]


def test_exported_records_carry_verifiable_hashes():
    import hashlib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for row in build_candidate_records():
        content = f"{row['question']}\n{row['answer']}".encode()
        source = root / row["source_ref"].split("#")[0]
        assert row["content_sha256"] == hashlib.sha256(content).hexdigest()
        assert (
            row["source_file_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
        )
