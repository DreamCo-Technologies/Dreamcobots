"""Production wiring for the authenticated local-first model hub.

The host injects a signed bearer identity, pinned Ed25519 model/publication keys,
a hash-pinned rights registry, and a confined local staging directory. Missing
configuration leaves health live but readiness unavailable; it never falls back
to remote providers or permissive trust callbacks.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from buddy.learning.ollama_runtime import OllamaLocalRuntime
from buddy.models.hub_manifest import canonical_manifest_bytes
from buddy.models.model_hub_service import (
    DownloadTokenSigner,
    ModelCatalog,
    ModelHubError,
    ModelHubWSGI,
    _canonical,
)


def _b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _load_keyring() -> dict[str, dict[str, Any]]:
    raw = os.environ.get("DREAMCO_MODEL_HUB_TRUSTED_KEYS_JSON", "")
    if not raw:
        raise ValueError("trusted_model_keys_not_configured")
    value = json.loads(raw)
    if not isinstance(value, dict) or not value:
        raise ValueError("trusted_model_keyring_invalid")
    result: dict[str, dict[str, Any]] = {}
    for key_id, record in value.items():
        if not isinstance(key_id, str) or not isinstance(record, dict):
            raise ValueError("trusted_model_key_record_invalid")
        encoded = record.get("public_key_base64")
        expected = record.get("sha256")
        roles = record.get("roles")
        if not isinstance(encoded, str) or not isinstance(expected, str) or not isinstance(roles, list):
            raise ValueError("trusted_model_key_record_incomplete")
        public_key = base64.b64decode(encoded, validate=True)
        if len(public_key) != 32 or not hmac.compare_digest(hashlib.sha256(public_key).hexdigest(), expected):
            raise ValueError("trusted_model_key_fingerprint_mismatch")
        Ed25519PublicKey.from_public_bytes(public_key)
        result[key_id] = {"public_key": public_key, "roles": set(roles)}
    return result


def _verify_signature(keyring: dict[str, dict[str, Any]], payload: bytes,
                      key_id: str, signature: str, role: str) -> bool:
    record = keyring.get(key_id)
    if not record or role not in record["roles"]:
        return False
    try:
        Ed25519PublicKey.from_public_bytes(record["public_key"]).verify(
            _b64url_decode(signature), payload
        )
        return True
    except Exception:
        return False


def _rights_registry() -> tuple[dict[str, Any], str]:
    value = os.environ.get("DREAMCO_MODEL_HUB_RIGHTS_REGISTRY", "")
    expected = os.environ.get("DREAMCO_MODEL_HUB_RIGHTS_REGISTRY_SHA256", "")
    if not value or len(expected) != 64:
        raise ValueError("hash_pinned_rights_registry_not_configured")
    path = Path(value)
    if path.is_symlink():
        raise ValueError("rights_registry_must_not_be_symlink")
    path = path.resolve()
    if not path.is_file():
        raise ValueError("rights_registry_file_missing")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if not hmac.compare_digest(actual, expected):
        raise ValueError("rights_registry_sha256_mismatch")
    registry = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(registry, dict) or registry.get("schema") != "dreamco.model_hub_rights_registry.v1":
        raise ValueError("rights_registry_schema_invalid")
    if not isinstance(registry.get("reports"), list):
        raise ValueError("rights_registry_reports_invalid")
    return registry, actual


class _NotConfiguredWSGI:
    def __init__(self, missing: list[str]):
        self.missing = missing

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "/")
        if environ.get("REQUEST_METHOD") == "GET" and path == "/health/live":
            status, body = "200 OK", {"status": "live"}
        else:
            status, body = "503 Service Unavailable", {
                "status": "not_ready",
                "reason": "model_hub_trust_configuration_incomplete",
                "missing_configuration": self.missing,
            }
        encoded = json.dumps(body, sort_keys=True).encode("utf-8")
        start_response(status, [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(encoded))),
            ("Cache-Control", "no-store"),
        ])
        return [encoded]


def create_model_hub_wsgi_app():
    """Build the WSGI app only when all trust inputs are present and verifiable."""
    required = (
        "DREAMCO_MODEL_DOWNLOAD_SIGNING_KEY",
        "DREAMCO_MODEL_HUB_AUTH_KEY",
        "DREAMCO_MODEL_HUB_TRUSTED_KEYS_JSON",
        "DREAMCO_MODEL_HUB_RIGHTS_REGISTRY",
        "DREAMCO_MODEL_HUB_RIGHTS_REGISTRY_SHA256",
        "DREAMCO_MODEL_HUB_STAGING_ROOT",
    )
    missing = [name for name in required if not os.environ.get(name)]
    auth_secret = os.environ.get("DREAMCO_MODEL_HUB_AUTH_KEY", "").encode("utf-8")
    if len(auth_secret) < 32:
        missing.append("DREAMCO_MODEL_HUB_AUTH_KEY_MINIMUM_32_BYTES")
    if missing:
        return _NotConfiguredWSGI(sorted(set(missing)))

    try:
        keyring = _load_keyring()
        rights, _rights_digest = _rights_registry()
        staging_root = Path(os.environ["DREAMCO_MODEL_HUB_STAGING_ROOT"])
        if staging_root.is_symlink():
            raise ValueError("model_staging_root_must_not_be_symlink")
        staging_root = staging_root.resolve()
        if not staging_root.is_dir():
            raise ValueError("model_staging_root_missing")

        catalog = ModelCatalog(
            os.environ.get("DREAMCO_MODEL_HUB_DATABASE", "artifacts/telemetry/model_hub.sqlite3"),
            os.environ.get("DREAMCO_MODEL_HUB_STORAGE_ROOT", "artifacts/model-hub"),
        )
        signer = DownloadTokenSigner.from_env()
        runtime = OllamaLocalRuntime(
            os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"),
            timeout_seconds=30,
        )

        def authenticate(environ: dict[str, Any]) -> dict[str, Any] | None:
            header = str(environ.get("HTTP_AUTHORIZATION", ""))
            if not header.startswith("Bearer "):
                return None
            try:
                encoded, supplied = header[7:].split(".", 1)
                expected = hmac.new(auth_secret, encoded.encode("ascii"), hashlib.sha256).digest()
                if not hmac.compare_digest(_b64url_decode(supplied), expected):
                    return None
                claims = json.loads(_b64url_decode(encoded))
                expires = claims.get("exp")
                subject = claims.get("sub")
                roles = claims.get("roles", [])
                if (not isinstance(expires, int) or expires <= int(time.time())
                        or not isinstance(subject, str) or not subject
                        or not isinstance(roles, list) or any(not isinstance(role, str) for role in roles)
                        or claims.get("aud") != "dreamco-model-hub"):
                    return None
                organization = claims.get("org")
                if organization is not None and not isinstance(organization, str):
                    return None
                return {"subject": subject, "organization_id": organization or "", "roles": roles}
            except Exception:
                return None

        def signature_verifier(payload: bytes, key_id: str, signature: str) -> bool:
            return _verify_signature(keyring, payload, key_id, signature, "model_signing")

        def rights_verifier(manifest: dict[str, Any]) -> bool:
            report_id = manifest.get("rights_report_id")
            report = next((item for item in rights["reports"]
                           if isinstance(item, dict) and item.get("report_id") == report_id), None)
            if not report or report.get("status") != "APPROVED":
                return False
            if report.get("model_id") != manifest.get("model_id") or report.get("license") != manifest.get("license"):
                return False
            expected_hashes = sorted(item.get("sha256") for item in manifest.get("artifacts", []))
            approved_hashes = sorted(report.get("artifact_sha256s") or [])
            return expected_hashes == approved_hashes and bool(expected_hashes)

        def publication_verifier(manifest: dict[str, Any]) -> bool:
            approval = manifest.get("publication_approval")
            if not isinstance(approval, dict):
                return False
            required_fields = {
                "model_id", "revision", "manifest_sha256", "approver",
                "expires_at", "nonce", "key_id", "signature",
            }
            if set(approval) != required_fields:
                return False
            if (approval.get("model_id") != manifest.get("model_id")
                    or approval.get("revision") != manifest.get("revision")
                    or not isinstance(approval.get("approver"), str) or not approval["approver"]
                    or not isinstance(approval.get("nonce"), str) or len(approval["nonce"]) < 16
                    or not isinstance(approval.get("expires_at"), int)
                    or approval["expires_at"] <= int(time.time())):
                return False
            unsigned_manifest = dict(manifest)
            unsigned_manifest.pop("publication_approval", None)
            expected_manifest_hash = hashlib.sha256(canonical_manifest_bytes(unsigned_manifest)).hexdigest()
            if not hmac.compare_digest(str(approval.get("manifest_sha256", "")), expected_manifest_hash):
                return False
            unsigned_approval = {key: value for key, value in approval.items() if key != "signature"}
            return _verify_signature(
                keyring, _canonical(unsigned_approval), str(approval["key_id"]),
                str(approval["signature"]), "model_publication",
            )

        def register_model(manifest: dict[str, Any], artifact_sources: dict[str, str],
                           principal: dict[str, Any]) -> dict[str, Any]:
            prepared: dict[str, Path] = {}
            for artifact_path, relative_source in artifact_sources.items():
                source_input = Path(relative_source)
                if source_input.is_absolute() or source_input.is_symlink():
                    raise ModelHubError("staged_artifact_path_must_be_relative_regular_file")
                source = (staging_root / source_input).resolve()
                if staging_root not in source.parents or not source.is_file():
                    raise ModelHubError("staged_artifact_path_escape_or_missing")
                prepared[artifact_path] = source
            return catalog.register(
                manifest, prepared, principal=principal,
                signature_verifier=signature_verifier,
                rights_verifier=rights_verifier,
                publication_verifier=publication_verifier,
            )

        return ModelHubWSGI(catalog, signer, runtime, authenticate, register_model=register_model)
    except Exception as exc:
        # Do not expose exception text: it may contain paths or configuration details.
        return _NotConfiguredWSGI([f"model_hub_initialization_failed:{type(exc).__name__}"])
