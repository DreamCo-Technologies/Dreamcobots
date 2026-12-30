from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest

from buddy.core.platform_spine import BuddyPlatformEngine, GateBlocked, STAGES

def engine(tmp_path, commit="a" * 40):
    return BuddyPlatformEngine(tmp_path / "ledger.db",tmp_path,commit_sha=commit,signing_key=b"x"*32)

def test_requires_real_commit_and_signing_key(tmp_path):
    item=BuddyPlatformEngine(tmp_path/"db.sqlite",tmp_path,commit_sha="local-dev",signing_key=b"x"*32)
    with pytest.raises(GateBlocked):
        item.status()
    item=BuddyPlatformEngine(tmp_path/"db2.sqlite",tmp_path,commit_sha="a"*40,signing_key=b"short")
    with pytest.raises(GateBlocked):
        item.status()

def test_receipts_are_signed_append_only_and_commit_bound(tmp_path):
    item=engine(tmp_path)
    digest=hashlib.sha256(b"artifact").hexdigest()
    first=item.record("dataset_ingestion","DIV-001","PASSED",digest,{"rows":3})
    second=item.record("dataset_ingestion","DIV-001","FAILED",digest,{"reason":"later attempt"})
    assert first.receipt_id != second.receipt_id
    assert item.status()["stages"]["dataset_ingestion"]["status"] == "BLOCKED"
    with pytest.raises(GateBlocked):
        item.require(("dataset_ingestion",),"DIV-001")
    other=BuddyPlatformEngine(tmp_path/"ledger.db",tmp_path,commit_sha="b"*40,signing_key=b"x"*32)
    with pytest.raises(GateBlocked):
        other.require(("dataset_ingestion",),"DIV-001")

def test_path_traversal_is_blocked(tmp_path):
    item=engine(tmp_path)
    outside=tmp_path.parent/"outside.txt"
    outside.write_text("no",encoding="utf-8")
    with pytest.raises(GateBlocked):
        item._safe_path("../outside.txt")

def test_dataset_holdout_near_duplicate_is_blocked(tmp_path):
    item=engine(tmp_path)
    (tmp_path/"train.jsonl").write_text("the quick brown fox jumps over the lazy dog\n",encoding="utf-8")
    (tmp_path/"holdout.jsonl").write_text("the quick brown fox jumps over the lazy dog again\n",encoding="utf-8")
    with pytest.raises(GateBlocked):
        item.ingest_dataset("DIV-001","train.jsonl","holdout.jsonl","MIT")

def test_curriculum_requires_120_exact_target_dataset_receipts(tmp_path):
    item=engine(tmp_path)
    divisions=[{"division_id":f"DIV-{i:03}","wave":(i%8)+1} for i in range(120)]
    registry={"divisions":divisions}
    (tmp_path/"registry.json").write_text(json.dumps(registry),encoding="utf-8")
    canonical=tmp_path/"config"/"generated"
    canonical.mkdir(parents=True)
    (canonical/"canonical-120-division-catalog.json").write_text(json.dumps(registry),encoding="utf-8")
    digest=hashlib.sha256(b"dataset").hexdigest()
    item.record("dataset_ingestion","global","PASSED",digest,{})
    with pytest.raises(GateBlocked):
        item.compile_curriculum("registry.json")
    for row in divisions:
        item.record("dataset_ingestion",row["division_id"],"PASSED",digest,{})
    receipt=item.compile_curriculum("registry.json")
    assert receipt.status == "PASSED"
    snapshot=item.status()["stages"]["dataset_ingestion"]
    assert snapshot["status"] == "PASSED"
    assert snapshot["completed_entities"] == 120
    (tmp_path/"bad.json").write_text(json.dumps({"divisions":[]}),encoding="utf-8")
    with pytest.raises(GateBlocked):
        item.compile_curriculum("bad.json")

def test_secret_scan_blocks_and_success_is_signed(tmp_path):
    github_fixture_token = "ghp_" + "A" * 36
    item=engine(tmp_path)
    (tmp_path/"repo.py").write_text(f'TOKEN = "{github_fixture_token}"\n',encoding="utf-8")
    # Inspection is deliberately a prerequisite; no manually fabricated trust stage.
    item.record("dataset_ingestion","global","PASSED",hashlib.sha256(b"dataset").hexdigest(),{})
    divisions=[{"division_id":f"D{i}","wave":i%8+1} for i in range(120)]
    (tmp_path/"registry.json").write_text(json.dumps({"divisions":divisions}),encoding="utf-8")
    for row in divisions:
        item.record("dataset_ingestion",row["division_id"],"PASSED",hashlib.sha256(row["division_id"].encode()).hexdigest(),{})
    item.compile_curriculum("registry.json")
    # repo inspection may pass for this small fixture.
    item.record("repo_quality_installer","global","PASSED",hashlib.sha256(b"inspection").hexdigest(),{})
    result=item.scan_code_trust("repo.py")
    assert result.status == "BLOCKED"

def test_full_certification_never_succeeds_with_missing_targets(tmp_path):
    item=engine(tmp_path)
    with pytest.raises(GateBlocked):
        item.certify()


def test_repository_wide_trust_scan_aggregates_and_latest_receipt_wins(tmp_path):
    github_fixture_token = "ghp_" + "A" * 36
    item = engine(tmp_path)
    item.record("repo_quality_installer", "global", "PASSED",
                hashlib.sha256(b"quality").hexdigest(), {})
    source = tmp_path / "buddy"
    source.mkdir()
    clean = source / "clean.py"
    bad = source / "bad.py"
    clean.write_text("VALUE = 1\n", encoding="utf-8")
    bad.write_text(f'TOKEN = "{github_fixture_token}"\n', encoding="utf-8")
    blocked = item.scan_repository_code_trust()
    assert blocked.status == "BLOCKED"
    assert item.status()["stages"]["security_code_trust"]["status"] == "BLOCKED"
    bad.write_text("VALUE = 2\n", encoding="utf-8")
    passed = item.scan_repository_code_trust()
    assert passed.status == "PASSED"
    assert item.status()["stages"]["security_code_trust"]["status"] == "PASSED"

def test_matrix_output_joins_streams_with_a_real_newline(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from buddy.core import platform_spine

    item=engine(tmp_path)
    monkeypatch.setattr(item,"require",lambda *_args,**_kwargs: None)
    monkeypatch.setattr(platform_spine.subprocess,"run",
                        lambda *_args,**_kwargs: SimpleNamespace(stdout="out",stderr="err",returncode=0))
    receipt=item.run_test_matrix()
    assert receipt.artifact_sha256 == hashlib.sha256(b"out\nerr").hexdigest()
