"""Fail-closed immutable model-hub manifest validation.

This validates metadata and injected trust decisions. It does not download,
load, execute or publish model artifacts.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import PurePosixPath
from typing import Any, Callable

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REVISION_RE = re.compile(r"^[0-9a-f]{40}$")
MODEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]{2,180}$")
ALLOWED_FORMATS = {"safetensors", "gguf", "onnx", "tokenizer_json", "config_json", "model_card", "dataset_card", "sbom"}
BLOCKED_SUFFIXES = {".pkl", ".pickle", ".pt", ".pth", ".bin", ".ckpt"}


class ModelManifestError(ValueError):
    """A model manifest failed an immutable trust or safety check."""


def canonical_manifest_bytes(manifest: dict[str, Any]) -> bytes:
    payload = {key: value for key, value in manifest.items() if key != "signature"}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def validate_model_manifest(
    manifest: dict[str, Any],
    *,
    signature_verifier: Callable[[bytes, str, str], bool] | None,
    rights_verifier: Callable[[dict[str, Any]], bool] | None,
) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        raise ModelManifestError("manifest_must_be_object")
    required = {
        "schema", "model_id", "revision", "version", "model_format", "architecture",
        "license", "license_url", "rights_report_id", "visibility", "artifacts",
        "remote_code", "sbom_sha256", "signature",
    }
    if not required.issubset(manifest):
        raise ModelManifestError("manifest_required_fields_missing")
    if manifest.get("schema") != "dreamco.model_hub_manifest.v1":
        raise ModelManifestError("manifest_schema_unsupported")
    if not isinstance(manifest.get("model_id"), str) or not MODEL_ID_RE.fullmatch(manifest["model_id"]):
        raise ModelManifestError("model_id_invalid")
    if not isinstance(manifest.get("revision"), str) or not REVISION_RE.fullmatch(manifest["revision"]):
        raise ModelManifestError("immutable_revision_required")
    if not isinstance(manifest.get("version"), str) or not manifest["version"].strip():
        raise ModelManifestError("semantic_version_required")
    if manifest.get("model_format") not in ALLOWED_FORMATS:
        raise ModelManifestError("model_format_not_allowlisted")
    if manifest.get("remote_code") is not False:
        raise ModelManifestError("remote_code_execution_blocked")
    if manifest.get("visibility") not in {"public", "organization_private", "user_private"}:
        raise ModelManifestError("visibility_invalid")
    if not isinstance(manifest.get("license"), str) or not manifest["license"].strip():
        raise ModelManifestError("license_missing")
    if not isinstance(manifest.get("license_url"), str) or not manifest["license_url"].startswith("https://"):
        raise ModelManifestError("license_url_must_be_https")
    if not isinstance(manifest.get("rights_report_id"), str) or not manifest["rights_report_id"].strip():
        raise ModelManifestError("rights_report_required")
    if not isinstance(manifest.get("sbom_sha256"), str) or not SHA256_RE.fullmatch(manifest["sbom_sha256"]):
        raise ModelManifestError("sbom_hash_invalid")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ModelManifestError("artifacts_required")
    seen_paths: set[str] = set()
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise ModelManifestError("artifact_record_invalid")
        path = artifact.get("path")
        if not isinstance(path, str) or not path or "\\" in path:
            raise ModelManifestError("artifact_path_invalid")
        parsed = PurePosixPath(path)
        if parsed.is_absolute() or any(part in {"", ".", ".."} for part in parsed.parts):
            raise ModelManifestError("artifact_path_traversal_blocked")
        if path in seen_paths:
            raise ModelManifestError("duplicate_artifact_path")
        seen_paths.add(path)
        if artifact.get("format") not in ALLOWED_FORMATS:
            raise ModelManifestError("artifact_format_not_allowlisted")
        if parsed.suffix.lower() in BLOCKED_SUFFIXES:
            raise ModelManifestError("unsafe_pickle_or_legacy_weight_format_blocked")
        if not isinstance(artifact.get("sha256"), str) or not SHA256_RE.fullmatch(artifact["sha256"]):
            raise ModelManifestError("artifact_sha256_invalid")
        size = artifact.get("size_bytes")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ModelManifestError("artifact_size_invalid")

    signature = manifest.get("signature")
    if not isinstance(signature, dict):
        raise ModelManifestError("manifest_signature_missing")
    key_id, value = signature.get("key_id"), signature.get("value")
    if not isinstance(key_id, str) or not key_id.strip() or not isinstance(value, str) or not value.strip():
        raise ModelManifestError("manifest_signature_fields_invalid")
    if not callable(signature_verifier) or signature_verifier(canonical_manifest_bytes(manifest), key_id, value) is not True:
        raise ModelManifestError("manifest_signature_untrusted_or_invalid")
    if not callable(rights_verifier) or rights_verifier(manifest) is not True:
        raise ModelManifestError("model_rights_not_verified")

    digest = hashlib.sha256(canonical_manifest_bytes(manifest)).hexdigest()
    return {
        "status": "MANIFEST_VERIFIED",
        "model_id": manifest["model_id"],
        "revision": manifest["revision"],
        "manifest_sha256": digest,
        "artifact_count": len(artifacts),
        "visibility": manifest["visibility"],
        "remote_code": False,
        "activation_authorized": False,
        "truth_boundary": "Manifest metadata and injected signature/rights decisions passed. Artifact bytes, malware scans, runtime compatibility, download, activation, evaluation and publication remain separate gates.",
    }
