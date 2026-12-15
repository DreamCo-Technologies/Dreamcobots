"""Durable, rights-gated orchestration for creator media production.

This is a control plane, not a neural renderer. Real model adapters and the trusted
model registry are injected by the application. Missing adapters fail closed.
Callers must pass tenant and subject IDs from authenticated server context.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Protocol

from media_studio.core.consent_policy import ConsentPolicyStore

PRODUCTION_TYPES = frozenset({
    "voiceover", "podcast", "audiobook", "music", "music_video",
    "short_video", "youtube_video", "commercial", "short_film",
    "feature_film", "animation", "trailer", "jingle", "radio_spot", "social_ad",
    "livestream", "tutorial", "explainer", "sound_effect",
})
PURPOSE_BY_TYPE = {
    "voiceover": "movies", "podcast": "social", "audiobook": "movies",
    "music": "music", "music_video": "music", "short_video": "social",
    "youtube_video": "social", "commercial": "commercials",
    "short_film": "movies", "feature_film": "movies",
    "animation": "movies", "trailer": "movies", "jingle": "commercials",
    "radio_spot": "commercials", "social_ad": "commercials", "livestream": "social",
    "tutorial": "social", "explainer": "social", "sound_effect": "music",
}
ASPECT_RATIOS = frozenset({"16:9", "9:16", "1:1", "4:5", "4:3", "21:9"})
ASSET_MODALITIES = frozenset({"voice", "likeness", "character"})
ASSET_SOURCE_TYPES = frozenset({"self", "collaborator_approved", "synthetic_original", "open_source_licensed"})
OPEN_SOURCE_LICENSES = frozenset({"CC0-1.0", "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC-BY-4.0"})
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_MIME = re.compile(r"^[A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+$")


class CreatorPipelineError(RuntimeError):
    """Base class for creator-pipeline errors."""


class CreatorRequestError(CreatorPipelineError, ValueError):
    """The requested production is invalid."""


class CreatorAuthorizationError(CreatorPipelineError, PermissionError):
    """Consent or model rights could not be proven."""


class CreatorStateError(CreatorPipelineError):
    """The requested job state transition is invalid."""


class CreatorBackendUnavailable(CreatorPipelineError):
    """A real, approved production backend is not configured."""


@dataclass(frozen=True)
class AssetBinding:
    asset_id: str
    modality: str
    source_type: str = "self"


@dataclass(frozen=True)
class CreatorProductionRequest:
    production_type: str
    title: str
    brief: str
    model_ids: tuple[str, ...]
    assets: tuple[AssetBinding, ...] = ()
    duration_seconds: int = 60
    aspect_ratio: str = "16:9"
    commercial_intent: bool = False
    visual_style: str = ""
    music_genre: str = ""
    target_platform: str = "youtube"
    script_text: str = ""
    synthetic_disclosure_text: str = ""
    attribution_text: str = ""


@dataclass(frozen=True)
class RenderedArtifact:
    name: str
    content_type: str
    data: bytes


class CreatorRenderer(Protocol):
    supported_production_types: frozenset[str]

    def render(
        self, request: dict[str, Any], *, tenant_id: str, authenticated_owner_id: str
    ) -> Iterable[RenderedArtifact]: ...


class ModelRightsVerifier(Protocol):
    def verify_model(self, model_id: str, *, commercial_use: bool) -> dict[str, Any]: ...


class AssetRightsVerifier(Protocol):
    def verify_asset(
        self, asset_id: str, modality: str, *, source_type: str, commercial_use: bool
    ) -> dict[str, Any]: ...


class CreatorPipeline:
    """Persisted idempotent job lifecycle with pre/post-render rights checks."""

    def __init__(
        self, *, consent_store: ConsentPolicyStore,
        model_verifier: ModelRightsVerifier | None,
        asset_rights_verifier: AssetRightsVerifier | None = None,
        renderer: CreatorRenderer | None,
        db_path: str | os.PathLike[str],
        artifact_root: str | os.PathLike[str],
        clock=time.time,
        max_artifact_bytes: int = 512 * 1024 * 1024,
        max_total_artifact_bytes: int = 1024 * 1024 * 1024,
    ) -> None:
        self.consent_store = consent_store
        self.model_verifier = model_verifier
        self.asset_rights_verifier = asset_rights_verifier
        self.renderer = renderer
        self.db_path = Path(db_path)
        self.artifact_root = Path(artifact_root)
        self.clock = clock
        self.max_artifact_bytes = max_artifact_bytes
        self.max_total_artifact_bytes = max_total_artifact_bytes
        if max_artifact_bytes < 1 or max_total_artifact_bytes < max_artifact_bytes:
            raise ValueError("artifact byte limits must be positive and aggregate limit must cover one artifact")
        self.db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.artifact_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.db_path.is_symlink() or self.artifact_root.is_symlink():
            raise ValueError("database and artifact roots cannot be symlinks")
        os.chmod(self.db_path.parent, 0o700)
        os.chmod(self.artifact_root, 0o700)
        self._init_db()
        os.chmod(self.db_path, 0o600)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
        finally:
            db.close()

    def _init_db(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS creator_jobs (
                    job_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    request_sha256 TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result_json TEXT,
                    error_code TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    UNIQUE(tenant_id, owner_id, idempotency_key)
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_creator_jobs_owner ON creator_jobs(tenant_id, owner_id, created_at DESC)")

    @staticmethod
    def _request_dict(request: CreatorProductionRequest) -> dict[str, Any]:
        return {
            "production_type": request.production_type,
            "title": request.title,
            "brief": request.brief,
            "model_ids": list(request.model_ids),
            "assets": [asdict(asset) for asset in request.assets],
            "duration_seconds": request.duration_seconds,
            "aspect_ratio": request.aspect_ratio,
            "commercial_intent": request.commercial_intent,
            "visual_style": request.visual_style,
            "music_genre": request.music_genre,
            "target_platform": request.target_platform,
            "script_text": request.script_text,
            "synthetic_disclosure_text": request.synthetic_disclosure_text,
            "attribution_text": request.attribution_text,
        }

    def _validate(self, request: CreatorProductionRequest) -> dict[str, Any]:
        if not isinstance(request, CreatorProductionRequest):
            raise CreatorRequestError("request must be a CreatorProductionRequest")
        if not isinstance(request.production_type, str) or request.production_type not in PRODUCTION_TYPES:
            raise CreatorRequestError("unsupported production_type")
        if not isinstance(request.title, str) or not request.title.strip() or len(request.title) > 160:
            raise CreatorRequestError("title must contain 1 to 160 characters")
        if not isinstance(request.brief, str) or not request.brief.strip() or len(request.brief) > 12000:
            raise CreatorRequestError("brief must contain 1 to 12000 characters")
        if type(request.duration_seconds) is not int or not 1 <= request.duration_seconds <= 7200:
            raise CreatorRequestError("duration_seconds must be an integer from 1 to 7200")
        if not isinstance(request.aspect_ratio, str) or request.aspect_ratio not in ASPECT_RATIOS:
            raise CreatorRequestError("unsupported aspect_ratio")
        if type(request.commercial_intent) is not bool:
            raise CreatorRequestError("commercial_intent must be a boolean")
        if not isinstance(request.visual_style, str) or len(request.visual_style) > 128:
            raise CreatorRequestError("visual_style must be a string of at most 128 characters")
        if not isinstance(request.music_genre, str) or len(request.music_genre) > 64:
            raise CreatorRequestError("music_genre must be a string of at most 64 characters")
        if not isinstance(request.target_platform, str) or request.target_platform not in {
            "youtube", "youtube_shorts", "tiktok", "instagram_reels", "podcast", "web", "television", "radio", "other"
        }:
            raise CreatorRequestError("target_platform is unsupported")
        if not isinstance(request.script_text, str) or len(request.script_text) > 12000:
            raise CreatorRequestError("script_text must be a string of at most 12000 characters")
        if not isinstance(request.synthetic_disclosure_text, str) or len(request.synthetic_disclosure_text) > 2000:
            raise CreatorRequestError("synthetic_disclosure_text must be a string of at most 2000 characters")
        if not isinstance(request.attribution_text, str) or len(request.attribution_text) > 2000:
            raise CreatorRequestError("attribution_text must be a string of at most 2000 characters")
        purpose = "commercials" if request.commercial_intent else PURPOSE_BY_TYPE[request.production_type]
        if not isinstance(request.model_ids, (tuple, list)) or not 1 <= len(request.model_ids) <= 8:
            raise CreatorRequestError("one to eight model_ids are required")
        if any(not isinstance(model_id, str) or not model_id.strip() or len(model_id) > 256 for model_id in request.model_ids):
            raise CreatorRequestError("model_ids must be non-empty identifiers")
        if len(set(request.model_ids)) != len(request.model_ids):
            raise CreatorRequestError("model_ids must be unique")
        if not isinstance(request.assets, (tuple, list)) or len(request.assets) > 32:
            raise CreatorRequestError("assets must be a list of at most 32 bindings")
        seen_assets: set[str] = set()
        for asset in request.assets:
            if (not isinstance(asset, AssetBinding) or not isinstance(asset.asset_id, str)
                    or not asset.asset_id.strip() or len(asset.asset_id) > 256):
                raise CreatorRequestError("each asset requires a valid asset_id")
            if not isinstance(asset.modality, str) or asset.modality not in ASSET_MODALITIES:
                raise CreatorRequestError("asset modality is unsupported")
            if not isinstance(asset.source_type, str) or asset.source_type not in ASSET_SOURCE_TYPES:
                raise CreatorRequestError("asset source_type is unsupported")
            if asset.asset_id in seen_assets:
                raise CreatorRequestError("asset bindings must be unique")
            seen_assets.add(asset.asset_id)
        return {"payload": self._request_dict(request), "purpose": purpose}

    def _ensure_renderer_supports(self, production_type: str) -> None:
        if self.renderer is None:
            raise CreatorBackendUnavailable("no approved media renderer is configured")
        supported = getattr(self.renderer, "supported_production_types", None)
        if not isinstance(supported, (set, frozenset)) or not supported:
            raise CreatorBackendUnavailable(
                "configured renderer does not declare an explicit production capability set"
            )
        if not all(isinstance(item, str) and item in PRODUCTION_TYPES for item in supported):
            raise CreatorBackendUnavailable("configured renderer declares invalid production capabilities")
        if production_type not in supported:
            raise CreatorBackendUnavailable(
                f"no configured renderer supports production type: {production_type}"
            )

    def _verify_models(self, model_ids: tuple[str, ...], commercial: bool) -> list[dict[str, Any]]:
        if self.model_verifier is None:
            raise CreatorBackendUnavailable("trusted model-rights verifier is not configured")
        verified: list[dict[str, Any]] = []
        for model_id in model_ids:
            try:
                decision = self.model_verifier.verify_model(model_id, commercial_use=commercial)
            except Exception as exc:
                raise CreatorAuthorizationError("model-rights verification failed") from exc
            if not isinstance(decision, dict) or decision.get("decision") != "approved":
                raise CreatorAuthorizationError(f"model is not approved: {model_id}")
            if decision.get("model_id") != model_id:
                raise CreatorAuthorizationError(f"model registry returned evidence for a different model: {model_id}")
            checkpoint_hash = decision.get("checkpoint_sha256")
            if not isinstance(checkpoint_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint_hash):
                raise CreatorAuthorizationError(f"model lacks an immutable checkpoint digest: {model_id}")
            license_id = decision.get("license_id")
            if not isinstance(license_id, str) or not license_id.strip():
                raise CreatorAuthorizationError(f"model lacks verified license evidence: {model_id}")
            commercial_allowed = decision.get("commercial_use_allowed") is True
            if commercial and not commercial_allowed:
                raise CreatorAuthorizationError(f"model lacks verified commercial rights: {model_id}")
            verified.append({
                "model_id": model_id,
                "checkpoint_sha256": checkpoint_hash,
                "license_id": license_id,
                "commercial_use_allowed": commercial_allowed,
            })
        return verified

    @staticmethod
    def _authorization_evidence(
        *, synthetic_disclosure_text: str, attribution_text: str,
    ) -> tuple[bool, bool]:
        """Normalize disclosure and attribution evidence for every consent check."""
        if not isinstance(synthetic_disclosure_text, str) or not isinstance(attribution_text, str):
            raise CreatorRequestError("synthetic disclosure and attribution evidence must be strings")
        return bool(synthetic_disclosure_text.strip()), bool(attribution_text.strip())

    def _authorize_assets(
        self, *, tenant_id: str, owner_id: str, assets: list[dict[str, str]],
        purpose: str, commercial: bool, synthetic_disclosure_provided: bool,
        attribution_included: bool,
    ) -> list[dict[str, Any]]:
        verified: list[dict[str, Any]] = []
        for asset in assets:
            source_type = asset["source_type"]
            if source_type in {"self", "collaborator_approved"}:
                try:
                    record = self.consent_store.authorize(
                        tenant_id=tenant_id,
                        authenticated_requester_id=owner_id,
                        asset_id=asset["asset_id"],
                        purpose=purpose,
                        operation="generate",
                        require_commercial=commercial,
                        synthetic_disclosure_provided=synthetic_disclosure_provided,
                        attribution_included=attribution_included,
                    )
                except Exception as exc:
                    raise CreatorAuthorizationError(
                        "asset consent is missing, expired, revoked, or out of scope"
                    ) from exc
                if record.get("modality") != asset["modality"]:
                    raise CreatorAuthorizationError("asset modality does not match its consent record")
                asset_owner = record.get("owner_id")
                if source_type == "self" and asset_owner != owner_id:
                    raise CreatorAuthorizationError("self assets must be owned by the authenticated user")
                if source_type == "collaborator_approved" and asset_owner == owner_id:
                    raise CreatorAuthorizationError("collaborator assets must have a distinct consenting owner")
                verified.append({
                    "asset_id": asset["asset_id"],
                    "source_type": source_type,
                    "consent_id": record["consent_id"],
                    "modality": asset["modality"],
                    "commercial_permitted": bool(record.get("commercial_permitted", False)),
                    "reference_sha256": record.get("reference_sha256"),
                })
                continue

            if self.asset_rights_verifier is None:
                raise CreatorBackendUnavailable("trusted asset provenance and license verifier is not configured")
            try:
                evidence = self.asset_rights_verifier.verify_asset(
                    asset["asset_id"], asset["modality"],
                    source_type=source_type, commercial_use=commercial,
                )
            except Exception as exc:
                raise CreatorAuthorizationError("asset provenance/license verification failed") from exc
            if not isinstance(evidence, dict) or evidence.get("decision") != "approved":
                raise CreatorAuthorizationError("asset provenance or license is not approved")
            if evidence.get("asset_id") != asset["asset_id"] or evidence.get("modality") != asset["modality"]:
                raise CreatorAuthorizationError("asset registry returned evidence for a different asset or modality")
            provenance_hash = evidence.get("provenance_sha256")
            if not isinstance(provenance_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", provenance_hash):
                raise CreatorAuthorizationError("asset lacks an immutable provenance digest")
            license_id = evidence.get("license_id")
            if not isinstance(license_id, str) or not license_id.strip():
                raise CreatorAuthorizationError("asset lacks license evidence")
            if source_type == "open_source_licensed":
                if license_id not in OPEN_SOURCE_LICENSES:
                    raise CreatorAuthorizationError(f"open-source asset license is not commercially approved: {license_id}")
                if commercial and evidence.get("commercial_use_allowed") is not True:
                    raise CreatorAuthorizationError("open-source asset lacks verified commercial-use permission")
                if license_id == "CC-BY-4.0" and not str(evidence.get("attribution_notice") or "").strip():
                    raise CreatorAuthorizationError("CC-BY-4.0 asset is missing required attribution")
            elif source_type == "synthetic_original" and commercial and evidence.get("commercial_use_allowed") is not True:
                raise CreatorAuthorizationError("synthetic asset lacks verified commercial-use provenance")
            verified.append({
                "asset_id": asset["asset_id"],
                "source_type": source_type,
                "consent_id": None,
                "modality": asset["modality"],
                "license_id": license_id,
                "provenance_sha256": provenance_hash,
                "commercial_permitted": evidence.get("commercial_use_allowed") is True,
                "attribution_notice": evidence.get("attribution_notice"),
            })
        return verified
    def submit(
        self, *, tenant_id: str, authenticated_owner_id: str,
        idempotency_key: str, request: CreatorProductionRequest,
    ) -> dict[str, Any]:
        if (not isinstance(tenant_id, str) or not tenant_id.strip() or len(tenant_id) > 256
                or not isinstance(authenticated_owner_id, str) or not authenticated_owner_id.strip()
                or len(authenticated_owner_id) > 256):
            raise CreatorRequestError("trusted tenant and authenticated owner IDs are required")
        if not isinstance(idempotency_key, str) or not _NAME.fullmatch(idempotency_key):
            raise CreatorRequestError("idempotency_key must contain 1 to 128 safe characters")
        validated = self._validate(request)
        payload, purpose = validated["payload"], validated["purpose"]
        self._ensure_renderer_supports(request.production_type)
        self._verify_models(request.model_ids, request.commercial_intent)
        disclosure_provided, attribution_included = self._authorization_evidence(
            synthetic_disclosure_text=request.synthetic_disclosure_text,
            attribution_text=request.attribution_text,
        )
        self._authorize_assets(
            tenant_id=tenant_id, owner_id=authenticated_owner_id,
            assets=payload["assets"], purpose=purpose,
            commercial=request.commercial_intent,
            synthetic_disclosure_provided=disclosure_provided,
            attribution_included=attribution_included,
        )
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                existing = db.execute(
                    "SELECT * FROM creator_jobs WHERE tenant_id=? AND owner_id=? AND idempotency_key=?",
                    (tenant_id, authenticated_owner_id, idempotency_key),
                ).fetchone()
                if existing:
                    if existing["request_sha256"] != digest:
                        raise CreatorStateError("idempotency key was already used for a different request")
                    db.execute("COMMIT")
                    return self._row_dict(existing)
                job_id = "crj_" + uuid.uuid4().hex
                now = self.clock()
                db.execute(
                    "INSERT INTO creator_jobs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (job_id, tenant_id, authenticated_owner_id, idempotency_key, canonical,
                     digest, "PENDING", None, None, now, now),
                )
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return self.get_job(tenant_id=tenant_id, authenticated_owner_id=authenticated_owner_id, job_id=job_id)

    @staticmethod
    def _row_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "job_id": row["job_id"], "status": row["status"],
            "request_sha256": row["request_sha256"],
            "result": json.loads(row["result_json"]) if row["result_json"] else None,
            "error_code": row["error_code"],
            "created_at": row["created_at"], "updated_at": row["updated_at"],
        }

    def get_job(self, *, tenant_id: str, authenticated_owner_id: str, job_id: str) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM creator_jobs WHERE job_id=? AND tenant_id=? AND owner_id=?",
                (job_id, tenant_id, authenticated_owner_id),
            ).fetchone()
        if row is None:
            raise KeyError(job_id)
        return self._row_dict(row)

    def _artifact_directory(self, tenant_id: str, job_id: str) -> Path:
        tenant_key = hashlib.sha256(tenant_id.encode("utf-8")).hexdigest()
        directory = self.artifact_root / tenant_key / job_id
        directory.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(directory.parent, 0o700)
        if directory.parent.is_symlink() or directory.is_symlink():
            raise CreatorPipelineError("artifact directory cannot be a symlink")
        directory.mkdir(mode=0o700, exist_ok=True)
        resolved = directory.resolve(strict=True)
        resolved.relative_to(self.artifact_root.resolve(strict=True))
        return resolved

    def _write_artifact(self, directory: Path, artifact: RenderedArtifact) -> dict[str, Any]:
        if not isinstance(artifact, RenderedArtifact):
            raise CreatorPipelineError("renderer returned an invalid artifact object")
        if not _NAME.fullmatch(artifact.name) or artifact.name in {".", "..", "manifest.json"}:
            raise CreatorPipelineError("renderer returned an unsafe artifact name")
        if not isinstance(artifact.content_type, str) or not _MIME.fullmatch(artifact.content_type):
            raise CreatorPipelineError("renderer returned an invalid content type")
        if not isinstance(artifact.data, bytes) or not artifact.data:
            raise CreatorPipelineError("renderer returned an empty or invalid artifact")
        if len(artifact.data) > self.max_artifact_bytes:
            raise CreatorPipelineError("renderer artifact exceeds the configured size limit")
        destination = directory / artifact.name
        if destination.exists() or destination.is_symlink():
            raise CreatorPipelineError("renderer returned a duplicate artifact name")
        fd, temp_name = tempfile.mkstemp(prefix=".artifact-", dir=directory)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(artifact.data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, destination)
        except Exception:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass
            raise
        return {
            "name": artifact.name,
            "content_type": artifact.content_type,
            "bytes": len(artifact.data),
            "sha256": hashlib.sha256(artifact.data).hexdigest(),
            "relative_path": str(destination.relative_to(self.artifact_root)),
        }

    def run_pending(self, *, limit: int = 5) -> list[dict[str, Any]]:
        """Run a bounded batch of queued jobs from a trusted worker process.

        This method intentionally has no HTTP route. Only an internal worker with
        configured model, consent and renderer dependencies should call it.
        """
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("limit must be an integer from 1 to 50")
        if self.renderer is None or self.model_verifier is None:
            raise CreatorBackendUnavailable("approved renderer and model-rights verifier are required")
        with self._connect() as db:
            rows = db.execute(
                "SELECT job_id, tenant_id, owner_id FROM creator_jobs "
                "WHERE status='PENDING' ORDER BY created_at, job_id LIMIT ?",
                (limit,),
            ).fetchall()
        outcomes = []
        for row in rows:
            try:
                outcomes.append(self.execute(
                    tenant_id=row["tenant_id"],
                    authenticated_owner_id=row["owner_id"],
                    job_id=row["job_id"],
                ))
            except CreatorStateError:
                # Another worker may have claimed this job after the bounded read.
                continue
            except Exception:
                outcomes.append(self.get_job(
                    tenant_id=row["tenant_id"],
                    authenticated_owner_id=row["owner_id"],
                    job_id=row["job_id"],
                ))
        return outcomes

    def heartbeat(self, *, tenant_id: str, authenticated_owner_id: str, job_id: str) -> None:
        """Refresh a RUNNING job lease from its trusted worker process."""
        with self._connect() as db:
            changed = db.execute(
                "UPDATE creator_jobs SET updated_at=? "
                "WHERE job_id=? AND tenant_id=? AND owner_id=? AND status='RUNNING'",
                (self.clock(), job_id, tenant_id, authenticated_owner_id),
            )
        if changed.rowcount != 1:
            raise CreatorStateError("heartbeat is only valid for an owned RUNNING job")

    def recover_stale_jobs(self, *, stale_after_seconds: int = 900) -> int:
        """Fail abandoned RUNNING jobs and remove their incomplete local artifacts.

        Invoke from a trusted maintenance worker. This method never retries a render
        automatically because model/runtime failures may not be transient.
        """
        if type(stale_after_seconds) is not int or not 30 <= stale_after_seconds <= 86400:
            raise ValueError("stale_after_seconds must be an integer from 30 to 86400")
        cutoff = self.clock() - stale_after_seconds
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                "SELECT job_id, tenant_id FROM creator_jobs WHERE status='RUNNING' AND updated_at<=?",
                (cutoff,),
            ).fetchall()
            for row in rows:
                db.execute(
                    "UPDATE creator_jobs SET status='FAILED',error_code='WorkerInterrupted',updated_at=? "
                    "WHERE job_id=? AND status='RUNNING'",
                    (self.clock(), row["job_id"]),
                )
            db.execute("COMMIT")
        root = self.artifact_root.resolve(strict=True)
        for row in rows:
            tenant_key = hashlib.sha256(row["tenant_id"].encode("utf-8")).hexdigest()
            directory = self.artifact_root / tenant_key / row["job_id"]
            if directory.is_symlink():
                continue
            if directory.exists():
                resolved = directory.resolve(strict=True)
                if resolved != root and root in resolved.parents:
                    if resolved.is_dir():
                        shutil.rmtree(resolved, ignore_errors=True)
                    elif resolved.is_file():
                        resolved.unlink(missing_ok=True)
        return len(rows)

    def execute(self, *, tenant_id: str, authenticated_owner_id: str, job_id: str) -> dict[str, Any]:
        if self.renderer is None:
            raise CreatorBackendUnavailable("no approved media renderer is configured")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM creator_jobs WHERE job_id=? AND tenant_id=? AND owner_id=?",
                (job_id, tenant_id, authenticated_owner_id),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise KeyError(job_id)
            if row["status"] == "SUCCEEDED":
                db.execute("COMMIT")
                return self._row_dict(row)
            if row["status"] != "PENDING":
                db.execute("ROLLBACK")
                raise CreatorStateError(f"job cannot execute from state {row['status']}")
            db.execute(
                "UPDATE creator_jobs SET status='RUNNING',updated_at=? WHERE job_id=? AND status='PENDING'",
                (self.clock(), job_id),
            )
            db.execute("COMMIT")

        directory = None
        try:
            with self._connect() as db:
                row = db.execute("SELECT * FROM creator_jobs WHERE job_id=?", (job_id,)).fetchone()
            payload = json.loads(row["request_json"])
            self._ensure_renderer_supports(payload["production_type"])
            purpose = "commercials" if payload["commercial_intent"] else PURPOSE_BY_TYPE[payload["production_type"]]
            disclosure_provided, attribution_included = self._authorization_evidence(
                synthetic_disclosure_text=payload["synthetic_disclosure_text"],
                attribution_text=payload["attribution_text"],
            )
            models_before = self._verify_models(tuple(payload["model_ids"]), payload["commercial_intent"])
            asset_authorizations_before = self._authorize_assets(
                tenant_id=tenant_id, owner_id=authenticated_owner_id, assets=payload["assets"],
                purpose=purpose, commercial=payload["commercial_intent"],
                synthetic_disclosure_provided=disclosure_provided,
                attribution_included=attribution_included,
            )
            rendered = []
            total_artifact_bytes = 0
            for artifact in self.renderer.render(
                payload, tenant_id=tenant_id, authenticated_owner_id=authenticated_owner_id
            ):
                if len(rendered) >= 50:
                    raise CreatorPipelineError("renderer returned more than 50 artifacts")
                if isinstance(artifact, RenderedArtifact) and isinstance(artifact.data, bytes):
                    if len(artifact.data) > self.max_artifact_bytes:
                        raise CreatorPipelineError("renderer artifact exceeds the configured size limit")
                    total_artifact_bytes += len(artifact.data)
                    if total_artifact_bytes > self.max_total_artifact_bytes:
                        raise CreatorPipelineError("renderer output exceeds the aggregate size limit")
                rendered.append(artifact)
            if not rendered:
                raise CreatorPipelineError("renderer returned no artifacts")
            names = [item.name for item in rendered if isinstance(item, RenderedArtifact)]
            if len(names) != len(set(names)) or len(names) != len(rendered):
                raise CreatorPipelineError("renderer artifact names must be unique and valid")
            asset_authorizations_after = self._authorize_assets(
                tenant_id=tenant_id, owner_id=authenticated_owner_id, assets=payload["assets"],
                purpose=purpose, commercial=payload["commercial_intent"],
                synthetic_disclosure_provided=bool(payload["synthetic_disclosure_text"].strip()),
                attribution_included=bool(payload["attribution_text"].strip()),
            )
            models_after = self._verify_models(tuple(payload["model_ids"]), payload["commercial_intent"])
            directory = self._artifact_directory(tenant_id, job_id)
            artifacts = [self._write_artifact(directory, item) for item in rendered]
            manifest = {
                "schema_version": 1,
                "job_id": job_id,
                "request_sha256": row["request_sha256"],
                "production_type": payload["production_type"],
                "purpose": purpose,
                "model_authorizations": models_after,
                "pre_render_model_authorizations": models_before,
                "asset_authorizations": asset_authorizations_after,
                "pre_render_asset_authorizations": asset_authorizations_before,
                "commercial_intent": payload["commercial_intent"],
                "rights_statement": "Requested-scope checks passed; this is not a transfer or guarantee of ownership.",
                "artifacts": artifacts,
                "created_at": self.clock(),
            }
            manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
            manifest_path = directory / "manifest.json"
            fd = os.open(manifest_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(manifest_bytes)
                stream.flush()
                os.fsync(stream.fileno())
            result = {
                "artifacts": artifacts,
                "manifest_relative_path": str(manifest_path.relative_to(self.artifact_root)),
                "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            }
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "UPDATE creator_jobs SET status='SUCCEEDED',result_json=?,updated_at=? WHERE job_id=? AND status='RUNNING'",
                    (json.dumps(result, sort_keys=True), self.clock(), job_id),
                )
                db.execute("COMMIT")
            return self.get_job(tenant_id=tenant_id, authenticated_owner_id=authenticated_owner_id, job_id=job_id)
        except Exception as exc:
            if directory is not None:
                shutil.rmtree(directory, ignore_errors=True)
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "UPDATE creator_jobs SET status='FAILED',error_code=?,updated_at=? WHERE job_id=? AND status='RUNNING'",
                    (type(exc).__name__, self.clock(), job_id),
                )
                db.execute("COMMIT")
            raise
