"""Local FastAPI endpoints for canonical 65-MasterBot status and governed dispatch."""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from buddy.fleet_runtime.masterbot_registry import MasterBotRegistryBridge

division_router = APIRouter(prefix="/api/buddy/divisions", tags=["Buddy MasterBot Divisions"])
_bridge: MasterBotRegistryBridge | None = None


def get_division_bridge() -> MasterBotRegistryBridge:
    global _bridge
    if _bridge is None:
        configured = os.getenv("DREAMCO_BUDDY_EVIDENCE_DB")
        _bridge = MasterBotRegistryBridge(db_path=Path(configured) if configured else None)
    return _bridge


def set_division_bridge_for_tests(bridge: MasterBotRegistryBridge | None) -> None:
    """Replace the process-local bridge in tests; production callers must not use this."""
    global _bridge
    _bridge = bridge


def _require_api_token(token: str | None) -> None:
    expected = os.getenv("DREAMCO_DIVISION_API_TOKEN")
    if not expected:
        raise HTTPException(status_code=503, detail="Division API write token is not configured.")
    if not token or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="A valid X-Buddy-Token is required.")


class DivisionDispatchRequest(BaseModel):
    lane: int | None = Field(default=None, ge=1, le=65)
    division_id: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^DIV-(0[1-9]|[1-5][0-9]|6[0-5])$")
    objective: str | None = Field(default=None, min_length=3, max_length=4000)
    task_type: str = Field(min_length=1, max_length=120)
    parameters: dict[str, Any] = Field(default_factory=dict)
    action_level: str = Field(default="sandbox", pattern=r"^(read_only|sandbox)$")

    model_config = ConfigDict(extra="forbid")


@division_router.post("/sync")
def sync_divisions(x_buddy_token: str | None = Header(default=None, alias="X-Buddy-Token")) -> dict[str, Any]:
    """Assess all canonical identities and persist the snapshot to local SQLite."""
    _require_api_token(x_buddy_token)
    try:
        return get_division_bridge().sync()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=f"Division registry sync unavailable: {type(exc).__name__}") from exc


@division_router.get("/status")
def division_status(x_buddy_token: str | None = Header(default=None, alias="X-Buddy-Token")) -> dict[str, Any]:
    """Return fresh readiness assessment and the last persisted SQLite sync state."""
    _require_api_token(x_buddy_token)
    try:
        return get_division_bridge().status()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=f"Division registry unavailable: {type(exc).__name__}") from exc


@division_router.post("/dispatch")
def dispatch_division(
    req: DivisionDispatchRequest,
    x_buddy_token: str | None = Header(default=None, alias="X-Buddy-Token"),
) -> dict[str, Any]:
    """Dispatch only to a uniquely attested sandbox runtime; all other routes fail closed."""
    _require_api_token(x_buddy_token)
    selectors = sum(value is not None for value in (req.lane, req.division_id, req.objective))
    if selectors != 1:
        raise HTTPException(status_code=400, detail="Provide exactly one of lane, division_id, or objective.")
    try:
        return get_division_bridge().dispatch(
            lane=req.lane,
            division_id=req.division_id,
            objective=req.objective,
            task_type=req.task_type,
            parameters=req.parameters,
            action_level=req.action_level,
        )
    except LookupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (OSError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=f"Division dispatch unavailable: {type(exc).__name__}") from exc
