"""Offline MOSS-TTS-Nano adapter with pinned artifacts and fail-closed licensing."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path


class VoiceEngineError(RuntimeError):
    """Local speech runtime or media output failure."""


class ModelArtifactError(VoiceEngineError):
    """Model provenance, integrity, or license evidence is invalid."""


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REVISION = re.compile(r"^[0-9a-f]{40}$")
_REQUIRED_KINDS = {"tts", "audio_tokenizer"}
_TTS_REPO = "OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX"
_TOKENIZER_REPO = "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_model_manifest(
    models_root: str | os.PathLike[str],
    *,
    license_verifier: Callable[[dict], bool] | None,
) -> dict:
    """Verify exact local model artifacts and an independent license attestation."""
    requested_root = Path(models_root)
    if requested_root.is_symlink():
        raise ModelArtifactError("model root cannot be a symlink")
    root = requested_root.resolve(strict=True)
    if not root.is_dir():
        raise ModelArtifactError("model root must be a directory")
    manifest_path = root / "dreamco-model-manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ModelArtifactError("a regular DreamCo model manifest is required")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ModelArtifactError("model manifest cannot be read") from exc
    if not isinstance(manifest, dict):
        raise ModelArtifactError("model manifest root must be an object")

    if manifest.get("schema_version") != 1:
        raise ModelArtifactError("unsupported model manifest schema")
    if (
        manifest.get("model_id") != _TTS_REPO
        or manifest.get("tokenizer_id") != _TOKENIZER_REPO
    ):
        raise ModelArtifactError(
            "only approved MOSS-TTS-Nano ONNX artifacts are accepted"
        )
    if manifest.get("license") != "Apache-2.0":
        raise ModelArtifactError("model family license must be Apache-2.0")
    if not _REVISION.fullmatch(str(manifest.get("model_revision", ""))):
        raise ModelArtifactError("model revision must be a full immutable commit SHA")
    if not _REVISION.fullmatch(str(manifest.get("tokenizer_revision", ""))):
        raise ModelArtifactError(
            "audio-tokenizer revision must be a full immutable commit SHA"
        )
    if not _REVISION.fullmatch(str(manifest.get("runtime_revision", ""))):
        raise ModelArtifactError(
            "MOSS-TTS-Nano runtime source revision must be a full immutable commit SHA"
        )

    review = manifest.get("license_review")
    if not isinstance(review, dict) or not all(
        isinstance(review.get(key), str) and review[key].strip()
        for key in ("review_id", "reviewer", "reviewed_at", "license_url")
    ):
        raise ModelArtifactError("a recorded license review is required")
    if review.get("commercial_use") is not True:
        raise ModelArtifactError("commercial use is not approved by the model manifest")
    try:
        attested = license_verifier(manifest) if license_verifier is not None else False
    except Exception as exc:
        raise ModelArtifactError(
            "independent model/license attestation failed"
        ) from exc
    if attested is not True:
        raise ModelArtifactError(
            "independent model/license attestation is missing or invalid"
        )

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ModelArtifactError("model artifact inventory is required")
    seen: set[str] = set()
    kinds: set[str] = set()
    for item in artifacts:
        if not isinstance(item, dict):
            raise ModelArtifactError("invalid artifact entry")
        rel, digest, kind = item.get("path"), item.get("sha256"), item.get("kind")
        if not isinstance(rel, str) or not rel or rel in seen:
            raise ModelArtifactError("artifact paths must be unique relative paths")
        if (
            "\\" in rel
            or "\x00" in rel
            or Path(rel).is_absolute()
            or ".." in Path(rel).parts
        ):
            raise ModelArtifactError("artifact path escapes the model directory")
        if (
            kind not in _REQUIRED_KINDS
            or not isinstance(digest, str)
            or not _SHA256.fullmatch(digest)
        ):
            raise ModelArtifactError("artifact kind or SHA-256 is invalid")
        candidate = root / rel
        if candidate.is_symlink() or not candidate.is_file():
            raise ModelArtifactError(f"artifact is missing or is a symlink: {rel}")
        try:
            candidate.resolve(strict=True).relative_to(root)
        except (OSError, ValueError) as exc:
            raise ModelArtifactError(
                "artifact resolves outside the model directory"
            ) from exc
        if not hmac.compare_digest(_sha256(candidate), digest):
            raise ModelArtifactError(f"artifact digest mismatch: {rel}")
        seen.add(rel)
        kinds.add(kind)
    if kinds != _REQUIRED_KINDS:
        raise ModelArtifactError(
            "both TTS and audio-tokenizer artifacts must be inventoried"
        )
    return manifest


def require_offline_namespace() -> None:
    """Fail closed unless the process is in a separate Linux namespace with only loopback."""
    try:
        current = os.readlink("/proc/self/ns/net")
        initial = os.readlink("/proc/1/ns/net")
        interfaces = {name for _, name in socket.if_nameindex()}
    except OSError as exc:
        raise VoiceEngineError("local network isolation could not be verified") from exc
    if current == initial or interfaces != {"lo"}:
        raise VoiceEngineError("verified isolated network namespace required")


class MossTTSNanoEngine:
    """Local MOSS-TTS-Nano ONNX CPU inference using the upstream packaged CLI."""

    model_id = _TTS_REPO

    def __init__(
        self,
        *,
        models_root: str | os.PathLike[str],
        executable: str = "moss-tts-nano",
        license_verifier: Callable[[dict], bool] | None = None,
        timeout_seconds: int = 900,
        runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    ) -> None:
        if not 30 <= timeout_seconds <= 3600:
            raise ValueError("timeout_seconds must be between 30 and 3600")
        resolved_executable = shutil.which(executable)
        if not resolved_executable:
            raise VoiceEngineError("moss-tts-nano executable is not installed")
        self.executable = os.path.abspath(resolved_executable)
        self.license_verifier = license_verifier
        requested_root = Path(models_root)
        self.manifest = verify_model_manifest(
            requested_root, license_verifier=license_verifier
        )
        self.models_root = requested_root.resolve(strict=True)
        self.timeout_seconds = timeout_seconds
        self.runner = runner

    def synthesize(self, *, text: str, reference_audio: bytes) -> bytes:
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise ValueError("text must contain 1 to 12000 characters")
        if not isinstance(reference_audio, bytes) or not reference_audio:
            raise ValueError("reference_audio must be non-empty WAV bytes")

        require_offline_namespace()
        current_manifest = verify_model_manifest(
            self.models_root, license_verifier=self.license_verifier
        )
        if current_manifest != self.manifest:
            raise ModelArtifactError("model manifest changed after initialization")
        with tempfile.TemporaryDirectory(prefix="dreamco-voice-") as temporary:
            work = Path(temporary)
            reference_path = work / "reference.wav"
            output_path = work / "speech.wav"
            with reference_path.open("xb") as handle:
                os.chmod(reference_path, 0o600)
                handle.write(reference_audio)
            command = [
                self.executable,
                "generate",
                "--backend",
                "onnx",
                "--execution-provider",
                "cpu",
                "--onnx-model-dir",
                str(self.models_root),
                "--prompt-speech",
                str(reference_path),
                "--text",
                text,
                "--output-audio-path",
                str(output_path),
            ]
            environment = {
                "PATH": os.environ.get("PATH", ""),
                "HOME": str(work),
                "TMPDIR": str(work),
                "PYTHONNOUSERSITE": "1",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "HF_DATASETS_OFFLINE": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1",
            }
            try:
                result = self.runner(
                    command,
                    cwd=str(work),
                    env=environment,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=self.timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise VoiceEngineError(
                    "local voice generation exceeded its time limit"
                ) from exc
            except OSError as exc:
                raise VoiceEngineError(
                    "local voice runtime could not be started"
                ) from exc
            if result.returncode != 0:
                raise VoiceEngineError(
                    f"local voice runtime failed with exit code {result.returncode}"
                )
            if output_path.is_symlink() or not output_path.is_file():
                raise VoiceEngineError(
                    "local voice runtime did not produce a regular WAV file"
                )
            if output_path.stat().st_size > 64_000_000:
                raise VoiceEngineError("generated output exceeds size limit")
            output = output_path.read_bytes()
            if not output:
                raise VoiceEngineError("local voice runtime produced an empty file")
            return output
