"""Signed four-signal Foundry truth gate; static config is never training evidence."""
from __future__ import annotations
import hashlib, json, math, os, re, socket
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from buddy.training.training_gate import _safe_file, _verify_ed25519, sha256_file

SCHEMA = "dreamco.foundry.runtime-proof.v1"
HEX = re.compile(r"^[a-f0-9]{64}$")

@dataclass(frozen=True)
class ModelTruth:
    model_id: str
    continuously_learning: bool
    trained: bool
    checkpoint_sha256: str | None
    blocking_reasons: tuple[str, ...]

@dataclass(frozen=True)
class FleetLivenessVerdict:
    is_continuously_learning: bool
    active_worker_host: str | None
    heartbeat_age_seconds: float | None
    models_with_verified_checkpoints: int
    models_trained_and_evaluated: int
    fleet_target: int
    blocking_reasons: list[str]
    models: tuple[ModelTruth, ...]
    def to_dict(self) -> dict[str, Any]: return asdict(self)

def _signed(root: Path, payload: str, signature: str, public_key: str, fingerprint: str) -> dict[str, Any]:
    value = _verify_ed25519(_safe_file(root, payload), _safe_file(root, signature),
                            _safe_file(root, public_key), fingerprint)
    if not isinstance(value, dict): raise PermissionError("signed receipt must be an object")
    return value

def _positive_finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value)) and value > 0

