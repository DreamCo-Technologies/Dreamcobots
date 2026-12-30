from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest
from engines.moss_tts_nano import ModelArtifactError, verify_model_manifest


def _model_manifest(root):
    tts = root / "tts.onnx"
    tokenizer = root / "tokenizer.onnx"
    tts.write_bytes(b"tts")
    tokenizer.write_bytes(b"tokenizer")
    manifest = {
        "schema_version": 1,
        "model_id": "OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX",
        "tokenizer_id": "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX",
        "license": "Apache-2.0",
        "model_revision": "a" * 40,
        "tokenizer_revision": "b" * 40,
        "runtime_revision": "c" * 40,
        "license_review": {
            "review_id": "review-1",
            "reviewer": "dreamco-reviewer",
            "reviewed_at": "2026-12-06T00:00:00Z",
            "license_url": "https://github.com/OpenMOSS/MOSS-TTS-Nano",
            "commercial_use": True,
        },
        "artifacts": [
            {
                "kind": "tts",
                "path": "tts.onnx",
                "sha256": hashlib.sha256(tts.read_bytes()).hexdigest(),
            },
            {
                "kind": "audio_tokenizer",
                "path": "tokenizer.onnx",
                "sha256": hashlib.sha256(tokenizer.read_bytes()).hexdigest(),
            },
        ],
    }
    (root / "dreamco-model-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )


def test_manifest_verifies_exact_local_artifact_hashes(tmp_path):
    _model_manifest(tmp_path)
    result = verify_model_manifest(tmp_path, license_verifier=lambda _: True)
    assert result["model_id"] == "OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX"


def test_manifest_rejects_symlink_model_root(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    _model_manifest(target)
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)
    with pytest.raises(ModelArtifactError, match="root cannot be a symlink"):
        verify_model_manifest(link, license_verifier=lambda _: True)


def test_moss_runtime_guard_precedes_subprocess(tmp_path, monkeypatch):
    from engines import moss_tts_nano

    _model_manifest(tmp_path)
    monkeypatch.setattr(moss_tts_nano.shutil, "which", lambda _: "/usr/bin/true")
    engine = moss_tts_nano.MossTTSNanoEngine(
        models_root=tmp_path,
        license_verifier=lambda _: True,
        runner=lambda *_a, **_k: pytest.fail("unexpected runtime execution"),
    )

    def denied():
        raise moss_tts_nano.VoiceEngineError("no verified local isolation")

    monkeypatch.setattr(moss_tts_nano, "require_offline_namespace", denied)
    with pytest.raises(moss_tts_nano.VoiceEngineError, match="isolation"):
        engine.synthesize(text="Approved synthetic fixture", reference_audio=b"fixture")


def test_moss_runtime_rechecks_exact_model_bytes(tmp_path, monkeypatch):
    from engines import moss_tts_nano

    _model_manifest(tmp_path)
    monkeypatch.setattr(moss_tts_nano.shutil, "which", lambda _: "/usr/bin/true")
    engine = moss_tts_nano.MossTTSNanoEngine(
        models_root=tmp_path,
        license_verifier=lambda _: True,
        runner=lambda *_a, **_k: pytest.fail("unexpected runtime execution"),
    )
    monkeypatch.setattr(
        moss_tts_nano, "require_offline_namespace", lambda: None
    )  # contract mock only
    (tmp_path / "tts.onnx").write_bytes(b"modified")
    with pytest.raises(moss_tts_nano.ModelArtifactError, match="digest mismatch"):
        engine.synthesize(text="Approved synthetic fixture", reference_audio=b"fixture")
