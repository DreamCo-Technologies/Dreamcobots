from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[2]
VERIFIER = ROOT / "scripts" / "fetch_and_verify_weights.py"


def _canonical(document):
    unsigned = {key: value for key, value in document.items() if key != "signature"}
    return json.dumps(
        unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def _signed_lock(tmp_path):
    model_root = tmp_path / "models"
    weights = model_root / "weights"
    weights.mkdir(parents=True)
    checkpoint = weights / "model.safetensors"
    checkpoint.write_bytes(b"safe test checkpoint bytes")

    private = Ed25519PrivateKey.generate()
    public_pem = (
        private.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    document = {
        "schema_version": 1,
        "signing_key_id": "dreamco-test-lock-key-1",
        "models": [
            {
                "repo_id": "dreamco/test-model",
                "revision": "a" * 40,
                "license_review": {
                    "reviewed_by": "test-owner",
                    "reviewed_at": "2026-12-01T00:00:00Z",
                    "license_identifier": "Apache-2.0",
                    "source_url": "https://huggingface.co/dreamco/test-model/blob/"
                    + ("a" * 40)
                    + "/LICENSE",
                    "commercial_use_approved": True,
                },
                "files": [
                    {
                        "path": "weights/model.safetensors",
                        "size_bytes": checkpoint.stat().st_size,
                        "sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
                    }
                ],
            }
        ],
        "signature": {"algorithm": "Ed25519", "value": ""},
    }
    document["signature"]["value"] = base64.b64encode(
        private.sign(_canonical(document))
    ).decode()
    lockfile = model_root / "weights_lock.json"
    lockfile.write_text(json.dumps(document), encoding="utf-8")
    return lockfile, public_pem, document, checkpoint


def _run(lockfile, public_pem=None, *extra):
    env = os.environ.copy()
    env.pop("DREAMCO_WEIGHTS_LOCK_PUBLIC_KEY_PEM", None)
    if public_pem is not None:
        env["DREAMCO_WEIGHTS_LOCK_PUBLIC_KEY_PEM"] = public_pem
    return subprocess.run(
        [
            sys.executable,
            str(VERIFIER),
            *extra,
            "--verify-only",
            "--lockfile",
            str(lockfile),
        ],
        check=False,
        text=True,
        capture_output=True,
        env=env,
        timeout=20,
    )


def test_signed_lockfile_verifies_without_network(tmp_path):
    lockfile, public_pem, _, _ = _signed_lock(tmp_path)
    result = _run(lockfile, public_pem)
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)
    assert output["status"] == "VERIFIED"
    assert output["model_count"] == 1
    assert output["file_count"] == 1
    assert output["network_access"] is False


def test_tampered_checkpoint_is_rejected(tmp_path):
    lockfile, public_pem, _, checkpoint = _signed_lock(tmp_path)
    checkpoint.write_bytes(b"tampered checkpoint")
    result = _run(lockfile, public_pem)
    assert result.returncode == 1
    assert "size mismatch" in result.stderr or "SHA-256 mismatch" in result.stderr


def test_modified_license_claim_invalidates_lock_signature(tmp_path):
    lockfile, public_pem, document, _ = _signed_lock(tmp_path)
    document["models"][0]["license_review"]["commercial_use_approved"] = False
    lockfile.write_text(json.dumps(document), encoding="utf-8")
    result = _run(lockfile, public_pem)
    assert result.returncode == 1
    assert "signature verification failed" in result.stderr


def test_path_traversal_is_rejected(tmp_path):
    lockfile, public_pem, document, _ = _signed_lock(tmp_path)
    document["models"][0]["files"][0]["path"] = "../outside.safetensors"
    private = Ed25519PrivateKey.generate()
    # A signature from another key is irrelevant: path validation follows signature validation.
    public_pem = (
        private.public_key()
        .public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        .decode()
    )
    document["signature"]["value"] = base64.b64encode(
        private.sign(_canonical(document))
    ).decode()
    lockfile.write_text(json.dumps(document), encoding="utf-8")
    result = _run(lockfile, public_pem)
    assert result.returncode == 1
    assert "Unsafe locked file path" in result.stderr


def test_missing_signing_public_key_fails_closed(tmp_path):
    lockfile, _, _, _ = _signed_lock(tmp_path)
    result = _run(lockfile)
    assert result.returncode == 1
    assert "DREAMCO_WEIGHTS_LOCK_PUBLIC_KEY_PEM is required" in result.stderr


def test_downloading_is_disabled(tmp_path):
    lockfile, public_pem, _, _ = _signed_lock(tmp_path)
    env = os.environ.copy()
    env["DREAMCO_WEIGHTS_LOCK_PUBLIC_KEY_PEM"] = public_pem
    result = subprocess.run(
        [sys.executable, str(VERIFIER), "--lockfile", str(lockfile)],
        check=False,
        text=True,
        capture_output=True,
        env=env,
        timeout=20,
    )
    assert result.returncode == 2
    assert "Downloads are disabled" in result.stderr
