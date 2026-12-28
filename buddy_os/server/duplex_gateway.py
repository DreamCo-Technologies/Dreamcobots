"""Opt-in, single-project WebSocket control gateway for Buddy's persona directives.

This is a control protocol, not an audio/video streaming implementation. It
requires a project-scoped bearer token and ConsentVault validation for custom
voice/avatar identities. Keep the service on a trusted local network; it is not
multi-tenant and must not be exposed as a public endpoint.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import time
from collections import deque
from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from buddy_os.persona.duplex import DuplexPersonaEngine, DuplexSessionController, PersonaTraitProfile


duplex_router = APIRouter(prefix="/api/buddy/duplex", tags=["Buddy Duplex Control"])
_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{1,96}$")
MAX_EVENT_BYTES = 64 * 1024
MAX_EVENTS_PER_MINUTE = 120
EVENT_WINDOW_SECONDS = 60.0


def resolve_consent_bindings(vault: Any, project_id: str, voice_identity_id: str | None, avatar_identity_id: str | None) -> dict[str, str]:
    """Return only verified identity IDs; ConsentVault checks project, signature, revocation and file hashes."""
    bindings: dict[str, str] = {}
    if voice_identity_id:
        record = vault.load_verified_embeddings(voice_identity_id, project_id)
        if record.get("voice_emb") is None:
            raise PermissionError("The consented identity has no voice embedding.")
        bindings["voice_identity_id"] = voice_identity_id
    if avatar_identity_id:
        record = vault.load_verified_embeddings(avatar_identity_id, project_id)
        if record.get("face_emb") is None:
            raise PermissionError("The consented identity has no face embedding.")
        bindings["avatar_identity_id"] = avatar_identity_id
    return bindings


def _authorize(websocket: WebSocket, project_id: str) -> bool:
    expected = os.getenv("DREAMCO_DUPLEX_WS_TOKEN", "")
    allowed_project = os.getenv("DREAMCO_DUPLEX_PROJECT_ID", "")
    supplied = websocket.headers.get("authorization", "")
    if len(expected) < 32 or not allowed_project or not hmac.compare_digest(project_id, allowed_project):
        return False
    if not supplied.startswith("Bearer "):
        return False
    return hmac.compare_digest(supplied[7:], expected)


def _origin_allowed(websocket: WebSocket) -> bool:
    """Allow configured browser origins; native clients may omit Origin."""
    origin = websocket.headers.get("origin")
    if origin is None:
        return True
    configured = {
        value.strip()
        for value in os.getenv("DREAMCO_DUPLEX_ALLOWED_ORIGINS", "").split(",")
        if value.strip()
    }
    if not configured or "*" in configured:
        return False
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    if parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
        return False
    return origin in configured


def _event_rate_limited(received_at: deque[float], now: float) -> bool:
    while received_at and now - received_at[0] >= EVENT_WINDOW_SECONDS:
        received_at.popleft()
    if len(received_at) >= MAX_EVENTS_PER_MINUTE:
        return True
    received_at.append(now)
    return False


def _load_vault():
    # Lazy import avoids loading torch/model dependencies for ordinary Buddy OS startup.
    from media_studio.core.consent_vault import ConsentVault

    return ConsentVault(
        db_path=os.getenv("DREAMCO_CONSENT_VAULT_DB", "data/consent_vault.db"),
        vault_dir=os.getenv("DREAMCO_CONSENT_VAULT_DIR", "data/embeddings"),
    )


@duplex_router.websocket("/ws/{project_id}/{session_id}")
async def duplex_conversation_ws(
    websocket: WebSocket,
    project_id: str,
    session_id: str,
    persona_name: str = "Buddy",
    voice_identity_id: str | None = None,
    avatar_identity_id: str | None = None,
) -> None:
    if not _SESSION_RE.fullmatch(session_id) or not _authorize(websocket, project_id):
        await websocket.close(code=4401, reason="Unauthorized or invalid session.")
        return
    if not _origin_allowed(websocket):
        await websocket.close(code=4403, reason="Browser origin is not allowed.")
        return
    bindings: dict[str, str] = {}
    if voice_identity_id or avatar_identity_id:
        try:
            bindings = resolve_consent_bindings(
                _load_vault(), project_id, voice_identity_id, avatar_identity_id
            )
        except Exception:
            await websocket.close(code=4403, reason="Consent verification failed.")
            return

    profile = PersonaTraitProfile(persona_name=persona_name)
    try:
        profile.validate()
    except ValueError:
        await websocket.close(code=4400, reason="Invalid persona profile.")
        return

    await websocket.accept()
    controller = DuplexSessionController(DuplexPersonaEngine(profile))
    await websocket.send_json({
        "type": "session_ready",
        "project_id": project_id,
        "session_id": session_id,
        "persona_name": profile.persona_name,
        "control_protocol": "json-v1",
        "media_transport": "NOT_IMPLEMENTED",
        "custom_voice_authorized": "voice_identity_id" in bindings,
        "custom_avatar_authorized": "avatar_identity_id" in bindings,
    })
    received_at: deque[float] = deque()
    try:
        while True:
            raw_event = await websocket.receive_text()
            if len(raw_event.encode("utf-8")) > MAX_EVENT_BYTES:
                await websocket.close(code=4409, reason="Event exceeds the configured size limit.")
                return
            if _event_rate_limited(received_at, time.monotonic()):
                await websocket.close(code=4429, reason="Event rate limit exceeded.")
                return
            try:
                event = json.loads(raw_event)
            except (TypeError, ValueError):
                await websocket.close(code=4400, reason="Malformed JSON event.")
                return
            if not isinstance(event, dict):
                await websocket.send_json({"type": "error", "detail": "Event must be a JSON object."})
                continue
            response = controller.handle_incoming_event(event)
            await websocket.send_json(response)
    except WebSocketDisconnect:
        controller.is_speaking = False
