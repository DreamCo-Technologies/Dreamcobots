"""Adversarial tests for signed four-domain evidence."""
import hashlib, json, subprocess
from datetime import datetime, timezone
from pathlib import Path
import pytest
from evidence.ledger.four_domain_gate import EvidenceGateError, FourDomainEvidenceGate, REQUIRED_DOMAINS, REQUIRED_ARTIFACTS

SHA="f"*40
KEY="unit-test-key-with-more-than-thirty-two-bytes"
NOW=datetime.now(timezone.utc)

@pytest.fixture
def artifacts(tmp_path):
    root=tmp_path/"evidence"/"artifacts"; root.mkdir(parents=True)
    weights=root/"weights.safetensors"; weights.write_bytes(b"checkpoint-bytes")
    wh=hashlib.sha256(weights.read_bytes()).hexdigest()
    values={
      "training_metrics.json":{"loss_history":[2.0,1.0,.4],"steps_completed":3,"weights_provenance_sha256":wh,"train_prompt_sha256":[hashlib.sha256(b"train").hexdigest()]},
      "tokenizer.json":{"model":{"vocab":{"a":0}}},
      "holdout_eval.json":{"overlap_count":0,"pass_at_1":.8,"holdout_prompt_sha256":[hashlib.sha256(b"holdout").hexdigest()]},
      "sandbox_execution.json":{"adapter_mode":"local_checkpoint","used_mock_adapter":False,"traces_executed":2,"checkpoint_sha256":wh},
      "memory_profile.json":{"peak_ram_mb":400,"hardware_budget_mb":1024,"p50_latency_ms":10,"p95_latency_ms":25},
      "connector_health.json":{"source_mode":"live","used_cached_fixture":False,"http_status":200},
      "auth_scope_audit.json":{"auth_verified":True,"credential_valid":True,"required_scopes":["read:data"],"granted_scopes":["read:data"]},
      "freshness_watermark.json":{"records_ingested":10,"watermark_utc":NOW.isoformat()},
      "deployment_manifest.json":{"commit_sha":SHA,"environment":"staging","owner":"test"},
      "rollback_drill.json":{"commit_sha":SHA,"restore_verified":True,"drill_id":"drill-1"},
      "sbom.cyclonedx.json":{"bomFormat":"CycloneDX","components":[],"critical_vulnerabilities":0,"secret_scan_hits":0,"license_scan_passed":True},
      "grype.json":{"descriptor":{"name":"grype","version":"0.124.0"},"source":{"type":"sbom"},"matches":[]},
    }
    for name,obj in values.items(): (root/name).write_text(json.dumps(obj))
    (root/"unit_test_report.xml").write_text('<testsuite tests="3" failures="0" errors="0" skipped="0"/>')
    return root

@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(subprocess,"check_output",lambda *a,**k:"")
    return FourDomainEvidenceGate("evidence/ledger",signing_key=KEY,now=NOW)

def files(root,domain): return {n:root/n for n in REQUIRED_ARTIFACTS[domain]}
def record_all(g,root):
    for d in REQUIRED_DOMAINS: g.record_receipt(d,SHA,files(root,d))

def test_missing_manifest_blocks(setup):
    with pytest.raises(EvidenceGateError,match="Missing signed evidence"): setup.assert_production_ready(SHA)

def test_all_four_signed_receipts_and_manifest_verify(setup,artifacts):
    record_all(setup,artifacts)
    result=setup.assert_production_ready(SHA)
    assert result["production_ready"] is True
    assert set(result["domains"])==set(REQUIRED_DOMAINS)
    manifest=json.loads(Path("evidence/manifest.json").read_text())
    assert set(manifest["receipts"])==set(REQUIRED_DOMAINS)

def test_three_domains_block(setup,artifacts):
    for d in REQUIRED_DOMAINS[:-1]: setup.record_receipt(d,SHA,files(artifacts,d))
    with pytest.raises(EvidenceGateError,match="Missing receipt.*operational_receipts"): setup.assert_production_ready(SHA)

def test_tampered_receipt_blocks(setup,artifacts):
    record_all(setup,artifacts); p=Path("evidence/ledger/specialist_runtime_receipt.json")
    x=json.loads(p.read_text()); x["metrics"]["passed_tests"]=999; p.write_text(json.dumps(x))
    with pytest.raises(EvidenceGateError,match="Manifest digest mismatch"): setup.assert_production_ready(SHA)

def test_changed_artifact_blocks(setup,artifacts):
    record_all(setup,artifacts); (Path("evidence/artifacts")/"memory_profile.json").write_text("{}")
    with pytest.raises(EvidenceGateError,match="Artifact changed"): setup.assert_production_ready(SHA)

