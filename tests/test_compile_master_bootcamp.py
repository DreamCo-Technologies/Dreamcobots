import json
from pathlib import Path
from scripts.compile_master_bootcamp_jsonl import compile_master_dataset, inspect_canonical_targets, make_record, validate_record


def test_compilation_is_reproducible_and_receipted(tmp_path: Path):
    out=tmp_path/"curriculum.jsonl"; receipt=tmp_path/"receipt.json"; review=tmp_path/"review.jsonl"
    first=compile_master_dataset(out,receipt,review,tmp_path/"missing-registry.json")
    raw=out.read_bytes()
    second=compile_master_dataset(out,receipt,review,tmp_path/"missing-registry.json")
    assert out.read_bytes()==raw
    assert first["output_sha256"]==second["output_sha256"]
    assert len(first["output_sha256"])==64
    assert first["training_status"]=="DATASET_COMPILED_NOT_TRAINED"
    assert first["model_training_claim"] is False
    assert json.loads(receipt.read_text())["output_sha256"]==first["output_sha256"]


def test_unverified_records_are_quarantined(tmp_path: Path):
    out=tmp_path/"out.jsonl"; review=tmp_path/"review.jsonl"
    result=compile_master_dataset(out,tmp_path/"receipt.json",review,tmp_path/"missing.json")
    assert out.read_text()==""
    assert result["total_training_pairs"]==0
    assert result["quarantined_pairs"]>0
    assert all(json.loads(x)["rights"]["rights_status"]=="UNVERIFIED" for x in review.read_text().splitlines())


def test_explicitly_approved_record_passes_schema_and_rights_gate():
    registry={"src":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"review:123",
      "reviewed_by":"authorized-reviewer","reviewed_at":"2026-12-16","ownership_claim":"DreamCo proprietary","license":"internal"}}
    row=make_record("test","unit","Explain a deterministic content hash.","A content hash is reproducible.",
      "src","tests/fixture.py","a"*64,registry)
    assert validate_record(row)==[]
    row["messages"][2]["content"]="Changed answer."
    assert "content hash mismatch" in validate_record(row)


def test_rights_claim_without_evidence_does_not_pass(tmp_path: Path):
    registry=tmp_path/"registry.json"
    registry.write_text(json.dumps({"sources":{"repo:fixture.py":{"rights_status":"APPROVED_PROPRIETARY",
      "ownership_claim":"DreamCo proprietary"}}}))
    result=compile_master_dataset(tmp_path/"out.jsonl",tmp_path/"receipt.json",tmp_path/"review.jsonl",registry)
    assert result["total_training_pairs"]==0
    assert result["quarantined_pairs"]>0


def test_repair_lesson_claims_do_not_become_verified_without_exact_evidence(tmp_path: Path):
    result=compile_master_dataset(tmp_path/"out.jsonl",tmp_path/"receipt.json",tmp_path/"review.jsonl",tmp_path/"missing.json")
    assert result["training_status"]=="DATASET_COMPILED_NOT_TRAINED"


def test_legal_training_records_require_freshness_review_dates():
    registry={"legal":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"review:legal-1",
      "reviewed_by":"authorized-reviewer","reviewed_at":"2026-12-16",
      "ownership_claim":"DreamCo proprietary","license":"internal"}}
    row=make_record("ai_law_compliance","sample-law","Explain this legal requirement accurately.",
      "The applicable rule depends on jurisdiction and effective date.","legal","law-source","b"*64,registry)
    assert any("legal source requires ISO" in error for error in validate_record(row))


def test_canonical_target_inventory_preserves_65_plus_55_contract():
    catalog=inspect_canonical_targets()
    assert catalog["masterbot_count"]==65
    assert catalog["domain_model_count"]==55
    assert catalog["total_independent_targets"]==120
    assert catalog["domain_parameter_target"]==45038208
    assert catalog["training_claim"] is False


def test_content_deduplication_is_domain_independent_and_preserves_lineage():
    registry={"src-a":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"rights:a",
      "reviewed_by":"reviewer","reviewed_at":"2026-12-16"},
      "src-b":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"rights:b",
      "reviewed_by":"reviewer","reviewed_at":"2026-12-16"}}
    first=make_record("finance","loans","Explain a safe repayment schedule.",
      "A repayment schedule lists due dates and amounts.","src-a","finance.py","a"*64,registry)
    second=make_record("advisory","planning","Explain a safe repayment schedule.",
      "A repayment schedule lists due dates and amounts.","src-b","advisory.py","b"*64,registry)
    assert first["content_sha256"]==second["content_sha256"]
    assert first["sample_id"]==second["sample_id"]
    assert first["content_sha256"]==__import__("hashlib").sha256(
      __import__("json").dumps({"schema":"buddy-sft-v1","prompt":"Explain a safe repayment schedule.",
        "answer":"A repayment schedule lists due dates and amounts."},
        ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
