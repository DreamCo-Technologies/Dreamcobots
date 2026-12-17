import json
from pathlib import Path
from scripts.compile_master_bootcamp_jsonl import compile_master_dataset, deduplicate_records, deterministic_splits, find_near_duplicate_pairs, inspect_canonical_targets, make_record, scan_sensitive_text, validate_record


def test_compilation_is_reproducible_and_receipted(tmp_path: Path):
    out=tmp_path/"curriculum.jsonl"; receipt=tmp_path/"receipt.json"; review=tmp_path/"review.jsonl"
    first=compile_master_dataset(out,receipt,review,tmp_path/"missing-registry.json")
    raw=out.read_bytes()
    second=compile_master_dataset(out,receipt,review,tmp_path/"missing-registry.json")
    assert out.read_bytes()==raw
    assert first["output_sha256"]==second["output_sha256"]
    assert len(first["output_sha256"])==64
    assert len(first["compiler_sha256"])==64
    assert first["output_file"]==str(out)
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
      "reviewed_by":"authorized-reviewer","reviewed_at":"2026-12-16","ownership_claim":"DreamCo proprietary","license":"internal","training_permission":True}}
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
    unique,duplicates=deduplicate_records([first,second])
    assert len(unique)==1
    assert duplicates==1
    merged=next(iter(unique.values()))
    assert merged["domain_tags"]==["advisory","finance"]
    assert len(merged["source_lineage"])==2


def test_sensitive_data_scan_detects_email_phone_and_common_secrets():
    synthetic_token = "sk-" + ("abcd" * 8)
    findings=scan_sensitive_text(f"Contact learner@example.com or 608-555-0100; token {synthetic_token}")
    assert "possible_email_address" in findings
    assert "possible_phone_number" in findings
    assert "possible_secret_or_private_key" in findings


def test_near_duplicate_prompts_are_detected_for_review():
    registry={"src":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"rights:near",
      "reviewed_by":"reviewer","reviewed_at":"2026-12-16"}}
    first=make_record("engineering","review","Explain the complete production readiness process for validating a software release with reproducible tests and documented evidence.",
      "Review the build, tests, security controls, and release evidence.","src","engineering.py","c"*64,registry)
    second=make_record("engineering","review","Explain the complete production readiness process for validating a software release with reproducible tests and documented results.",
      "Review the build, tests, security controls, and release evidence.","src","engineering.py","c"*64,registry)
    pairs=find_near_duplicate_pairs([first,second])
    assert len(pairs)==1
    assert pairs[0][2]>=0.92


def test_deterministic_train_validation_test_split_is_reproducible(tmp_path: Path):
    registry={"src":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"rights:split",
      "reviewed_by":"reviewer","reviewed_at":"2026-12-16"}}
    rows=[]
    for i in range(100):
        rows.append(make_record("testing",f"split-{i//10}",f"Explain dataset split strategy number {i} in detail.",
          f"Split strategy {i} assigns examples deterministically by content hash.","src",f"record-{i}.py",f"{i:064x}",registry))
    first=deterministic_splits(rows,tmp_path/"splits-a")
    second=deterministic_splits(rows,tmp_path/"splits-b")
    assert first==second
    assert sum(first["counts"].values())==100
    assert first["counts"]["train"]>first["counts"]["validation"]>0
    assert first["private_holdout_included"] is False
    assert first["strategy"]=="deterministic_grouped_greedy_80_10_10_v1"
    assert first["counts"]=={"train":80,"validation":10,"test":10}
    assert first["group_counts"]=={"total":10,"train":8,"validation":1,"test":1}
    assert len(list((tmp_path/"splits-a").glob("*.jsonl")))==3


def test_grouped_split_fails_closed_when_three_independent_groups_do_not_exist(tmp_path: Path):
    registry={"src":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"rights:single-group",
      "reviewed_by":"reviewer","reviewed_at":"2026-12-16"}}
    rows=[]
    for i in range(8):
        rows.append(make_record("testing","one-group",f"Explain isolated split case {i} in detail.",
          f"Isolated split case {i} keeps related examples together.", "src", f"record-{i}.py",
          f"{i:064x}", registry))
    result=deterministic_splits(rows,tmp_path/"blocked-splits")
    assert result["status"]=="BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS"
    assert result["counts"]=={"train":0,"validation":0,"test":0}
    assert result["private_holdout_included"] is False
    assert all((tmp_path/"blocked-splits"/f"{name}.jsonl").read_bytes()==b""
      for name in ("train","validation","test"))
 

def test_approved_ownership_without_explicit_training_permission_is_quarantined():
    registry={"src":{"rights_status":"APPROVED_PROPRIETARY","evidence_ref":"review:123",
      "reviewed_by":"authorized-reviewer","reviewed_at":"2026-12-16",
      "ownership_claim":"DreamCo proprietary","license":"internal",
      "training_permission":False}}
    row=make_record("test","unit","Explain an explicit training permission gate.",
      "Training permission must be independently recorded.","src","tests/fixture.py","d"*64,registry)
    assert row["rights"]["rights_status"]=="UNVERIFIED"
    assert row["rights"]["training_permission"] is False
    errors=validate_record(row)
    assert "source rights not approved" in errors
    assert "explicit training permission missing" in errors