def evaluate_foundry_truth(repo_root: Path, max_heartbeat_age_sec: float = 300.0,
                           fleet_target: int = 120, *, model_ids: list[str],
                           now: datetime | None = None, require_local_pid: bool = True) -> FleetLivenessVerdict:
    """Verify signed worker heartbeat, learning receipt, real weight mutation and private-holdout evaluation.

    model_ids must come from the canonical registry. Signatures are Ed25519;
    the trusted worker public-key fingerprint is provisioned outside the workspace.
    """
    if not math.isfinite(max_heartbeat_age_sec) or max_heartbeat_age_sec <= 0 or fleet_target <= 0:
        raise ValueError("heartbeat TTL and fleet target must be positive")
    if len(model_ids) != fleet_target or len(set(model_ids)) != fleet_target or any(
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", x) for x in model_ids
    ): raise ValueError("model_ids must be the exact unique canonical fleet registry")
    root = Path(repo_root).resolve()
    fingerprint = os.environ.get("BUDDY_FOUNDRY_WORKER_PUBLIC_KEY_SHA256", "")
    evaluator_fingerprint = os.environ.get("BUDDY_FOUNDRY_EVALUATOR_PUBLIC_KEY_SHA256", "")
    if not HEX.fullmatch(fingerprint) or not HEX.fullmatch(evaluator_fingerprint): raise PermissionError("trusted worker and independent evaluator key fingerprints must be configured")
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    reasons: list[str] = []; host = None; age = None; heartbeat_ok = False
    try:
        hb = _signed(root, "artifacts/foundry_truth/worker_heartbeat.json",
                     "artifacts/foundry_truth/worker_heartbeat.sig",
                     "artifacts/foundry_truth/worker_public_key.pem", fingerprint)
        host, pid = hb.get("host_id"), hb.get("worker_pid")
        stamp = datetime.fromisoformat(str(hb["timestamp_utc"]).replace("Z", "+00:00"))
        if stamp.tzinfo is None or hb.get("schema") != SCHEMA or not isinstance(host, str) or not host.strip() or isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise ValueError("malformed worker identity")
        age = (now_utc - stamp.astimezone(timezone.utc)).total_seconds()
        if age < -30 or age > max_heartbeat_age_sec: raise ValueError("heartbeat outside active TTL")
        if require_local_pid and host == socket.gethostname(): os.kill(pid, 0)
        heartbeat_ok = True
    except (OSError, ValueError, TypeError, KeyError, PermissionError) as exc:
        reasons.append("invalid_worker_heartbeat:" + str(exc))
    models = []; checkpoint_count = 0; trained_count = 0
    for model_id in model_ids:
        base = "artifacts/telemetry/" + model_id
        model_reasons: list[str] = []; digest = None; checkpoint_ok = False; eval_ok = False
        try:
            rec = _signed(root, base + "/learning_receipt.json", base + "/learning_receipt.sig",
                          base + "/worker_public_key.pem", fingerprint)
            if not heartbeat_ok: raise ValueError("fresh signed worker heartbeat required")
            if rec.get("schema") != SCHEMA or rec.get("model_id") != model_id: raise ValueError("learning receipt identity mismatch")
            if not isinstance(rec.get("tokens_processed"), int) or rec["tokens_processed"] <= 0: raise ValueError("tokens_processed must be positive")
            if not isinstance(rec.get("step_count"), int) or rec["step_count"] <= 0: raise ValueError("step_count must be positive")
            if not isinstance(rec.get("loss"), (int, float)) or not math.isfinite(float(rec["loss"])): raise ValueError("loss must be finite")
            if not _positive_finite(rec.get("gradient_l2_norm")) or not _positive_finite(rec.get("weight_l2_delta")): raise ValueError("gradient and weight delta must be nonzero and finite")
            before, after = rec.get("pre_weights_sha256"), rec.get("post_weights_sha256")
            if not isinstance(before, str) or not HEX.fullmatch(before) or not isinstance(after, str) or not HEX.fullmatch(after) or before == after: raise ValueError("weight hashes must differ and be valid SHA-256")
            if not re.fullmatch(r"[a-f0-9]{40}", str(rec.get("git_sha", ""))): raise ValueError("full git SHA required")
            checkpoint = _safe_file(root, str(rec["checkpoint_path"]))
            digest = sha256_file(checkpoint)
            if digest != after: raise ValueError("checkpoint bytes do not match post-training hash")
            checkpoint_ok = True; checkpoint_count += 1
        except (OSError, ValueError, TypeError, KeyError, PermissionError) as exc:
            model_reasons.append("learning_proof_invalid:" + str(exc))
        if checkpoint_ok:
            try:
                ev = _signed(root, base + "/eval_receipt.json", base + "/eval_receipt.sig",
                             base + "/evaluator_public_key.pem", evaluator_fingerprint)
                if ev.get("schema") != SCHEMA or ev.get("model_id") != model_id or ev.get("evaluated_checkpoint_sha256") != digest: raise ValueError("evaluation does not bind to verified checkpoint")
                if ev.get("independent_holdout_verified") is not True or ev.get("passed_holdout_gate") is not True: raise ValueError("independent private holdout gate did not pass")
                if not HEX.fullmatch(str(ev.get("holdout_sha256", ""))): raise ValueError("private holdout hash missing")
                metrics = ev.get("metrics")
                if not isinstance(metrics, dict) or not metrics or any(not isinstance(v, (int, float)) or not math.isfinite(float(v)) for v in metrics.values()): raise ValueError("evaluation metrics missing or non-finite")
                eval_ok = True; trained_count += 1
            except (OSError, ValueError, TypeError, KeyError, PermissionError) as exc:
                model_reasons.append("evaluation_proof_invalid:" + str(exc))
        models.append(ModelTruth(model_id, bool(heartbeat_ok and checkpoint_ok and eval_ok), bool(checkpoint_ok and eval_ok),
                                 digest if checkpoint_ok else None, tuple(model_reasons)))
    if checkpoint_count == 0: reasons.append("zero_verified_weight_checkpoints")
    if trained_count == 0: reasons.append("zero_independently_evaluated_models")
    return FleetLivenessVerdict(bool(heartbeat_ok and trained_count > 0), host if heartbeat_ok else None,
        round(age, 2) if age is not None else None, checkpoint_count, trained_count,
        fleet_target, reasons, tuple(models))
