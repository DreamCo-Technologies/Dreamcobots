"""Composition root for mounting Dual Teacher with upstream verified auth.

Authentication middleware must populate request.scope['user'] with an authenticated
principal carrying tenant_id, user_id, and roles. Media/KMS services are injected
into app.state by the deployment; missing services return 503, never local mocks.
"""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Request

from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.teaching.dual_teacher_api import create_dual_teacher_router


def authenticated_principal(request: Request) -> AuthenticatedPrincipal:
    user = request.scope.get("user")
    if user is None or not bool(getattr(user, "is_authenticated", False)):
        raise HTTPException(status_code=401, detail="A verified upstream login is required.")
    tenant_id = getattr(user, "tenant_id", None)
    user_id = getattr(user, "user_id", None) or getattr(user, "id", None)
    if not isinstance(tenant_id, str) or not tenant_id.strip() or not isinstance(user_id, str) or not user_id.strip():
        raise HTTPException(status_code=401, detail="Authenticated identity is missing tenant/user claims.")
    return AuthenticatedPrincipal(tenant_id=tenant_id, user_id=user_id)


def _service(request: Request, name: str):
    value = getattr(request.app.state, name, None)
    if value is None:
        raise HTTPException(status_code=503, detail=f"Dual Teacher service '{name}' is not configured.")
    return value


def dual_teacher_engine(request: Request):
    return _service(request, "dual_teacher_engine")


def consent_policy_store(request: Request):
    return _service(request, "consent_policy_store")


def voice_studio(request: Request):
    return _service(request, "voice_studio")


def educator_authorizer(principal: AuthenticatedPrincipal) -> bool:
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
        database_path=os.getenv("BUDDY_DUAL_TEACHER_DB", "artifacts/telemetry/dual_teacher_api.db"),
        educator_authorizer=educator_authorizer,
        assessment_grader=getattr(app.state, "dual_teacher_assessment_grader", None),
    )
    app.include_router(router)
