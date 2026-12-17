import hashlib
import json
from pathlib import Path

from tools.adapt_bootcamp_records_for_dataset_families import adapt_records
from tools.compile_dataset_families import compile_families


def _fixture(tmp_path: Path, monkeypatch):
    import tools.adapt_bootcamp_records_for_dataset_families as adapter

    monkeypatch.setattr(adapter, "ROOT", tmp_path)
    source_file = tmp_path / "buddy" / "finance" / "funding_engine.py"
    source_file.parent.mkdir(parents=True)
    source_file.write_text("ORIGINAL DREAMCO SOURCE FIXTURE\n", encoding="utf-8")
    source_hash = hashlib.sha256(source_file.read_bytes()).hexdigest()
    sample_id = "buddy-fixture-0001"
    prompt = "Explain a stack data structure and its basic operations."
    completion = "A stack is a last-in, first-out structure. Push adds an item and pop removes the most recently added item."
    evidence_ref = "rights-review:fixture-001"
    bootcamp = {
        "schema_version": "buddy-sft-v1",
        "sample_id": sample_id,
        "content_sha256": "a" * 64,
        "domain": "engineering",
        "subdomain": "programming",
        "source": {
            "source_id": "repo:buddy/finance/funding_engine.py",
            "source_ref": "buddy.finance.funding_engine",
            "source_sha256": source_hash,
        },
        "source_lineage": [{
            "source_id": "repo:buddy/finance/funding_engine.py",
            "source_ref": "buddy.finance.funding_engine",
            "source_sha256": source_hash,
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": evidence_ref,
            "reviewed_by": "fixture-reviewer",
            "reviewed_at": "2026-12-16",
            "license": "internal",
            "training_permission": True,
        }],
        "rights": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": evidence_ref,
            "reviewed_by": "fixture-reviewer",
            "reviewed_at": "2026-12-16",
            "license": "internal",
            "training_permission": True,
        },
        "messages": [
            {"role": "system", "content": "Be accurate and state uncertainty."},
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": completion},
        ],
    }
    metadata = {
        "schema": "dreamco.bootcamp_family_enrichment.v1",
        "records": [{
            "sample_id": sample_id,
            "division_id": 1,
            "domain": "programming",
            "learning_objective": "Explain stack operations and apply LIFO behavior.",
            "difficulty": "G1",
            "verification_test": "Push two distinct values and verify that pop returns the second value first.",
            "authoring_method": "DREAMCO_HUMAN_AUTHORED",
            "dataset_version": "fixture-v1",
            "approval_status": "APPROVED",
            "privacy_review": "PASSED",
            "commercial_use_permission": False,
            "reviewer_identity": "fixture-content-reviewer",
            "timestamp_utc": "2026-12-16T12:00:00Z",
            "source_kind": "dreamco_original",
            "source_rights_refs": [evidence_ref],
        }],
    }
    input_path = tmp_path / "bootcamp.jsonl"
    metadata_path = tmp_path / "enrichment.json"
    input_path.write_text(json.dumps(bootcamp) + "\n", encoding="utf-8")
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    return input_path, metadata_path, bootcamp, metadata


