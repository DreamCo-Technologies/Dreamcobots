"""Consent- and license-gated adapter orchestration for Media Studio.

This module coordinates injected, locally hosted model adapters. It deliberately does
not invent model classes, enroll random tensors as people, or claim untrained weights
produce finished media. Concrete adapters must be supplied by a separately validated
local runtime.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Protocol

from buddy.media.consent import ConsentRegistry


class DirectorError(RuntimeError):
    """A production request cannot safely proceed."""


@dataclass(frozen=True)
class ScenePlan:
    scene_id: str
    mode: str
    prompt_text: str
    lyrics_or_dialogue: str
    cast_identity_ids: tuple[str, ...]
    lead_vocalist_id: str
    music_genre: str
    bpm: float = 115.0


class MusicAdapter(Protocol):
    def compose(self, *, genre: str, bpm: float, lyrics: str, output_dir: Path) -> Mapping[str, Any]: ...


class VoiceAdapter(Protocol):
    def synthesize(self, *, text: str, identity_id: str, speaker_embedding: Any,
                   music: Mapping[str, Any], output_dir: Path) -> str | Path: ...


class ImageAdapter(Protocol):
    def generate(self, *, prompt: str, cast: Mapping[str, Mapping[str, Any]],
                 output_dir: Path) -> str | Path: ...


class VideoAdapter(Protocol):
    def animate(self, *, image: str | Path, audio: str | Path, output_dir: Path) -> str | Path: ...


class LipSyncAdapter(Protocol):
    def synchronize(self, *, video: str | Path, audio: str | Path,
                     output_dir: Path) -> str | Path: ...


def _load_control_plane():
    path = Path(__file__).resolve().parents[1] / "director.py"
    spec = importlib.util.spec_from_file_location("dreamco_media_control_plane", path)
    if spec is None or spec.loader is None:
        raise DirectorError("media_control_plane_unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class BuddyDirectorEngine:
    """Runs only after exact-file consent, asset rights, and model-license checks pass."""

    def __init__(self, *, consent_registry: ConsentRegistry | None = None, consent_vault: Any = None,
                 project_id: str | None = None, music: MusicAdapter, voice: VoiceAdapter,
                 image: ImageAdapter, video: VideoAdapter, lip_sync: LipSyncAdapter,
                 output_dir: str | Path):
        if consent_registry is None and consent_vault is None:
            raise DirectorError("a_consent_registry_or_project_scoped_consent_vault_is_required")
        self.consent_registry = consent_registry
        self.consent_vault = consent_vault
        self.project_id = project_id
        self.music, self.voice, self.image = music, voice, image
        self.video, self.lip_sync = video, lip_sync
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _output_file(self, value: str | Path, label: str) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = self.output_dir / path
        if path.is_symlink():
            raise DirectorError(f"{label}_symlink_output_blocked")
        path = path.resolve()
        if self.output_dir not in path.parents or not path.is_file():
            raise DirectorError(f"{label}_must_be_a_regular_file_inside_output_dir")
        return path

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _reverify_cast(self, cast: Mapping[str, Mapping[str, Any]], *,
                        purpose: str, project_id: str | None) -> None:
        """Recheck real-person permissions after inference and before artifact release."""
        for identity_id, profile in cast.items():
            if profile.get("subject_type") != "real_person":
                continue
            if self.consent_vault is not None:
                if not project_id:
                    raise DirectorError("project_id_is_required_for_project_scoped_consent_vault")
                try:
                    verified = self.consent_vault.load_verified_embeddings(
                        identity_id, project_id, device="cpu"
                    )
                except Exception as exc:
                    raise DirectorError(f"consent_revoked_or_invalid_during_render:{identity_id}") from exc
                if verified.get("face_emb") is None or verified.get("voice_emb") is None:
                    raise DirectorError(f"verified_identity_missing_required_embeddings:{identity_id}")
            else:
                image_ref, voice_ref = profile.get("image_reference"), profile.get("voice_reference")
                if not image_ref or not voice_ref:
                    raise DirectorError("real_person_requires_exact_image_and_voice_references")
                try:
                    self.consent_registry.require(image_ref, "image", purpose)
                    self.consent_registry.require(voice_ref, "voice", purpose)
                except Exception as exc:
                    raise DirectorError(f"consent_revoked_or_invalid_during_render:{identity_id}") from exc

    def produce_scene(self, plan: ScenePlan, *, cast_profiles: Mapping[str, Mapping[str, Any]] | None = None,
                      rights_manifest: list[Mapping[str, Any]], model_records: list[Mapping[str, Any]],
                      license_evidence_root: str | Path, project_id: str | None = None,
                      purpose: str = "commercials") -> dict[str, Any]:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}", plan.scene_id):
            raise DirectorError("invalid_scene_id")
        if plan.mode not in {"movie", "commercial", "music_video"}:
            raise DirectorError("unsupported_scene_mode")
        if not plan.cast_identity_ids or len(set(plan.cast_identity_ids)) != len(plan.cast_identity_ids):
            raise DirectorError("cast_must_be_nonempty_and_unique")
        if plan.lead_vocalist_id not in plan.cast_identity_ids:
            raise DirectorError("lead_vocalist_must_be_in_cast")
        if not plan.prompt_text.strip() or not plan.lyrics_or_dialogue.strip():
            raise DirectorError("prompt_and_dialogue_or_lyrics_are_required")
        if plan.bpm <= 0:
            raise DirectorError("bpm_must_be_positive")

        cast: dict[str, Mapping[str, Any]] = {}
        supplied_profiles = cast_profiles or {}
        vault_project = project_id or self.project_id
        if self.consent_vault is not None and not vault_project:
            raise DirectorError("project_id_is_required_for_project_scoped_consent_vault")
        for identity_id in plan.cast_identity_ids:
            supplied = supplied_profiles.get(identity_id, {})
            if self.consent_vault is not None:
                try:
                    verified = self.consent_vault.load_verified_embeddings(
                        identity_id, vault_project, device="cpu")
                except Exception as exc:
                    raise DirectorError(f"consent_vault_rejected_identity:{identity_id}:{exc}") from exc
                if verified.get("face_emb") is None or verified.get("voice_emb") is None:
                    raise DirectorError(f"verified_identity_missing_required_face_or_voice_embedding:{identity_id}")
                identity_type = verified.get("identity_type")
                subject_type = "synthetic" if identity_type == "synthetic" else "real_person"
                profile = {**dict(supplied), **dict(verified), "subject_type": subject_type}
            else:
                profile = supplied
                if not isinstance(profile, Mapping):
                    raise DirectorError(f"missing_cast_profile:{identity_id}")
                if profile.get("subject_type") == "real_person":
                    image_ref, voice_ref = profile.get("image_reference"), profile.get("voice_reference")
                    if not image_ref or not voice_ref:
                        raise DirectorError("real_person_requires_exact_image_and_voice_references")
                    self.consent_registry.require(image_ref, "image", purpose)
                    self.consent_registry.require(voice_ref, "voice", purpose)
                elif profile.get("subject_type") != "synthetic":
                    raise DirectorError("cast_subject_type_must_be_real_person_or_synthetic")
            cast[identity_id] = profile

        control = _load_control_plane()
        control.authorize_render_assets(rights_manifest, purpose=purpose)
        # This engine always composes music, synthesizes voice, generates a keyframe,
        # animates video, and runs lip-sync. Require every role independently of the
        # supplied manifest so omitting a model cannot silently skip a pipeline stage.
        verified_models = control.authorize_model_checkpoints(
            model_records, license_evidence_root,
            required_components=("music", "voice", "image", "video", "lip_sync"),
        )

        # Each scene renders into a private, unique workspace so a revoked job can
        # discard every intermediate without touching another concurrent production.
        scene_output_dir = self.output_dir / f"{plan.scene_id}-{uuid.uuid4().hex}"
        scene_output_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
        try:
            music_result = self.music.compose(
                genre=plan.music_genre, bpm=plan.bpm,
                lyrics=plan.lyrics_or_dialogue, output_dir=scene_output_dir,
            )
            if not isinstance(music_result, Mapping):
                raise DirectorError("music_adapter_must_return_a_manifest")
            lead_profile = cast[plan.lead_vocalist_id]
            audio = self._output_file(self.voice.synthesize(
                text=plan.lyrics_or_dialogue, identity_id=plan.lead_vocalist_id,
                speaker_embedding=lead_profile.get("voice_emb"), music=music_result,
                output_dir=scene_output_dir,
            ), "audio")
            keyframe = self._output_file(self.image.generate(
                prompt=plan.prompt_text, cast=cast, output_dir=scene_output_dir,
            ), "keyframe")
            raw_video = self._output_file(self.video.animate(
                image=keyframe, audio=audio, output_dir=scene_output_dir,
            ), "video")
            synced_video = self._output_file(self.lip_sync.synchronize(
                video=raw_video, audio=audio, output_dir=scene_output_dir,
            ), "lip_sync_video")

            # Consent may be revoked while a long render is running. Do not publish
            # artifacts or a success manifest unless every real-person grant is still active.
            self._reverify_cast(cast, purpose=purpose, project_id=vault_project)

            artifacts = {}
            for label, path in (("audio", audio), ("keyframe", keyframe),
                                ("video", raw_video), ("lip_sync_video", synced_video)):
                artifacts[label] = {
                    "path": str(path.relative_to(self.output_dir)),
                    "sha256": self._sha256(path), "size_bytes": path.stat().st_size,
                }
            result = {
                "scene_id": plan.scene_id, "mode": plan.mode, "status": "rendered",
                "cast_identity_ids": list(plan.cast_identity_ids),
                "lead_vocalist_id": plan.lead_vocalist_id, "music": dict(music_result),
                "verified_models": verified_models, "artifacts": artifacts,
            }
            manifest_path = scene_output_dir / f"{plan.scene_id}.manifest.json"
            temporary = manifest_path.with_suffix(".json.tmp")
            temporary.write_text(
                json.dumps(result, indent=2, sort_keys=True, default=str), encoding="utf-8"
            )
            temporary.replace(manifest_path)
            result["manifest_path"] = str(manifest_path.relative_to(self.output_dir))
            return result
        except Exception:
            shutil.rmtree(scene_output_dir, ignore_errors=True)
            raise
