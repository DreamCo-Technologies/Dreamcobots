from __future__ import annotations

import json

import pytest

from scripts.run_vc_log_demo import (
    TIE_PROBE_EXPECTED,
    TIE_PROBE_FORWARD,
    TIE_PROBE_REVERSE,
    load_vc_log_contract,
    validate_vc_log_output,
)


LANGUAGES = ("python", "c", "rust", "swift")


def make_contract(root, fixture=b'{"event_id":"a"}\n', expected=None):
    expected = expected or {"records": [], "malformed": [], "duplicate_ids_resolved": 0}
    for language in LANGUAGES:
        directory = root / language / "arena" / "submissions" / "vc-log-001"
        directory.mkdir(parents=True)
        (directory / "fixture.jsonl").write_bytes(fixture)
        (directory / "expected.json").write_text(json.dumps(expected), encoding="utf-8")
    return expected


def test_vc_log_contract_requires_identical_fixtures_and_expected_output(tmp_path):
    expected = make_contract(tmp_path)
    fixture, loaded_expected = load_vc_log_contract(tmp_path)
    assert fixture == '{"event_id":"a"}\n'
    assert loaded_expected == expected


def test_vc_log_contract_rejects_different_language_fixture(tmp_path):
    make_contract(tmp_path)
    path = tmp_path / "rust" / "arena" / "submissions" / "vc-log-001" / "fixture.jsonl"
    path.write_bytes(b'{"event_id":"different"}\n')
    with pytest.raises(ValueError, match="fixture bytes differ"):
        load_vc_log_contract(tmp_path)


def test_vc_log_contract_rejects_different_expected_output(tmp_path):
    make_contract(tmp_path)
    path = tmp_path / "swift" / "arena" / "submissions" / "vc-log-001" / "expected.json"
    path.write_text(json.dumps({"records": [], "malformed": [], "duplicate_ids_resolved": 9}), encoding="utf-8")
    with pytest.raises(ValueError, match="expected output differs"):
        load_vc_log_contract(tmp_path)


def test_vc_log_output_validator_requires_exact_json_contract():
    expected = {"records": [], "malformed": [], "duplicate_ids_resolved": 0}
    assert validate_vc_log_output(json.dumps(expected), expected)
    assert not validate_vc_log_output('{"records":[]}', expected)
    assert not validate_vc_log_output("not json", expected)


def test_vc_log_tie_probe_uses_same_expected_result_in_both_orders():
    assert TIE_PROBE_FORWARD != TIE_PROBE_REVERSE
    assert TIE_PROBE_FORWARD.splitlines() == list(reversed(TIE_PROBE_REVERSE.splitlines()))
    assert TIE_PROBE_EXPECTED["records"][0]["event_type"] == "update"
    assert TIE_PROBE_EXPECTED["duplicate_ids_resolved"] == 1
