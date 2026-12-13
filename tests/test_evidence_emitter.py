"""Offline tests for atomic, measured evidence artifact emission.

Fixtures in this module are synthetic and are never accepted as live production
evidence. The production gate independently validates domain provenance.
"""
import hashlib
import json
from pathlib import Path

import pytest

from buddy.evidence.emitter import EvidenceArtifactEmitter, EvidenceArtifactError


def _hash_set(items: list[str]) -> set[str]:
    return {hashlib.sha256(item.encode("utf-8")).hexdigest() for item in items}


@pytest.fixture
def emitter(tmp_path: Path) -> EvidenceArtifactEmitter:
    return EvidenceArtifactEmitter(artifacts_dir=tmp_path / "artifacts")


def test_atomic_write_leaves_no_temp_files(emitter: EvidenceArtifactEmitter):
    out = emitter._atomic_write_json("sample.json", {"ok": True, "count": 7})
    assert json.loads(out.read_text(encoding="utf-8")) == {"ok": True, "count": 7}
    assert list(emitter.artifacts_dir.glob("*.tmp")) == []
    assert list(emitter.artifacts_dir.glob(".*.tmp")) == []


def test_training_rejects_missing_or_empty_weights_and_tokenizer(emitter, tmp_path):
    tokenizer = tmp_path / "tokenizer.json"
    tokenizer.write_text('{"vocab":{}}')
    common = dict(model_id="buddy-45m", loss_history=[2.1, 0.5],
                  tokenizer_path=tokenizer, train_prompt_hashes=_hash_set(["p1"]),
                  holdout_prompt_hashes=_hash_set(["p2"]), holdout_pass_at_1=0.75,
                  steps_completed=2)
    with pytest.raises(FileNotFoundError, match="missing weights"):
        emitter.emit_training_and_eval(weights_path=tmp_path / "missing.safetensors", **common)
    empty = tmp_path / "empty.safetensors"
    empty.write_bytes(b"")
    with pytest.raises(FileNotFoundError, match="missing weights"):
        emitter.emit_training_and_eval(weights_path=empty, **common)


def test_training_hashes_exact_overlap_and_copies_real_artifacts(emitter, tmp_path):
    weights = tmp_path / "adapter.safetensors"
    weights.write_bytes(b"checkpoint-bytes")
    tokenizer = tmp_path / "tokenizer.json"
    tokenizer.write_text('{"model":{"vocab":{"x":0}}}')
    paths = emitter.emit_training_and_eval(
        model_id="buddy-45m-v2", loss_history=[2.4567891, 1.1234567, 0.3456789],
        weights_path=weights, tokenizer_path=tokenizer,
        train_prompt_hashes=_hash_set(["prompt_a", "leaked_prompt"]),
        holdout_prompt_hashes=_hash_set(["prompt_c", "leaked_prompt"]),
        holdout_pass_at_1=0.825, steps_completed=3,
    )
    assert paths["weights"].read_bytes() == weights.read_bytes()
    assert paths["tokenizer"].read_bytes() == tokenizer.read_bytes()
    training = json.loads(paths["training_metrics"].read_text())
    holdout = json.loads(paths["holdout_eval"].read_text())
    assert training["initial_loss"] == 2.4567891
    assert training["final_loss"] == 0.3456789
    assert training["steps_completed"] == 3
    assert holdout["overlap_count"] == 1
    assert holdout["holdout_size"] == 2
    assert holdout["pass_at_1"] == 0.825


def test_runtime_computes_nearest_rank_p95_and_redacts_samples(emitter, tmp_path):
    checkpoint = tmp_path / "specialist.safetensors"
    checkpoint.write_bytes(b"local-checkpoint")
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite tests="3" failures="0" errors="0" skipped="0"/>')
    paths = emitter.emit_specialist_runtime(
        specialist_name="python-coder-45m", adapter_mode="local_checkpoint",
        latencies_ms=[float(i) for i in range(1, 101)],
        peak_ram_mb=512.5, hardware_budget_mb=1024,
        checkpoint_path=checkpoint, traces_executed=12, junit_report_path=junit,
        sample_outputs=[{"prompt": f"q{i}", "output": f"a{i}"} for i in range(12)],
    )
    sandbox = json.loads(paths["sandbox_execution"].read_text())
    memory = json.loads(paths["memory_profile"].read_text())
    assert sandbox["used_mock_adapter"] is False
    assert sandbox["traces_executed"] == 12
    assert len(sandbox["sample_outputs"]) == 5
    assert "prompt" not in sandbox["sample_outputs"][0]
    assert memory["p95_latency_ms"] == 95.0
    assert memory["peak_ram_mb"] == 512.5
    assert paths["unit_test_report"].read_text() == junit.read_text()


def test_runtime_refuses_mock_or_unmeasured_memory(emitter, tmp_path):
    checkpoint = tmp_path / "checkpoint.safetensors"
    checkpoint.write_bytes(b"weights")
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite tests="1" failures="0"/>')
    with pytest.raises(EvidenceArtifactError, match="local checkpoint"):
        emitter.emit_specialist_runtime(
            specialist_name="coder", adapter_mode="mock", latencies_ms=[1],
            peak_ram_mb=1, hardware_budget_mb=10, checkpoint_path=checkpoint,
            traces_executed=1, junit_report_path=junit,
        )


def test_fixture_connector_is_explicitly_degraded(emitter):
    paths = emitter.emit_live_data_ingestion(
        connector_name="offline-fixture", endpoint_url="https://example.invalid",
        is_live_source=False, auth_verified=False, credential_valid=False,
        required_scopes=["read:data"], granted_scopes=[],
        http_status=200, records_ingested=0,
        watermark_utc="2026-12-13T00:00:00+00:00",
    )
    health = json.loads(paths["connector_health"].read_text())
    assert health["source_mode"] == "fixture"
    assert health["used_cached_fixture"] is True
    assert health["status"] == "degraded"


def test_operational_artifacts_require_real_source_files(emitter, tmp_path):
    deployment = tmp_path / "deployment.json"
    rollback = tmp_path / "rollback.json"
    sbom = tmp_path / "sbom.json"
    deployment.write_text('{"environment":"staging","owner":"test","commit_sha":"' + "a" * 40 + '"}')
    rollback.write_text('{"restore_verified":true,"drill_id":"test-drill","commit_sha":"' + "a" * 40 + '"}')
    sbom.write_text('{"bomFormat":"CycloneDX","components":[]}')
    result = emitter.emit_operational_artifacts(
        deployment_manifest_path=deployment, rollback_drill_path=rollback, sbom_path=sbom,
    )
    assert result["deployment_manifest"].read_text() == deployment.read_text()
    assert result["rollback_drill"].read_text() == rollback.read_text()
    assert result["sbom_cyclonedx"].read_text() == sbom.read_text()
