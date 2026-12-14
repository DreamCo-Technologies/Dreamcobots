"""Atomic evidence artifact producers.

This module records measurements supplied by real pipeline runners. It never
manufactures a passing result, credential, checkpoint, test report, or rollback.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping


class EvidenceArtifactError(RuntimeError):
    """An evidence artifact cannot be produced from authentic inputs."""


class EvidenceArtifactEmitter:
    def __init__(self, artifacts_dir: str | Path = "evidence/artifacts"):
        self.artifacts_dir = Path(artifacts_dir)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def _atomic_write_json(self, name: str, payload: Mapping[str, Any]) -> Path:
        target = self.artifacts_dir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, sort_keys=True, indent=2, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, target)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
        return target

    @staticmethod
    def _sha256_file(path: Path) -> str:
        if not path.is_file() or path.stat().st_size == 0:
            raise FileNotFoundError(f"missing weights or evidence file: {path}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _hashes(values: Iterable[str]) -> list[str]:
        result = []
        for value in values:
            if not isinstance(value, str) or not value:
                raise EvidenceArtifactError("Prompt inventory entries must be non-empty strings or pre-hashed SHA-256 values.")
            result.append(value if len(value) == 64 and all(c in "0123456789abcdef" for c in value) else hashlib.sha256(value.encode("utf-8")).hexdigest())
        return sorted(set(result))

    def emit_training_and_eval(
        self, *, model_id: str, loss_history: list[float], weights_path: str | Path,
        tokenizer_path: str | Path, train_prompt_hashes: Iterable[str],
        holdout_prompt_hashes: Iterable[str], holdout_pass_at_1: float,
        steps_completed: int,
    ) -> dict[str, Path]:
        weights_src, tokenizer_src = Path(weights_path), Path(tokenizer_path)
        weights_hash = self._sha256_file(weights_src)
        self._sha256_file(tokenizer_src)
        if not model_id or len(loss_history) < 2 or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0 for x in loss_history):
            raise EvidenceArtifactError("Real model identity and at least two finite non-negative loss measurements are required.")
        if isinstance(steps_completed, bool) or not isinstance(steps_completed, int) or steps_completed < len(loss_history):
            raise EvidenceArtifactError("steps_completed must cover the supplied observed loss history.")
        if loss_history[-1] >= loss_history[0]:
            raise EvidenceArtifactError("Observed training loss did not decrease.")
        if isinstance(holdout_pass_at_1, bool) or not isinstance(holdout_pass_at_1, (int, float)) or not math.isfinite(holdout_pass_at_1) or not 0 <= holdout_pass_at_1 <= 1:
            raise EvidenceArtifactError("Holdout pass@1 must be an observed score in [0, 1].")
        train, holdout = self._hashes(train_prompt_hashes), self._hashes(holdout_prompt_hashes)
        overlap = sorted(set(train) & set(holdout))
        weights_out = self.artifacts_dir / "weights.safetensors"
        fd, temp_name = tempfile.mkstemp(prefix=".weights.", suffix=".tmp", dir=self.artifacts_dir)
        os.close(fd)
        try:
            shutil.copyfile(weights_src, temp_name)
            with open(temp_name, "rb") as stream:
                os.fsync(stream.fileno())
            os.replace(temp_name, weights_out)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
        tokenizer_out = self.artifacts_dir / "tokenizer.json"
        fd, temp_name = tempfile.mkstemp(prefix=".tokenizer.", suffix=".tmp", dir=self.artifacts_dir)
        os.close(fd)
        try:
            shutil.copyfile(tokenizer_src, temp_name)
            os.replace(temp_name, tokenizer_out)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
        metrics = self._atomic_write_json("training_metrics.json", {
            "model_id": model_id, "loss_history": [float(x) for x in loss_history],
            "initial_loss": float(loss_history[0]), "final_loss": float(loss_history[-1]),
            "steps_completed": int(steps_completed), "weights_provenance_sha256": weights_hash,
            "train_prompt_sha256": train,
        })
        holdout_path = self._atomic_write_json("holdout_eval.json", {
            "pass_at_1": float(holdout_pass_at_1), "overlap_count": len(overlap),
            "overlap_sha256": overlap, "holdout_size": len(holdout),
            "holdout_prompt_sha256": holdout,
        })
        return {"weights": weights_out, "tokenizer": tokenizer_out, "training_metrics": metrics, "holdout_eval": holdout_path}

    def emit_specialist_runtime(
        self, *, specialist_name: str, adapter_mode: str, latencies_ms: list[float],
        peak_ram_mb: float, hardware_budget_mb: float, checkpoint_path: str | Path,
        traces_executed: int, junit_report_path: str | Path,
        sample_outputs: list[Mapping[str, str]] | None = None,
    ) -> dict[str, Path]:
        checkpoint = Path(checkpoint_path)
        checkpoint_hash = self._sha256_file(checkpoint)
        junit = Path(junit_report_path)
        if not junit.is_file() or junit.stat().st_size == 0:
            raise FileNotFoundError(f"missing JUnit report: {junit}")
        if adapter_mode != "local_checkpoint":
            raise EvidenceArtifactError("Only an explicitly selected local checkpoint may produce runtime evidence.")
        if not specialist_name or isinstance(traces_executed, bool) or not isinstance(traces_executed, int) or traces_executed < 1 or not latencies_ms or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0 for x in latencies_ms):
            raise EvidenceArtifactError("Measured specialist identity, traces, and positive latency samples are required.")
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (peak_ram_mb, hardware_budget_mb)) or peak_ram_mb <= 0 or hardware_budget_mb <= 0 or peak_ram_mb > hardware_budget_mb:
            raise EvidenceArtifactError("Measured peak RAM must be positive and within the declared hardware budget.")
        ordered = sorted(float(x) for x in latencies_ms)
        p95 = ordered[max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))]
        p50 = ordered[max(0, math.ceil(0.50 * len(ordered)) - 1)]
        samples = []
        for item in (sample_outputs or [])[:5]:
            prompt = item.get("prompt", "")
            output = item.get("output", "")
            if not isinstance(prompt, str) or not isinstance(output, str):
                raise EvidenceArtifactError("Runtime trace prompt/output samples must be strings.")
            samples.append({
                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                "output_sha256": hashlib.sha256(output.encode()).hexdigest(),
            })
        sandbox = self._atomic_write_json("sandbox_execution.json", {
            "specialist_name": specialist_name, "adapter_mode": adapter_mode,
            "used_mock_adapter": False, "checkpoint_sha256": checkpoint_hash,
            "traces_executed": int(traces_executed), "sample_outputs": samples,
            "captured_utc": datetime.now(timezone.utc).isoformat(),
        })
        memory = self._atomic_write_json("memory_profile.json", {
            "peak_ram_mb": float(peak_ram_mb), "hardware_budget_mb": float(hardware_budget_mb),
            "p50_latency_ms": p50, "p95_latency_ms": p95,
            "latency_sample_count": len(ordered),
        })
        junit_out = self.artifacts_dir / "unit_test_report.xml"
        shutil.copyfile(junit, junit_out)
        return {"sandbox_execution": sandbox, "memory_profile": memory, "unit_test_report": junit_out}

    def emit_live_data_ingestion(
        self, *, connector_name: str, endpoint_url: str, is_live_source: bool,
        auth_verified: bool, credential_valid: bool, required_scopes: list[str],
        granted_scopes: list[str], http_status: int, records_ingested: int,
        watermark_utc: str,
    ) -> dict[str, Path]:
        if not connector_name or not endpoint_url.startswith("https://"):
            raise EvidenceArtifactError("Connector name and HTTPS endpoint are required.")
        if type(is_live_source) is not bool or type(auth_verified) is not bool or type(credential_valid) is not bool:
            raise EvidenceArtifactError("Connector live/authentication flags must be explicit booleans.")
        if isinstance(http_status, bool) or not isinstance(http_status, int) or isinstance(records_ingested, bool) or not isinstance(records_ingested, int):
            raise EvidenceArtifactError("Connector HTTP status and ingested record count must be measured integers.")
        if not isinstance(required_scopes, list) or not isinstance(granted_scopes, list) or any(not isinstance(x, str) or not x.strip() for x in required_scopes + granted_scopes):
            raise EvidenceArtifactError("Connector scopes must be explicit non-empty strings.")
        live = is_live_source
        health = self._atomic_write_json("connector_health.json", {
            "connector_name": connector_name, "endpoint_url": endpoint_url,
            "source_mode": "live" if live else "fixture",
            "used_cached_fixture": not live, "http_status": int(http_status),
            "status": "healthy" if live and 200 <= http_status < 300 else "degraded",
        })
        auth = self._atomic_write_json("auth_scope_audit.json", {
            "auth_verified": bool(auth_verified), "credential_valid": bool(credential_valid),
            "required_scopes": sorted(set(required_scopes)),
            "granted_scopes": sorted(set(granted_scopes)),
        })
        freshness = self._atomic_write_json("freshness_watermark.json", {
            "records_ingested": int(records_ingested), "watermark_utc": watermark_utc,
        })
        return {"connector_health": health, "auth_scope_audit": auth, "freshness_watermark": freshness}

    def emit_operational_artifacts(
        self, *, deployment_manifest_path: str | Path, rollback_drill_path: str | Path,
        sbom_path: str | Path,
    ) -> dict[str, Path]:
        sources = {
            "deployment_manifest.json": Path(deployment_manifest_path),
            "rollback_drill.json": Path(rollback_drill_path),
            "sbom.cyclonedx.json": Path(sbom_path),
        }
        outputs = {}
        for name, source in sources.items():
            self._sha256_file(source)
            target = self.artifacts_dir / name
            fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=self.artifacts_dir)
            os.close(fd)
            try:
                shutil.copyfile(source, temp_name)
                os.replace(temp_name, target)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)
            outputs[name.removesuffix(".json").replace(".", "_")] = target
        return outputs
