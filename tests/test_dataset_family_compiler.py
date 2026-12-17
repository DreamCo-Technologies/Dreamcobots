import json
from pathlib import Path

import pytest

from tools.compile_dataset_families import compile_families, main


def _row(record_id="r1", domain="programming", prompt="Explain a stack data structure", response="A stack is a last-in, first-out data structure used to manage ordered operations."):
    return {
        "record_id": record_id,
        "prompt": prompt,
        "response": response,
        "division_id": 1,
        "domain": domain,
        "source_kind": "dreamco_original",
        "source_ref": "dreamco://authored/test-fixture",
        "rights_status": "APPROVED",
        "training_permission": "GRANTED",
        "ai_training_allowed": True,
        "rights_evidence_ref": "test-owner-approval-001",
        "approved_by": "test-owner",
        "source_sha256": "a" * 64,
        "learning_objective": "Explain and apply a fundamental data structure.",
        "difficulty": "G1",
        "original_prompt": prompt,
        "original_completion": response,
        "verification_test": "Given a push then pop operation, verify last-in first-out behavior.",
        "source_rights_refs": ["test-owner-approval-001"],
        "authoring_method": "DREAMCO_HUMAN_AUTHORED",
        "dataset_version": "test-v1",
        "content_sha256": "b" * 64,
        "approval_status": "APPROVED",
        "privacy_review": "PASSED",
        "commercial_use_permission": False,
        "reviewer_identity": "test-reviewer",
        "timestamp_utc": "2026-12-16T00:00:00Z",
    }


def _config(path: Path):
    path.write_text(json.dumps({
        "schema": "dreamco.dataset_factory.v1",
        "record_requirements": [
            "record_id", "division_id", "domain", "learning_objective", "difficulty",
            "original_prompt", "original_completion", "verification_test", "source_rights_refs",
            "authoring_method", "dataset_version", "content_sha256", "approval_status",
            "privacy_review", "training_permission", "commercial_use_permission",
            "reviewer_identity", "timestamp_utc",
        ],
        "families": [
            {"id": "engineering_programming", "domains": ["programming"]},
            {"id": "ai_machine_learning", "domains": ["machine_learning"]},
        ],
    }), encoding="utf-8")


