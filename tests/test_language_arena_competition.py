from __future__ import annotations

import json
import sqlite3

from scripts.language_arena_competition import LanguageArenaEngine
from scripts.run_re_arena_demo import SUBMISSIONS, TEST_HEX, validate_packet_json


def test_packet_contract_accepts_expected_output():
    assert validate_packet_json('{"magic":"DC","division_id":18,"status":1,"payload_len":256}')


def test_packet_contract_rejects_wrong_length():
    assert not validate_packet_json('{"magic":"DC","division_id":18,"status":1,"payload_len":255}')


def test_engine_persists_run_and_review_queue(tmp_path):
    db = tmp_path / "evidence.db"
    queue = tmp_path / "review.jsonl"
    engine = LanguageArenaEngine(str(db), str(queue))
    result = engine.evaluate_submission(
        "TEST-001", "reverse_engineering", "python",
        SUBMISSIONS["python"], TEST_HEX, validate_packet_json,
    )
    assert result.compiled
    assert result.passed_tests
    with sqlite3.connect(db) as conn:
        row = conn.execute(
            "SELECT passed_tests, source_sha256, test_input_sha256 FROM language_arena_runs"
        ).fetchone()
    assert row[0] == 1
    assert len(row[1]) == 64 and len(row[2]) == 64


def test_winner_is_marked_review_pending(tmp_path):
    queue = tmp_path / "review.jsonl"
    engine = LanguageArenaEngine(str(tmp_path / "evidence.db"), str(queue))
    results = engine.run_competition(
        "TEST-002", "reverse_engineering", "decode packet",
        {"python": SUBMISSIONS["python"]}, TEST_HEX, validate_packet_json,
    )
    assert results[0].passed_tests
    record = json.loads(queue.read_text().strip())
    assert record["status"] == "REVIEW_PENDING_NOT_TRAINING_APPROVED"