def test_holdout_overlap_blocks(setup,artifacts):
    train=json.loads((artifacts/"training_metrics.json").read_text()); hold=json.loads((artifacts/"holdout_eval.json").read_text())
    hold["holdout_prompt_sha256"]=train["train_prompt_sha256"]; (artifacts/"holdout_eval.json").write_text(json.dumps(hold))
    with pytest.raises(EvidenceGateError,match="contamination"): setup.record_receipt("benchmarks_and_training",SHA,files(artifacts,"benchmarks_and_training"))

def test_mock_runtime_blocks(setup,artifacts):
    run=json.loads((artifacts/"sandbox_execution.json").read_text()); run["adapter_mode"]="mock"; (artifacts/"sandbox_execution.json").write_text(json.dumps(run))
    with pytest.raises(EvidenceGateError,match="local checkpoint"): setup.record_receipt("specialist_runtime",SHA,files(artifacts,"specialist_runtime"))

def test_cached_connector_blocks(setup,artifacts):
    h=json.loads((artifacts/"connector_health.json").read_text()); h["used_cached_fixture"]=True; (artifacts/"connector_health.json").write_text(json.dumps(h))
    with pytest.raises(EvidenceGateError,match="live endpoint"): setup.record_receipt("live_data_connections",SHA,files(artifacts,"live_data_connections"))

def test_missing_grype_report_blocks(setup,artifacts):
    (artifacts/"grype.json").unlink()
    with pytest.raises(EvidenceGateError,match="exact required artifact set missing"):
        setup.record_receipt("operational_receipts",SHA,files(artifacts,"operational_receipts"))

def test_grype_high_vulnerability_blocks(setup,artifacts):
    report=json.loads((artifacts/"grype.json").read_text())
    report["matches"]=[{"vulnerability":{"id":"CVE-TEST","severity":"High"}}]
    (artifacts/"grype.json").write_text(json.dumps(report))
    with pytest.raises(EvidenceGateError,match="Grype high or critical vulnerabilities"):
        setup.record_receipt("operational_receipts",SHA,files(artifacts,"operational_receipts"))

def test_grype_critical_vulnerability_blocks(setup,artifacts):
    report=json.loads((artifacts/"grype.json").read_text())
    report["matches"]=[{"vulnerability":{"id":"CVE-TEST","severity":"Critical"}}]
    (artifacts/"grype.json").write_text(json.dumps(report))
    with pytest.raises(EvidenceGateError,match="Grype high or critical vulnerabilities"):
        setup.record_receipt("operational_receipts",SHA,files(artifacts,"operational_receipts"))

def test_dirty_workspace_blocks(setup,artifacts,monkeypatch):
    monkeypatch.setattr(subprocess,"check_output",lambda *a,**k:"?? untracked.txt")
    with pytest.raises(EvidenceGateError,match="dirty"): setup.record_receipt("operational_receipts",SHA,files(artifacts,"operational_receipts"))

def test_stale_sha_blocks(setup,artifacts):
    record_all(setup,artifacts)
    with pytest.raises(EvidenceGateError,match="Manifest stale"): setup.assert_production_ready("0"*40)

def test_signing_key_required(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(EvidenceGateError,match="32 bytes"): FourDomainEvidenceGate(signing_key="short")

def test_http_503_blocks(setup,artifacts):
    h=json.loads((artifacts/"connector_health.json").read_text()); h["http_status"]=503; (artifacts/"connector_health.json").write_text(json.dumps(h))
    with pytest.raises(EvidenceGateError,match="live endpoint"): setup.record_receipt("live_data_connections",SHA,files(artifacts,"live_data_connections"))


def test_cli_collector_handoff_to_buddy_ledger(tmp_path, artifacts, monkeypatch):
    import sys
    from scripts import collect_domain_evidence
    from buddy.evidence.ledger import BuddyEvidenceLedger

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BUDDY_EVIDENCE_SIGNING_KEY", KEY)
    monkeypatch.setattr(subprocess, "check_output", lambda *args, **kwargs: "")
    monkeypatch.setattr(sys, "argv", [
        "collect_domain_evidence.py", "--domain", "all",
        "--artifacts-dir", str(artifacts),
        "--ledger-dir", str(tmp_path / "evidence" / "ledger"),
        "--commit-sha", SHA, "--verify",
    ])
    assert collect_domain_evidence.main() == 0
    ledger = BuddyEvidenceLedger(
        ledger_dir=str(tmp_path / "evidence" / "ledger"), signing_key=KEY
    )
    report = ledger.assert_production_ready(SHA)
    assert report["production_ready"] is True
    assert set(report["domains"]) == set(REQUIRED_DOMAINS)
