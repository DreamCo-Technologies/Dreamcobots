"""Verify an independent Ed25519 attestation bound to exact model and holdout evidence."""
from __future__ import annotations
import base64, hashlib, json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

class AttestationError(ValueError):
    pass

def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate_payload(attestation: dict[str, Any], model: dict[str, Any], benchmark_evidence: dict[str, Any], benchmark_path: Path) -> None:
    if attestation.get("schema") != "dreamco.capability_release_attestation.v1":
        raise AttestationError("unsupported_independent_attestation_schema")
    if attestation.get("reviewer_role") != "INDEPENDENT_EVALUATOR" or not attestation.get("reviewer_id") or not attestation.get("release_approval_id"):
        raise AttestationError("independent_reviewer_identity_and_approval_id_required")
    if attestation.get("approved") is not True:
        raise AttestationError("independent_evaluator_did_not_approve_candidate")
    for key, expected in (
        ("model_id", model.get("model_id")),
        ("model_version", model.get("version")),
        ("checkpoint_sha256", model.get("weights_sha256")),
        ("training_dataset_sha256", model.get("dataset_provenance", {}).get("dataset_sha256")),
        ("holdout_dataset_sha256", benchmark_evidence.get("holdout_dataset_sha256")),
    ):
        if attestation.get(key) != expected:
            raise AttestationError(f"attestation_{key}_does_not_match_candidate_or_benchmark")
    if attestation.get("training_dataset_sha256") == attestation.get("holdout_dataset_sha256"):
        raise AttestationError("training_and_holdout_hashes_must_be_distinct")
    if attestation.get("benchmark_evidence_sha256") != sha256_file(benchmark_path):
        raise AttestationError("attestation_does_not_bind_exact_benchmark_evidence_bytes")
    if benchmark_evidence.get("private_holdout_used_for_training") is not False:
        raise AttestationError("benchmark_evidence_does_not_prove_holdout_isolation")
    expiry = attestation.get("expires_at")
    if not expiry:
        raise AttestationError("attestation_expiry_required")
    try:
        expires = datetime.fromisoformat(str(expiry).replace("Z", "+00:00"))
    except ValueError as exc:
        raise AttestationError("invalid_attestation_expiry") from exc
    if expires.tzinfo is None or expires <= datetime.now(timezone.utc):
        raise AttestationError("independent_attestation_expired_or_timezone_missing")

def verify_attestation(attestation_path: Path, signature_path: Path, public_key_path: Path,
                       model: dict[str, Any], benchmark_evidence: dict[str, Any],
                       benchmark_path: Path) -> dict[str, Any]:
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise RuntimeError("cryptography_is_required_for_release_attestation_verification") from exc
    attestation = json.loads(attestation_path.read_text(encoding="utf-8"))
    if not isinstance(attestation, dict):
        raise AttestationError("attestation_must_be_a_JSON_object")
    validate_payload(attestation, model, benchmark_evidence, benchmark_path)
    public_key = load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(public_key, Ed25519PublicKey):
        raise AttestationError("independent_evaluator_key_must_be_Ed25519")
    signature = base64.b64decode(signature_path.read_text(encoding="ascii").strip(), validate=True)
    canonical = json.dumps(attestation, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    public_key.verify(signature, canonical)
    return {
        "status": "verified",
        "reviewer_id": attestation["reviewer_id"],
        "release_approval_id": attestation["release_approval_id"],
        "attestation_sha256": sha256_file(attestation_path),
        "signature_sha256": sha256_file(signature_path),
        "benchmark_evidence_sha256": attestation["benchmark_evidence_sha256"],
    }
