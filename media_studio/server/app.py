"""Authenticated, consent-ledger API for DreamCo Media Studio.

This service intentionally exposes no biometric upload/enrollment, neural inference,
commercial certification, storyboard, or MP4 rendering routes. The current repository
contains research architectures, not production-validated media models or a complete
project/rights service. Production media mode therefore fails closed.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

try:  # Repository-root invocation: uvicorn media_studio.server.app:app
    from media_studio.core.consent_vault import ConsentVault, ConsentVaultError
except ModuleNotFoundError:  # Standalone package invocation from media_studio/
    from core.consent_vault import ConsentVault, ConsentVaultError


_PROJECT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_TENANT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_bearer = HTTPBearer(auto_error=False)


class MaxBodySizeMiddleware:
    """Buffer and reject oversized bodies before a route or parser sees them."""

    def __init__(self, app, max_bytes: int = 65_536):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        messages = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] == "http.request":
                total += len(message.get("body", b""))
                if total > self.max_bytes:
                    body = json.dumps({"detail": "request_body_too_large"}).encode(
                        "utf-8"
                    )
                    await send(
                        {
                            "type": "http.response.start",
                            "status": 413,
                            "headers": [
                                (b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode()),
                            ],
                        }
                    )
                    await send({"type": "http.response.body", "body": body})
                    return
            messages.append(message)
            if message["type"] == "http.request" and not message.get(
                "more_body", False
            ):
                break
        index = 0

        async def replay_receive():
            nonlocal index
            if index < len(messages):
                message = messages[index]
                index += 1
                return message
            # The body has been replayed. Wait for the real disconnect event; inventing
            # endless empty requests makes streamed file responses spin forever.
            return await receive()

        await self.app(scope, replay_receive, send)


class InviteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    project_id: str = Field(min_length=1, max_length=128, pattern=_PROJECT_RE.pattern)
    ttl_hours: int = Field(default=48, ge=1, le=168)


class ConsentRevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    project_id: str = Field(min_length=1, max_length=128, pattern=_PROJECT_RE.pattern)
    identity_id: str = Field(pattern=r"^id_[0-9a-f]{32}$")


class TokenClaims(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    sub: str = Field(min_length=1, max_length=256)
    tenant_id: str = Field(min_length=1, max_length=128)
    projects: list[str]
    scopes: list[str]
    iss: str
    aud: str | list[str]
    iat: int
    exp: int


def _read_secret_file(variable: str, *, max_bytes: int = 16_384) -> str:
    raw_path = os.getenv(variable, "").strip()
    if not raw_path:
        return ""
    path = Path(raw_path).expanduser()
    try:
        if not path.is_file() or path.stat().st_size > max_bytes:
            raise RuntimeError(
                f"{variable} must point to a regular secret file no larger than {max_bytes} bytes."
            )
        value = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as exc:
        raise RuntimeError(f"{variable} could not be read.") from exc
    if not value:
        raise RuntimeError(f"{variable} is empty.")
    return value


def _vault_key() -> str:
    env_value = os.getenv("DREAMCO_VAULT_KEY", "").strip()
    file_value = _read_secret_file("DREAMCO_VAULT_KEY_FILE", max_bytes=4096)
    if env_value and file_value:
        raise RuntimeError(
            "Set only one of DREAMCO_VAULT_KEY or DREAMCO_VAULT_KEY_FILE."
        )
    return env_value or file_value


def _auth_public_key() -> RSAPublicKey:
    pem_env = os.getenv("DREAMCO_AUTH_PUBLIC_KEY_PEM", "").replace("\\n", "\n").strip()
    pem_file = _read_secret_file("DREAMCO_AUTH_PUBLIC_KEY_FILE")
    if pem_env and pem_file:
        raise RuntimeError(
            "Set only one of DREAMCO_AUTH_PUBLIC_KEY_PEM or DREAMCO_AUTH_PUBLIC_KEY_FILE."
        )
    pem = pem_env or pem_file
    if not pem:
        raise RuntimeError(
            "DREAMCO_AUTH_PUBLIC_KEY_PEM or DREAMCO_AUTH_PUBLIC_KEY_FILE is required; no local token-signing fallback is permitted."
        )
    try:
        key = serialization.load_pem_public_key(pem.encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            "The configured authentication public key is not a valid PEM public key."
        ) from exc
    if not isinstance(key, RSAPublicKey) or key.key_size < 2048:
        raise RuntimeError(
            "The API requires an RSA public key of at least 2048 bits for RS256 verification."
        )
    return key


def _decode_claims(token: str) -> TokenClaims:
    key = _auth_public_key()
    issuer = os.getenv("DREAMCO_TOKEN_ISSUER", "").strip()
    audience = os.getenv("DREAMCO_TOKEN_AUDIENCE", "dreamco-media-studio").strip()
    if not issuer or not audience:
        raise RuntimeError(
            "DREAMCO_TOKEN_ISSUER and DREAMCO_TOKEN_AUDIENCE are required."
        )
    raw = jwt.decode(
        token,
        key=key,
        algorithms=["RS256"],
        issuer=issuer,
        audience=audience,
        leeway=30,
        options={
            "require": [
                "exp",
                "iat",
                "iss",
                "aud",
                "sub",
                "tenant_id",
                "projects",
                "scopes",
            ]
        },
    )
    claims = TokenClaims.model_validate(raw)
    now = int(time.time())
    if (
        claims.iat > now + 30
        or claims.exp <= claims.iat
        or claims.exp - claims.iat > 12 * 60 * 60
    ):
        raise ValueError("Token timestamps or maximum lifetime are invalid.")
    if not _TENANT_RE.fullmatch(claims.tenant_id):
        raise ValueError("Token contains an invalid tenant identifier.")
    if not claims.projects or any(
        not _PROJECT_RE.fullmatch(project) for project in claims.projects
    ):
        raise ValueError("Token contains invalid project grants.")
    if len(set(claims.projects)) != len(claims.projects):
        raise ValueError("Token contains duplicate project grants.")
    if len(set(claims.scopes)) != len(claims.scopes):
        raise ValueError("Token contains duplicate scopes.")
    if any(not scope or len(scope) > 128 for scope in claims.scopes):
        raise ValueError("Token contains invalid scopes.")
    return claims


def _project_scope(claims: TokenClaims, project_id: str, required_scope: str) -> str:
    if required_scope not in claims.scopes:
        raise HTTPException(status_code=403, detail="required_scope_missing")
    if project_id not in claims.projects:
        raise HTTPException(status_code=403, detail="project_access_denied")
    # The existing SQLite ledger is project-scoped. Tenant namespacing prevents
    # project-ID collisions between tenants; user identity always comes from RS256 claims.
    return f"{claims.tenant_id}:{project_id}"


def create_app(vault_factory: Callable[..., ConsentVault] = ConsentVault) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        mode = os.getenv("DREAMCO_MEDIA_STUDIO_MODE", "disabled").strip().lower()
        if mode != "consent-only":
            raise RuntimeError(
                "Media Studio API startup blocked. Only DREAMCO_MEDIA_STUDIO_MODE=consent-only "
                "is currently supported. Production inference is disabled until trained, "
                "independently evaluated models and project/rights integrations are available."
            )
        vault_key = _vault_key()
        if len(vault_key.encode("utf-8")) < 32:
            raise RuntimeError(
                "DREAMCO_VAULT_KEY or its secret file must contain at least 32 bytes; no generated fallback is allowed."
            )
        _auth_public_key()
        if not os.getenv("DREAMCO_TOKEN_ISSUER", "").strip():
            raise RuntimeError("DREAMCO_TOKEN_ISSUER is required.")
        if not os.getenv("DREAMCO_TOKEN_AUDIENCE", "dreamco-media-studio").strip():
            raise RuntimeError(
                "DREAMCO_TOKEN_AUDIENCE must be a non-empty audience identifier."
            )

        db_path = (
            Path(os.getenv("DREAMCO_CONSENT_DB", "data/consent_vault.db"))
            .expanduser()
            .resolve()
        )
        vault_dir = (
            Path(os.getenv("DREAMCO_EMBEDDINGS_DIR", "data/embeddings"))
            .expanduser()
            .resolve()
        )
        db_path.parent.mkdir(parents=True, exist_ok=True)
        vault_dir.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            os.chmod(db_path.parent, 0o700)
            os.chmod(vault_dir, 0o700)

        vault = vault_factory(db_path=str(db_path), vault_dir=str(vault_dir))
        if db_path.exists() and os.name == "posix":
            os.chmod(db_path, 0o600)
        if not vault.verify_audit_chain():
            raise RuntimeError(
                "Consent audit chain verification failed; service startup is blocked."
            )
        application.state.vault = vault
        application.state.ready = True
        try:
            yield
        finally:
            application.state.ready = False

    application = FastAPI(
        title="DreamCo Media Studio Consent API",
        version="0.3.0",
        description=(
            "Consent-ledger API only. Biometric enrollment, neural generation, "
            "commercial certification, and media exports remain disabled."
        ),
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    application.add_middleware(MaxBodySizeMiddleware, max_bytes=65_536)
    allowed_hosts = [
        item.strip()
        for item in os.getenv(
            "DREAMCO_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver"
        ).split(",")
        if item.strip()
    ]
    if not allowed_hosts or "*" in allowed_hosts:
        raise RuntimeError(
            "DREAMCO_ALLOWED_HOSTS must be a non-empty explicit host allowlist."
        )
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    def authenticated_claims(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> TokenClaims:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail="bearer_token_required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            return _decode_claims(credentials.credentials)
        except (jwt.InvalidTokenError, ValueError, RuntimeError):
            raise HTTPException(
                status_code=401,
                detail="invalid_bearer_token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from None

    def ready_vault() -> ConsentVault:
        if not getattr(application.state, "ready", False):
            raise HTTPException(status_code=503, detail="service_not_ready")
        return application.state.vault

    web_dir = Path(__file__).resolve().parent.parent / "web"

    @application.get("/", include_in_schema=False)
    def studio_web_ui() -> Response:
        ui_path = web_dir / "index.html"
        if not ui_path.is_file():
            raise HTTPException(status_code=404, detail="studio_ui_not_installed")
        from fastapi.responses import FileResponse

        return FileResponse(
            ui_path,
            media_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                "Cross-Origin-Resource-Policy": "same-origin",
                "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
            },
        )

    @application.get("/assets/app.js", include_in_schema=False)
    def studio_web_script() -> Response:
        script_path = web_dir / "app.js"
        if not script_path.is_file():
            raise HTTPException(status_code=404, detail="studio_ui_not_installed")
        from fastapi.responses import FileResponse

        return FileResponse(
            script_path,
            media_type="text/javascript",
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'",
            },
        )

    @application.get("/healthz")
    def healthz() -> dict:
        # Liveness only. This endpoint intentionally makes no readiness claim.
        return {"status": "alive"}

    @application.get("/readyz")
    def readyz() -> dict:
        if not getattr(application.state, "ready", False):
            raise HTTPException(status_code=503, detail="service_not_ready")
        vault = application.state.vault
        if not vault.verify_audit_chain():
            raise HTTPException(status_code=503, detail="consent_audit_chain_invalid")
        return {
            "status": "ready",
            "mode": "consent-only",
            "consent_vault": "initialized",
            "audit_chain_valid": True,
            "model_inference_enabled": False,
            "production_ready": False,
        }

    @application.post("/v1/projects/invites", status_code=201)
    def create_friend_invite(
        payload: InviteCreateRequest,
        response: Response,
        claims: TokenClaims = Depends(authenticated_claims),
        vault: ConsentVault = Depends(ready_vault),
    ) -> dict:
        project_key = _project_scope(claims, payload.project_id, "projects:invite")
        try:
            token = vault.create_friend_invite(
                requester_id=claims.sub,
                project_id=project_key,
                ttl_hours=payload.ttl_hours,
            )
        except (ValueError, PermissionError) as exc:
            raise HTTPException(
                status_code=400, detail="invite_request_rejected"
            ) from exc
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        return {
            "invite_token": token,
            "project_id": payload.project_id,
            "invite_type": "project_access_request",
            "consent_granted": False,
            "expires_in_hours": payload.ttl_hours,
            "delivery": "caller_managed",
            "note": "This project invite does not grant voice or likeness consent. No public acceptance or biometric enrollment endpoint is enabled.",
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
            raise HTTPException(
                status_code=403, detail="identity_owner_or_project_mismatch"
            ) from exc
        return {"identity_id": payload.identity_id, "status": "REVOKED"}

    @application.exception_handler(ConsentVaultError)
    async def vault_error_handler(_request, exc: ConsentVaultError):
        # Do not expose ledger internals or paths in API responses.
        return Response(
            content=json.dumps({"detail": "consent_vault_integrity_error"}),
            status_code=503,
            media_type="application/json",
        )

    return application


app = create_app()