def test_compiles_only_rights_approved_records_and_is_deterministic(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    source.write_text(
        "\n".join(json.dumps(row) for row in [
            _row(),
            _row(record_id="r2"),
            _row(record_id="r3", domain="machine_learning", prompt="Explain gradient descent"),
            {**_row(record_id="blocked"), "training_permission": "PENDING"},
            _row(record_id="unmapped", domain="unknown"),
        ]) + "\n",
        encoding="utf-8",
    )

    first = compile_families([source], tmp_path / "out1", config_path=config)
    second = compile_families([source], tmp_path / "out2", config_path=config)

    assert first["accepted_unique_records"] == 2
    assert first["duplicate_records_skipped"] == 1
    assert first["rejected_records"] == 2
    assert any(item["record_id"] == "unmapped" and item["source"] == "input.jsonl" and item["line"] == 5 for item in first["rejected_sample"])
    assert first["training_status"] == "NOT_AUTHORIZED_BY_COMPILATION"
    assert first["quality_summary"]["domain_record_counts"] == {"machine_learning": 1, "programming": 1}
    assert first["quality_summary"]["divisions_with_records"] == [1]
    assert 65 in first["quality_summary"]["divisions_without_records"]
    assert "NOT_ASSIGNED_BY_FAMILY_COMPILER" in first["quality_summary"]["split_policy"]
    assert len(first["compiler_sha256"]) == 64
    assert len(first["rights_validator_sha256"]) == 64
    assert len(first["receipt_sha256"]) == 64
    assert first["output_datasets"] == second["output_datasets"]
    for output in first["output_datasets"]:
        left = (tmp_path / "out1" / output["path"]).read_bytes()
        right = (tmp_path / "out2" / output["path"]).read_bytes()
        assert left == right
        assert len(left.splitlines()) == output["records"]


def test_rejects_duplicate_domain_mapping(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    config_data = json.loads(config.read_text(encoding="utf-8"))
    config_data["families"][1]["domains"] = ["programming"]
    config.write_text(json.dumps(config_data), encoding="utf-8")
    source = tmp_path / "input.jsonl"
    source.write_text(json.dumps(_row()) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="assigned to multiple families"):
        compile_families([source], tmp_path / "out", config_path=config)


def test_rejects_invalid_json_without_crashing(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    source.write_text("{not-json}\n" + json.dumps(_row()) + "\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 1
    assert receipt["rejection_reasons"]["invalid_json"] == 1


def test_rejects_duplicate_record_ids_and_boolean_division_ids(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    source.write_text(
        "\n".join([
            json.dumps(_row(record_id="same", prompt="Explain queues", response="A queue is a first-in, first-out structure for ordered work processing.")),
            json.dumps(_row(record_id="same", prompt="Explain trees", response="A tree is a hierarchical data structure with parent and child nodes.")),
            json.dumps({**_row(record_id="bool-division"), "division_id": True}),
        ]) + "\n",
        encoding="utf-8",
    )
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 1
    assert receipt["rejected_records"] == 2
    assert receipt["rejection_reasons"]["duplicate_record_id"] == 1
    assert receipt["rejection_reasons"]["invalid_division_id_type"] == 1


def test_rejects_unsafe_family_output_path(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    config_data = json.loads(config.read_text(encoding="utf-8"))
    config_data["families"][0]["id"] = "../outside"
    config.write_text(json.dumps(config_data), encoding="utf-8")
    source = tmp_path / "input.jsonl"
    source.write_text(json.dumps(_row()) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="path-safe"):
        compile_families([source], tmp_path / "out", config_path=config)


def test_rejects_incomplete_factory_contract_and_invalid_privacy_state(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    incomplete = _row(record_id="missing-objective")
    del incomplete["learning_objective"]
    invalid_privacy = {**_row(record_id="privacy-pending"), "privacy_review": "PENDING"}
    source.write_text("\n".join(json.dumps(row) for row in [incomplete, invalid_privacy]) + "\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 0
    assert receipt["rejected_records"] == 2
    assert receipt["rejection_reasons"]["factory_missing_learning_objective"] == 1
    assert receipt["rejection_reasons"]["factory_privacy_review_not_passed"] == 1


def test_rejects_non_string_record_id_and_non_utc_timestamp(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    bad_id = {**_row(), "record_id": {"not": "a string"}}
    bad_time = {**_row(record_id="bad-time"), "timestamp_utc": "2026-12-16T00:00:00"}
    source.write_text("\n".join(json.dumps(row) for row in [bad_id, bad_time]) + "\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 0
    assert receipt["rejection_reasons"]["invalid_record_id_type"] == 1
    assert receipt["rejection_reasons"]["factory_timestamp_not_utc"] == 1


def test_rejects_invalid_utf8_input_file(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "invalid.jsonl"
    source.write_bytes(b"\xff\xfe")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 0
    assert receipt["rejection_reasons"]["input_file_invalid_utf8"] == 1



def test_rejects_unhashable_enum_values_without_crashing(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    bad_difficulty = {**_row(record_id="bad-difficulty"), "difficulty": ["G1"]}
    bad_authoring = {**_row(record_id="bad-authoring"), "authoring_method": {"method": "unknown"}}
    source.write_text("\n".join(json.dumps(row) for row in [bad_difficulty, bad_authoring]) + "\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 0
    assert receipt["rejected_records"] == 2
    assert receipt["rejection_reasons"]["factory_invalid_difficulty"] == 1
    assert receipt["rejection_reasons"]["factory_invalid_authoring_method"] == 1



def test_content_dedup_preserves_distinct_learning_checks(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    first = _row(record_id="check-a")
    second = {**_row(record_id="check-b"), "verification_test": "Use a second independent test to validate stack order."}
    source.write_text("\n".join(json.dumps(row) for row in [first, second]) + "\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 2
    assert receipt["duplicate_records_skipped"] == 0


def test_removes_stale_outputs_from_previous_receipt(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    source.write_text(
        "\n".join([
            json.dumps(_row()),
            json.dumps(_row(record_id="ml", domain="machine_learning", prompt="Explain gradient descent")),
        ]) + "\n",
        encoding="utf-8",
    )
    output_dir = tmp_path / "out"
    first = compile_families([source], output_dir, config_path=config)
    stale = output_dir / "ai_machine_learning" / "division-01.jsonl"
    assert stale.is_file()
    source.write_text(json.dumps(_row()) + "\n", encoding="utf-8")
    second = compile_families([source], output_dir, config_path=config)
    assert second["accepted_unique_records"] == 1
    assert not stale.exists()
    assert all(item["path"] != "ai_machine_learning/division-01.jsonl" for item in second["output_datasets"])
    assert first["accepted_unique_records"] == 2


def test_refuses_to_clean_using_unsafe_prior_receipt(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    (output_dir / "compile_receipt.json").write_text(json.dumps({
        "schema": "dreamco.dataset_family_compile_receipt.v1",
        "output_datasets": [{"path": "../outside.jsonl"}],
    }), encoding="utf-8")
    source = tmp_path / "input.jsonl"
    source.write_text(json.dumps(_row()) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unsafe cleanup"):
        compile_families([source], output_dir, config_path=config)



def test_cli_fails_when_no_eligible_records_exist(tmp_path, monkeypatch):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    source.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", [
        "compile_dataset_families", "--input", str(source),
        "--config", str(config), "--output-dir", str(tmp_path / "out"),
    ])
    assert main() == 2



def test_rejects_malformed_factory_configuration(tmp_path):
    config = tmp_path / "factory.json"
    config.write_text(json.dumps({
        "schema": "dreamco.dataset_factory.v1",
        "families": ["not-an-object"],
        "record_requirements": ["record_id"],
    }), encoding="utf-8")
    source = tmp_path / "input.jsonl"
    source.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="each dataset family must be an object"):
        compile_families([source], tmp_path / "out", config_path=config)


def test_rejects_duplicate_domains_inside_one_family(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    config_data = json.loads(config.read_text(encoding="utf-8"))
    config_data["families"][0]["domains"] = ["programming", "programming"]
    config.write_text(json.dumps(config_data), encoding="utf-8")
    source = tmp_path / "input.jsonl"
    source.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate domains"):
        compile_families([source], tmp_path / "out", config_path=config)



def test_identical_content_with_different_rights_provenance_is_not_deduplicated(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    first = _row(record_id="owner-a")
    second = {
        **_row(record_id="owner-b"),
        "source_ref": "dreamco://authored/second-owner",
        "rights_evidence_ref": "second-owner-approval",
        "approved_by": "second-owner",
        "source_sha256": "c" * 64,
        "source_rights_refs": ["second-owner-approval"],
    }
    source.write_text("\\n".join(json.dumps(row) for row in [first, second]) + "\\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 2
    assert receipt["duplicate_records_skipped"] == 0


def test_unmapped_record_does_not_reserve_record_id(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    unmapped = _row(record_id="reused-id", domain="not-mapped")
    valid = _row(record_id="reused-id")
    source.write_text("\\n".join(json.dumps(row) for row in [unmapped, valid]) + "\\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 1
    assert receipt["rejected_records"] == 1
    assert receipt["rejection_reasons"]["domain_not_mapped_to_dataset_family"] == 1


def test_refuses_symlinked_family_output_directory(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    source.write_text(json.dumps(_row()) + "\\n", encoding="utf-8")
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (output_dir / "engineering_programming").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlinks are unavailable on this platform")
    with pytest.raises(ValueError, match="symlinked directory"):
        compile_families([source], output_dir, config_path=config)
    assert list(outside.iterdir()) == []



def test_malformed_source_kind_is_rejected_without_crashing(tmp_path):
    config = tmp_path / "factory.json"
    _config(config)
    source = tmp_path / "input.jsonl"
    malformed = {**_row(), "source_kind": ["synthetic"]}
    source.write_text(json.dumps(malformed) + "\\n", encoding="utf-8")
    receipt = compile_families([source], tmp_path / "out", config_path=config)
    assert receipt["accepted_unique_records"] == 0
    assert receipt["rejection_reasons"]["invalid_source_kind"] == 1
