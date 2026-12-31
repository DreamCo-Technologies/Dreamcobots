"""Composition root for mounting Dual Teacher with upstream verified auth.

Authentication middleware must populate request.scope['user'] with an authenticated
principal carrying tenant_id, user_id, and roles. Media/KMS services are injected
into app.state by the deployment; missing services return 503, never local mocks.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request

from buddy.teaching.dual_teacher_api import create_dual_teacher_router
from buddy.teaching.dual_teacher_studio import DualTeacherEngine
from media_studio.services.qwen3_mlx_speech_engine import Qwen3MLXSpeechEngine
from media_studio.services.voice_studio import VoiceStudio


@dataclass(frozen=True)
class DualTeacherPrincipal:
    tenant_id: str
    user_id: str
    roles: tuple[str, ...]


def authenticated_principal(request: Request) -> DualTeacherPrincipal:
    user = request.scope.get("user")
    if user is None or not bool(getattr(user, "is_authenticated", False)):
        raise HTTPException(
            status_code=401, detail="A verified upstream login is required."
        )
    tenant_id = getattr(user, "tenant_id", None)
    user_id = getattr(user, "user_id", None) or getattr(user, "id", None)
    if (
        not isinstance(tenant_id, str)
        or not tenant_id.strip()
        or not isinstance(user_id, str)
        or not user_id.strip()
    ):
        raise HTTPException(
            status_code=401,
            detail="Authenticated identity is missing tenant/user claims.",
        )
    roles = getattr(user, "roles", ())
    if isinstance(roles, str):
        roles = (roles,)
    return DualTeacherPrincipal(
        tenant_id=tenant_id, user_id=user_id, roles=tuple(str(role) for role in roles)
    )


def _service(request: Request, name: str):
    value = getattr(request.app.state, name, None)
    if value is None:
        raise HTTPException(
            status_code=503, detail=f"Dual Teacher service '{name}' is not configured."
        )
    return value


def dual_teacher_engine(request: Request):
    # Keep the prototype engine's unscoped lesson/evidence tables physically
    # isolated by tenant; its SFT exporter is not a cross-tenant data boundary.
    principal = authenticated_principal(request)
    root = Path(
        os.getenv("BUDDY_DUAL_TEACHER_TENANT_ROOT", "artifacts/dual_teacher_tenants")
    )
    tenant_key = hashlib.sha256(principal.tenant_id.encode("utf-8")).hexdigest()
    cache = getattr(request.app.state, "dual_teacher_tenant_engines", None)
    if cache is None:
        cache = {}
        request.app.state.dual_teacher_tenant_engines = cache
    if tenant_key not in cache:
        tenant_root = root / tenant_key
        tenant_root.mkdir(parents=True, exist_ok=True)
        os.chmod(tenant_root, 0o700)
        media_root = tenant_root / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        os.chmod(media_root, 0o700)
        engine = DualTeacherEngine(
            db_path=tenant_root / "teacher.db",
            output_dir=media_root,
        )
        os.chmod(tenant_root / "teacher.db", 0o600)
        cache[tenant_key] = engine
    return cache[tenant_key]


def consent_policy_store(request: Request):
    return _service(request, "consent_policy_store")


def voice_studio(request: Request):
    configured = getattr(request.app.state, "voice_studio", None)
    if configured is not None:
        return configured
    consent_store = _service(request, "consent_policy_store")
    model_id = os.getenv(
        "BUDDY_QWEN3_TTS_MODEL_ID",
        "mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit",
    )
    engine = Qwen3MLXSpeechEngine(
        model_id=model_id,
        model_path=os.getenv("BUDDY_QWEN3_TTS_MODEL_PATH") or None,
        revision=os.getenv("BUDDY_QWEN3_TTS_REVISION") or None,
    )
    configured = VoiceStudio(consent_store, engine)
    request.app.state.voice_studio = configured
    return configured


def educator_authorizer(principal: DualTeacherPrincipal) -> bool:
    # Role claims must be set by the upstream identity provider, never by request data.
    request_roles = getattr(principal, "roles", ())
    return "educator" in request_roles or "tenant_admin" in request_roles


def install_dual_teacher_api(app: FastAPI) -> None:
    """Mount routes. The application must install trusted auth middleware and services."""
    router = create_dual_teacher_router(
        principal_dependency=authenticated_principal,
        engine_dependency=dual_teacher_engine,
        consent_store_dependency=consent_policy_store,
        voice_studio_dependency=voice_studio,
        database_path=os.getenv(
            "BUDDY_DUAL_TEACHER_DB", "artifacts/telemetry/dual_teacher_api.db"
        ),
        educator_authorizer=educator_authorizer,
        assessment_grader=getattr(app.state, "dual_teacher_assessment_grader", None),
        student_membership_verifier=getattr(
            app.state, "dual_teacher_student_membership_verifier", None
        ),
    )
    app.include_router(router)
