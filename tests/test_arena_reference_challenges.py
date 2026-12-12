from __future__ import annotations

import json

import pytest

from scripts import arena_reference_challenges as arena


def test_log_normalization_deduplicates_and_reports_malformed_lines():
    result = arena.normalize_event_lines([
        '{"event_id":"x","timestamp":"2026-01-01T00:00:00.000000Z","event_type":" CREATE "}',
        '{"event_id":"x","timestamp":"2026-01-02T00:00:00.000000Z","event_type":"UPDATE"}',
        '{"event_id":"y","timestamp":"2026-01-01T00:00:00.000000Z","event_type":"DELETE"}',
        'not-json',
    ])
    assert [row["event_id"] for row in result["records"]] == ["y", "x"]
    assert result["records"][-1]["event_type"] == "update"
    assert len(result["malformed"]) == 1
    assert result["duplicate_ids_resolved"] == 1


def test_log_timestamp_contract_rejects_offsets_and_invalid_calendar_values():
    result = arena.normalize_event_lines([
        '{"event_id":"x","timestamp":"2025-12-31T23:59:59.999999Z","event_type":"CREATE"}',
        '{"event_id":"x","timestamp":"2026-01-01T00:00:00.000001Z","event_type":"UPDATE"}',
        '{"event_id":"offset","timestamp":"2026-01-01T01:00:00.000000+01:00","event_type":"CREATE"}',
        '{"event_id":"date","timestamp":"2026-02-30T00:00:00.000000Z","event_type":"CREATE"}',
    ])
    assert [row["event_id"] for row in result["records"]] == ["x"]
    assert result["records"][0]["timestamp"] == "2026-01-01T00:00:00.000001Z"
    assert [row["error"] for row in result["malformed"]] == [
        "timestamp_must_be_canonical_utc_microseconds",
        "timestamp_must_be_canonical_utc_microseconds",
    ]


def test_log_reference_enforces_shared_input_bounds():
    with pytest.raises(ValueError, match="line_size_limit_exceeded"):
        arena.normalize_event_lines(["x" * 65_537])
    with pytest.raises(ValueError, match="total_input_size_limit_exceeded"):
        arena.normalize_event_lines(["x" * 60_000] * 280)
    with pytest.raises(ValueError, match="line_count_limit_exceeded"):
        arena.normalize_event_lines(["{}"] * 100_001)

def test_python_ast_graph_has_source_spans_and_unresolved_calls():
    result = arena.extract_python_ast_graph("def known():\n    missing()\nif True:\n    known()\n")
    assert result["functions"] == [{"name": "known", "line": 1, "end_line": 2}]
    assert any(row["target"] == "missing" for row in result["unresolved_calls"])
    assert result["control_flow"][0]["kind"] == "if"


def test_concatenated_json_parser_is_chunk_independent_and_utf8_safe():
    raw = '{"name":"café"}[1,2,3]'.encode("utf-8")
    chunks = [raw[:7], raw[7:11], raw[11:14], raw[14:]]
    result = arena.parse_concatenated_json(chunks)
    assert [row["value"] for row in result["records"]] == [{"name": "café"}, [1, 2, 3]]
    assert result["records"][0]["start_byte"] == 0
    assert result["records"][0]["end_byte"] == len('{"name":"café"}'.encode("utf-8"))
    assert result["errors"] == []


def test_concatenated_json_parser_rejects_unbounded_or_truncated_input():
    with pytest.raises(ValueError, match="maximum parser buffer"):
        arena.parse_concatenated_json([b'{"large":"' + b"x" * 100 + b'"}'], max_buffer_bytes=32)
    result = arena.parse_concatenated_json([b'{"incomplete":'])
    assert result["errors"][-1]["error"] == "truncated JSON record at end of stream"


def test_lexer_uses_longest_match_nested_comments_and_utf8_byte_offsets():
    result = arena.lex_source('/* outer /* inner */ end */ café == "ok"')
    assert [row["lexeme"] for row in result["tokens"]] == ["café", "==", '"ok"']
    assert result["tokens"][0]["start_byte"] == 28
    assert result["tokens"][0]["end_byte"] == 33
    assert result["diagnostics"] == []


def test_sqlite_fts_incremental_updates_are_idempotent_and_ranked(tmp_path):
    first = arena.update_sqlite_fts(tmp_path / "index.db", [
        {"doc_id": "a", "content": "dreamco deterministic search"},
        {"doc_id": "b", "content": "other content"},
    ], query="dreamco")
    assert first["indexed_count"] == 2
    assert [row["doc_id"] for row in first["results"]] == ["a"]
    second = arena.update_sqlite_fts(tmp_path / "index.db", [
        {"doc_id": "a", "content": "dreamco incremental search"},
    ], deletions=["b"], query="dreamco")
    assert second["indexed_count"] == 1
    assert [row["doc_id"] for row in second["results"]] == ["a"]
    assert second["integrity"] == "ok"


def test_binary_schema_inference_reports_offsets_widths_and_ambiguity():
    samples = [
        {"hex": "010200"},
        {"hex": "020300"},
        {"hex": "0304ff"},
    ]
    result = arena.infer_binary_schema(samples, {"first": [1, 2, 3], "length": [512, 768, 1279], "tail": [999999, 999999, 999999]})
    assert result["fields"]["first"]["status"] == "unique"
    assert result["fields"]["first"]["candidates"][0]["offset"] == 0
    assert result["fields"]["first"]["candidates"][0]["width"] == 1
    assert result["fields"]["length"]["status"] == "unique"
    assert result["fields"]["length"]["candidates"][0]["offset"] == 1
    assert result["fields"]["length"]["candidates"][0]["width"] == 2
    assert result["fields"]["length"]["candidates"][0]["endianness"] == "big"
    assert result["fields"]["tail"]["status"] == "unresolved"
    assert result["holdout_samples_used"] == 0


def test_map_reduce_is_deterministic_across_worker_counts():
    events = [{"group": "b" if i % 2 else "a", "value": i} for i in range(100)]
    serial = arena.deterministic_map_reduce(events, worker_count=1)
    parallel = arena.deterministic_map_reduce(events, worker_count=4)
    assert serial == parallel
    assert serial == [
        {"group": "a", "count": 50, "sum": 2450.0},
        {"group": "b", "count": 50, "sum": 2500.0},
    ]
    with pytest.raises(ValueError, match="worker_count"):
        arena.deterministic_map_reduce(events, worker_count=33)


def test_delimited_reconstruction_handles_bom_schema_drift_and_extra_columns():
    payload = b'\xef\xbb\xbfname,age\r\nAlice,30\r\nBob\r\nCara,40,unexpected\r\n'
    result = arena.reconstruct_delimited_exports(payload)
    assert result["encoding"] == "utf-8-sig"
    assert result["delimiter"] == ","
    assert result["columns"] == ["name", "age"]
    assert result["records"] == [{"name": "Alice", "age": "30"}, {"name": "Bob", "age": None}]
    assert result["rejected"][0]["reason"] == "extra_columns"
