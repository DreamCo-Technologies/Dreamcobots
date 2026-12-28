"""Offline-safe model installation, immutable upgrades, verification and rollback."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from buddy.models.hub_manifest import ModelManifestError, canonical_manifest_bytes, validate_model_manifest


class ModelLifecycleError(RuntimeError):
    """A local model lifecycle operation failed closed."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".model-state-", dir=path.parent)
    os.close(fd)
    try:
        Path(temporary).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class ModelInstaller:
    """Installs only locally supplied, signed, rights-verified artifacts; never downloads."""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.models_root = self.root / "models"
        self.models_root.mkdir(parents=True, exist_ok=True)

    def _model_dir(self, model_id: str) -> Path:
        from buddy.models.model_hub_service import _safe_model_path
        return self.models_root / _safe_model_path(model_id)

    def install(
        self,
        manifest: dict[str, Any],
        artifact_sources: dict[str, str | Path],
        *,
        terms_accepted: bool,
        signature_verifier: Callable[[bytes, str, str], bool],
        rights_verifier: Callable[[dict[str, Any]], bool],
        offline: bool = True,
    ) -> dict[str, Any]:
        if terms_accepted is not True:
            raise ModelLifecycleError("explicit_model_terms_acceptance_required")
        if offline is not True:
            raise ModelLifecycleError("installer_accepts_local_offline_bundles_only")
        try:
            verified = validate_model_manifest(
                manifest, signature_verifier=signature_verifier, rights_verifier=rights_verifier
            )
        except ModelManifestError as exc:
            raise ModelLifecycleError(str(exc)) from exc
        records = {item["path"]: item for item in manifest["artifacts"]}
        if set(records) != set(artifact_sources):
            raise ModelLifecycleError("offline_bundle_artifacts_must_exactly_match_manifest")
        model_dir = self._model_dir(manifest["model_id"])
        revision_dir = model_dir / "revisions" / manifest["revision"]
        staging = model_dir / "staging" / manifest["revision"]
        if revision_dir.exists():
            self.verify(manifest["model_id"], manifest["revision"],
                        expected_manifest_sha256=verified["manifest_sha256"],
                        signature_verifier=signature_verifier, rights_verifier=rights_verifier)
            return {**verified, "status": "ALREADY_INSTALLED", "offline": True}
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True, exist_ok=False)
        try:
            for relative, record in records.items():
                parsed = PurePosixPath(relative)
                if parsed.is_absolute() or any(part in {"", ".", ".."} for part in parsed.parts):
                    raise ModelLifecycleError("artifact_path_traversal_blocked")
                source_input = Path(artifact_sources[relative])
                if source_input.is_symlink():
                    raise ModelLifecycleError("offline_artifact_missing_or_not_regular")
                source = source_input.resolve()
                if not source.is_file():
                    raise ModelLifecycleError("offline_artifact_missing_or_not_regular")
                if source.stat().st_size != record["size_bytes"] or _sha256(source) != record["sha256"]:
                    raise ModelLifecycleError("offline_artifact_hash_or_size_mismatch")
                destination = staging.joinpath(*parsed.parts)
                if staging.resolve() not in destination.resolve().parents:
                    raise ModelLifecycleError("installation_path_escape")
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
                if _sha256(destination) != record["sha256"]:
                    raise ModelLifecycleError("installed_artifact_integrity_failure")
            (staging / "model-manifest.json").write_text(
                json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8"
            )
            revision_dir.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staging, revision_dir)
            active_file = model_dir / "active.json"
            history_file = model_dir / "history.json"
            if history_file.exists():
                try:
                    history_document = json.loads(history_file.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    raise ModelLifecycleError("installation_history_invalid") from exc
                # history.json is persisted as {"revisions": [...]}; accept a
                # legacy list only for safe migration, never append to a dict.
                if isinstance(history_document, list):
                    history = history_document
                elif isinstance(history_document, dict):
                    history = history_document.get("revisions")
                else:
                    history = None
                if not isinstance(history, list) or any(
                    not isinstance(item, dict) or not isinstance(item.get("revision"), str)
                    for item in history
                ):
                    raise ModelLifecycleError("installation_history_invalid")
            else:
                history = []
            previous = json.loads(active_file.read_text(encoding="utf-8")) if active_file.exists() else None
            if previous and previous.get("revision") != manifest["revision"]:
                history.append(previous)
            _atomic_json(history_file, {"revisions": history})
            _atomic_json(active_file, {
                "model_id": manifest["model_id"], "revision": manifest["revision"],
                "manifest_sha256": verified["manifest_sha256"],
            })
            return {**verified, "status": "INSTALLED", "offline": True,
                    "previous_revision": previous.get("revision") if previous else None}
        except Exception:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            raise

    def verify(self, model_id: str, revision: str, *, expected_manifest_sha256: str | None = None,
               signature_verifier: Callable[[bytes, str, str], bool] | None = None,
               rights_verifier: Callable[[dict[str, Any]], bool] | None = None) -> dict[str, Any]:
        revision_dir = self._model_dir(model_id) / "revisions" / revision
        manifest_path = revision_dir / "model-manifest.json"
        if not manifest_path.is_file():
            raise ModelLifecycleError("installed_manifest_missing")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest_digest = hashlib.sha256(canonical_manifest_bytes(manifest)).hexdigest()
        if expected_manifest_sha256 and manifest_digest != expected_manifest_sha256:
            raise ModelLifecycleError("installed_manifest_hash_mismatch")
        if signature_verifier is not None or rights_verifier is not None:
            try:
                validate_model_manifest(manifest, signature_verifier=signature_verifier, rights_verifier=rights_verifier)
            except ModelManifestError as exc:
                raise ModelLifecycleError(str(exc)) from exc
        if manifest.get("model_id") != model_id or manifest.get("revision") != revision:
            raise ModelLifecycleError("installed_manifest_identity_mismatch")
        for artifact in manifest.get("artifacts", []):
            parsed = PurePosixPath(artifact["path"])
            target = revision_dir.joinpath(*parsed.parts)
            if target.is_symlink() or revision_dir.resolve() not in target.resolve().parents or not target.is_file():
                raise ModelLifecycleError("installed_artifact_missing_or_path_escape")
            if target.stat().st_size != artifact["size_bytes"] or _sha256(target) != artifact["sha256"]:
                raise ModelLifecycleError("installed_artifact_integrity_failure")
        return {"status": "INSTALL_VERIFIED", "model_id": model_id, "revision": revision,
                "manifest_sha256": manifest_digest, "artifact_count": len(manifest.get("artifacts", []))}

    def active(self, model_id: str, *, signature_verifier: Callable[[bytes, str, str], bool],
               rights_verifier: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
        path = self._model_dir(model_id) / "active.json"
        if not path.is_file():
            raise ModelLifecycleError("model_not_installed")
        active = json.loads(path.read_text(encoding="utf-8"))
        self.verify(model_id, active["revision"], expected_manifest_sha256=active.get("manifest_sha256"),
                    signature_verifier=signature_verifier, rights_verifier=rights_verifier)
        return active

    def rollback(self, model_id: str, *, signature_verifier: Callable[[bytes, str, str], bool],
                 rights_verifier: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
        model_dir = self._model_dir(model_id)
        active_path, history_path = model_dir / "active.json", model_dir / "history.json"
        if not active_path.is_file() or not history_path.is_file():
            raise ModelLifecycleError("rollback_history_unavailable")
        active = json.loads(active_path.read_text(encoding="utf-8"))
        history_doc = json.loads(history_path.read_text(encoding="utf-8"))
        history = history_doc.get("revisions", [])
        if not history:
            raise ModelLifecycleError("no_previous_model_revision")
        previous = history.pop()
        self.verify(model_id, previous["revision"], expected_manifest_sha256=previous.get("manifest_sha256"),
                    signature_verifier=signature_verifier, rights_verifier=rights_verifier)
        _atomic_json(history_path, {"revisions": history})
        _atomic_json(active_path, previous)
        return {"status": "ROLLED_BACK", "model_id": model_id,
                "from_revision": active["revision"], "active_revision": previous["revision"]}
