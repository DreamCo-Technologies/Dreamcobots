"""Authenticated, consent-ledger API for DreamCo Media Studio.

This service deliberately exposes no biometric enrollment, model inference, or MP4
rendering routes: the repository currently contains research architectures, not
production-validated media models or a complete project/rights service.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

try:  # Repository-root invocation: uvicorn media_studio.server.app:app
    from media_studio.core.consent_vault import ConsentVault, ConsentVaultError
except ModuleNotFoundError:  # Standalone package invocation from media_studio/
    from core.consent_vault import ConsentVault, ConsentVaultError


_PROJECT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_IDENTITY_RE = re.compile(r"^id_[0-9a-f]{32}$")
_bearer = HTTPBearer(auto_error=False)


class InviteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    project_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    ttl_hours: int = Field(default=48, ge=1, le=168)


class ConsentRevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    project_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    identity_id: str = Field(pattern=r"^id_[0-9a-f]{32}$")


class TokenClaims(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sub: str = Field(min_length=1, max_length=256)
    tenant_id: str = Field(min_length=1, max_length=128)
    projects: list[str]
    scopes: list[str]
    iss: str
    aud: str
    iat: int
    exp: int


def _b64url_decode(value: str) -> bytes:
    if not value or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("malformed bearer token")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _api_signing_key() -> bytes:
    raw = os.getenv("DREAMCO_API_TOKEN_HMAC_HEX", "")
    if len(raw) != 64:
        raise RuntimeError("DREAMCO_API_TOKEN_HMAC_HEX must be exactly 64 hexadecimal characters.")
    try:
        key = bytes.fromhex(raw)
    except ValueError as exc:
        raise RuntimeError("DREAMCO_API_TOKEN_HMAC_HEX must be hexadecimal.") from exc
    if len(key) != 32:
        raise RuntimeError("DREAMCO_API_TOKEN_HMAC_HEX must decode to 32 bytes.")
    return key


def _decode_claims(token: str) -> TokenClaims:
    parts = token.split(".")
    if len(parts) != 2 or len(parts[1]) != 64:
        raise ValueError("malformed bearer token")
    payload = _b64url_decode(parts[0])
    supplied = parts[1].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", supplied):
        raise ValueError("malformed bearer signature")
    expected = hmac.new(_api_signing_key(), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, supplied):
        raise ValueError("invalid bearer signature")
    try:
        claims = TokenClaims.model_validate(json.loads(payload))
    except Exception as exc:
        raise ValueError("invalid bearer claims") from exc
    now = int(time.time())
    issuer = os.getenv("DREAMCO_TOKEN_ISSUER", "dreamco-identity")
    if claims.iss != issuer or claims.aud != "dreamco-media-studio":
        raise ValueError("invalid bearer issuer or audience")
    if claims.iat > now + 60 or claims.exp <= now or claims.exp <= claims.iat:
        raise ValueError("expired or not-yet-valid bearer token")
    if claims.exp - claims.iat > 12 * 60 * 60:
        raise ValueError("bearer token lifetime exceeds 12 hours")
    if not claims.projects or any(not _PROJECT_RE.fullmatch(p) for p in claims.projects):
        raise ValueError("bearer token has invalid project grants")
    if len(set(claims.projects)) != len(claims.projects):
        raise ValueError("bearer token contains duplicate project grants")
    return claims


def _project_scope(claims: TokenClaims, project_id: str, required_scope: str) -> str:
    if required_scope not in claims.scopes:
        raise HTTPException(status_code=403, detail="required_scope_missing")
    if project_id not in claims.projects:
        raise HTTPException(status_code=403, detail="project_access_denied")
    # The current SQLite ledger is project-scoped, not tenant-aware. Namespace
    # project IDs with the authenticated tenant to prevent cross-tenant collisions.
    return f"{claims.tenant_id}:{project_id}"


def create_app(vault_factory: Callable[..., ConsentVault] = ConsentVault) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        mode = os.getenv("DREAMCO_MEDIA_STUDIO_MODE", "disabled").strip().lower()
        if mode != "consent-only":
            raise RuntimeError(
                "Media Studio API startup blocked. Set DREAMCO_MEDIA_STUDIO_MODE=consent-only. "
                "Production inference is disabled until trained, independently evaluated models "
                "and project/rights integrations are available."
            )
        vault_key = os.getenv("DREAMCO_VAULT_KEY", "")
        if len(vault_key.encode("utf-8")) < 32:
            raise RuntimeError("DREAMCO_VAULT_KEY must contain at least 32 bytes; no generated fallback is allowed.")
        _api_signing_key()

        db_path = Path(os.getenv("DREAMCO_CONSENT_DB", "data/consent_vault.db"))
        vault_dir = Path(os.getenv("DREAMCO_EMBEDDINGS_DIR", "data/embeddings"))
        db_path.parent.mkdir(parents=True, exist_ok=True)
        vault_dir.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            os.chmod(db_path.parent, 0o700)
            os.chmod(vault_dir, 0o700)

        vault = vault_factory(db_path=str(db_path), vault_dir=str(vault_dir))
        if db_path.exists() and os.name == "posix":
            os.chmod(db_path, 0o600)
        application.state.vault = vault
        application.state.ready = True
        try:
            yield
        finally:
            application.state.ready = False

    application = FastAPI(
        title="DreamCo Media Studio Consent API",
        version="0.2.0",
        description=(
            "Consent-ledger API only. Biometric enrollment, neural generation, "
            "commercial certification, and media exports remain disabled."
        ),
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    def authenticated_claims(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> TokenClaims:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="bearer_token_required", headers={"WWW-Authenticate": "Bearer"})
        try:
            return _decode_claims(credentials.credentials)
        except (ValueError, RuntimeError):
            raise HTTPException(status_code=401, detail="invalid_bearer_token", headers={"WWW-Authenticate": "Bearer"})

    def ready_vault() -> ConsentVault:
        if not getattr(application.state, "ready", False):
            raise HTTPException(status_code=503, detail="service_not_ready")
        return application.state.vault

    @application.get("/healthz")
    def healthz() -> dict:
        # Liveness only. This endpoint intentionally makes no readiness claim.
        return {"status": "alive"}

    @application.get("/readyz")
    def readyz() -> dict:
        if not getattr(application.state, "ready", False):
            raise HTTPException(status_code=503, detail="service_not_ready")
        return {
            "status": "ready",
            "mode": "consent-only",
            "consent_vault": "initialized",
            "model_inference_enabled": False,
            "production_ready": False,
        }

    @application.post("/v1/consent/invites", status_code=201)
    def create_friend_invite(
        payload: InviteCreateRequest,
        response: Response,
        claims: TokenClaims = Depends(authenticated_claims),
        vault: ConsentVault = Depends(ready_vault),
    ) -> dict:
        project_key = _project_scope(claims, payload.project_id, "consent:invite")
        try:
            token = vault.create_friend_invite(
                requester_id=claims.sub,
                project_id=project_key,
                ttl_hours=payload.ttl_hours,
            )
        except (ValueError, PermissionError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        return {
            "invite_token": token,
            "project_id": payload.project_id,
            "expires_in_hours": payload.ttl_hours,
            "delivery": "caller_managed",
            "note": "The token is returned once. No public acceptance or biometric enrollment endpoint is enabled.",
        }

    @application.post("/v1/consent/revoke")
    def revoke_identity_consent(
        payload: ConsentRevokeRequest,
        claims: TokenClaims = Depends(authenticated_claims),
        vault: ConsentVault = Depends(ready_vault),
    ) -> dict:
        project_key = _project_scope(claims, payload.project_id, "consent:revoke")
        try:
            vault.revoke(
                identity_id=payload.identity_id,
                actor_user_id=claims.sub,
                project_id=project_key,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="identity_not_found") from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail="identity_owner_or_project_mismatch") from exc
        return {"identity_id": payload.identity_id, "status": "REVOKED"}

    @application.exception_handler(ConsentVaultError)
    async def vault_error_handler(_request, exc: ConsentVaultError):
        return Response(
            content=json.dumps({"detail": "consent_vault_integrity_error"}),
            status_code=503,
            media_type="application/json",
        )

    return application


app = create_app()
