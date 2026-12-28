from __future__ import annotations

from scripts.arena_reference_challenges import normalize_event_lines
from scripts.run_vc_log_arena_demo import build_scale_input, build_test_cases, validate_json_output


def test_vc_log_runner_builds_seven_deterministic_cases():
    first = build_test_cases()
    second = build_test_cases()
    assert len(first) == 7
    assert first == second
    assert all(isinstance(expected, dict) for _, expected in first)


def test_vc_log_scale_fixture_contains_100k_mixed_lines_and_bounded_output():
    payload = build_scale_input()
    lines = payload.splitlines()
    assert len(lines) == 100_000
    expected = normalize_event_lines(lines)
    assert len(expected["records"]) == 1_000
    assert expected["duplicate_ids_resolved"] > 90_000
    assert len(expected["malformed"]) > 100


def test_vc_log_runner_validator_rejects_non_json_and_wrong_results():
    expected = {"records": [], "malformed": [], "duplicate_ids_resolved": 0}
    assert validate_json_output('{"records":[],"malformed":[],"duplicate_ids_resolved":0}', expected)
    assert not validate_json_output("not-json", expected)
    assert not validate_json_output('{"records":[],"malformed":[],"duplicate_ids_resolved":1}', expected)