def test_adapter_preserves_rights_and_feeds_family_compiler(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, _metadata = _fixture(tmp_path, monkeypatch)
    output = tmp_path / "family-input.jsonl"
    review = tmp_path / "review.jsonl"
    receipt = tmp_path / "receipt.json"
    result = adapt_records(input_path, metadata_path, output, review, receipt)

    assert result["accepted_records"] == 1
    assert result["rejected_records"] == 0
    assert result["training_authorization"] == "NOT_AUTHORIZED_BY_ADAPTER"
    assert result["model_foundry_registration"] == "NOT_CREATED_BY_ADAPTER"
    assert len(result["adapter_sha256"]) == 64
    assert len(result["receipt_sha256"]) == 64
    assert json.loads(receipt.read_text(encoding="utf-8"))["receipt_sha256"] == result["receipt_sha256"]
    row = json.loads(output.read_text(encoding="utf-8"))
    assert row["rights_status"] == "APPROVED"
    assert row["training_permission"] == "GRANTED"
    assert row["commercial_use_permission"] is False
    assert row["source_rights_refs"] == ["rights-review:fixture-001"]

    config = tmp_path / "factory.json"
    config.write_text(json.dumps({
        "schema": "dreamco.dataset_factory.v1",
        "record_requirements": [
            "record_id", "division_id", "domain", "learning_objective", "difficulty",
            "original_prompt", "original_completion", "verification_test", "source_rights_refs",
            "authoring_method", "dataset_version", "content_sha256", "approval_status",
            "privacy_review", "training_permission", "commercial_use_permission",
            "reviewer_identity", "timestamp_utc",
        ],
        "families": [{"id": "engineering_programming", "domains": ["programming"]}],
    }), encoding="utf-8")
    family_receipt = compile_families([output], tmp_path / "family-output", config_path=config)
    assert family_receipt["accepted_unique_records"] == 1
    assert family_receipt["rejected_records"] == 0


def test_adapter_quarantines_missing_human_enrichment(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, metadata = _fixture(tmp_path, monkeypatch)
    metadata["records"] = []
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    result = adapt_records(input_path, metadata_path, tmp_path / "out.jsonl",
                           tmp_path / "review.jsonl", tmp_path / "receipt.json")
    assert result["accepted_records"] == 0
    assert result["rejected_records"] == 1
    rejection = json.loads((tmp_path / "review.jsonl").read_text(encoding="utf-8"))
    assert rejection["reasons"] == ["human_enrichment_missing"]


def test_adapter_rejects_changed_source_bytes(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, _metadata = _fixture(tmp_path, monkeypatch)
    source_file = tmp_path / "buddy" / "finance" / "funding_engine.py"
    source_file.write_text("MUTATED SOURCE\n", encoding="utf-8")
    result = adapt_records(input_path, metadata_path, tmp_path / "out.jsonl",
                           tmp_path / "review.jsonl", tmp_path / "receipt.json")
    assert result["accepted_records"] == 0
    rejection = json.loads((tmp_path / "review.jsonl").read_text(encoding="utf-8"))
    assert "source_lineage_hash_mismatch" in rejection["reasons"]


def test_adapter_requires_explicit_commercial_permission_and_review(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, metadata = _fixture(tmp_path, monkeypatch)
    del metadata["records"][0]["commercial_use_permission"]
    metadata["records"][0]["privacy_review"] = "PENDING"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    result = adapt_records(input_path, metadata_path, tmp_path / "out.jsonl",
                           tmp_path / "review.jsonl", tmp_path / "receipt.json")
    assert result["accepted_records"] == 0
    rejection = json.loads((tmp_path / "review.jsonl").read_text(encoding="utf-8"))
    assert "enrichment_commercial_permission_missing" in rejection["reasons"]
    assert "enrichment_privacy_review_not_passed" in rejection["reasons"]


def test_adapter_rejects_duplicate_enrichment_ids(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, metadata = _fixture(tmp_path, monkeypatch)
    metadata["records"].append(dict(metadata["records"][0]))
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    try:
        adapt_records(input_path, metadata_path, tmp_path / "out.jsonl",
                      tmp_path / "review.jsonl", tmp_path / "receipt.json")
    except ValueError as exc:
        assert "duplicate enrichment sample_id" in str(exc)
    else:
        raise AssertionError("duplicate enrichment sample IDs must fail closed")


def test_adapter_quarantines_unknown_enrichment_ids(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, metadata = _fixture(tmp_path, monkeypatch)
    metadata["records"].append({**metadata["records"][0], "sample_id": "unknown-sample"})
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    result = adapt_records(input_path, metadata_path, tmp_path / "out.jsonl",
                           tmp_path / "review.jsonl", tmp_path / "receipt.json")
    assert result["accepted_records"] == 1
    assert result["rejected_records"] == 1
    review = [json.loads(line) for line in (tmp_path / "review.jsonl").read_text(encoding="utf-8").splitlines()]
    assert review[0]["sample_id"] == "unknown-sample"
    assert review[0]["reasons"] == ["enrichment_sample_id_not_in_bootcamp_input"]



def test_adapter_rejects_malformed_unhashable_metadata_without_crashing(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, metadata = _fixture(tmp_path, monkeypatch)
    metadata["records"][0]["difficulty"] = ["G1"]
    metadata["records"][0]["authoring_method"] = {"method": "unknown"}
    metadata["records"][0]["source_kind"] = ["dreamco_original"]
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    result = adapt_records(input_path, metadata_path, tmp_path / "out.jsonl",
                           tmp_path / "review.jsonl", tmp_path / "receipt.json")
    assert result["accepted_records"] == 0
    rejection = json.loads((tmp_path / "review.jsonl").read_text(encoding="utf-8"))
    assert "enrichment_difficulty_invalid" in rejection["reasons"]
    assert "enrichment_authoring_method_invalid" in rejection["reasons"]
    assert "enrichment_source_kind_invalid" in rejection["reasons"]


def test_adapter_rejects_output_path_aliasing_input(tmp_path, monkeypatch):
    input_path, metadata_path, _bootcamp, _metadata = _fixture(tmp_path, monkeypatch)
    try:
        adapt_records(input_path, metadata_path, input_path,
                      tmp_path / "review.jsonl", tmp_path / "receipt.json")
    except ValueError as exc:
        assert "paths must be distinct" in str(exc)
    else:
        raise AssertionError("adapter must never overwrite its input")
