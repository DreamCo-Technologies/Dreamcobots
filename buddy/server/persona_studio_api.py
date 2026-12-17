"""FastAPI router factory for authenticated Buddy Persona Studio operations.

The host application must supply its real authentication dependency. This module
intentionally has no caller-controlled tenant/user headers and no default auth.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from buddy.persona.custom_persona_studio import (
    AuthenticatedPrincipal, CustomPersonaStudio, FullCustomPersonaConfig,
    IdentityAssetBinding, PersonaGovernanceError,
)


class AssetBindingRequest(BaseModel):
    asset_id: str = Field(min_length=1, max_length=256)
    modality: str
    source_type: str
    owner_user_id: str = Field(min_length=1, max_length=256)
    consent_grant_id: str | None = None
    spdx_license: str | None = None
    provenance_uri: str | None = None
    provenance_verified: bool = False
    commercial_use: bool = False
    attribution_notice: str | None = None


class PersonaUpsertRequest(BaseModel):
    persona_id: str = Field(min_length=1, max_length=128)
    persona_name: str = Field(default="Buddy", min_length=1, max_length=128)
    primary_language: str = Field(default="en-US", max_length=64)
    secondary_languages: list[str] = Field(default_factory=list, max_length=20)
    dialect: str = Field(default="", max_length=128)
    region_locale: str = Field(default="", max_length=128)
    cultural_identity_presentation: str = Field(default="User-Defined", max_length=256)
    cultural_communication_notes: str = Field(default="", max_length=2000)
    communication_style: str = Field(default="balanced", max_length=64)
    wit_and_curiosity: float = Field(default=0.75, ge=0, le=1)
    directness: float = Field(default=0.80, ge=0, le=1)
    warmth: float = Field(default=0.70, ge=0, le=1)
    expressiveness: float = Field(default=0.85, ge=0, le=1)
    humor_level: float = Field(default=0.60, ge=0, le=1)
    formality_level: float = Field(default=0.35, ge=0, le=1)
    empathy_level: float = Field(default=0.80, ge=0, le=1)
    custom_catchphrases: list[str] = Field(default_factory=list, max_length=30)
    custom_rules: list[str] = Field(default_factory=list, max_length=50)
    custom_boundaries: list[str] = Field(default_factory=list, max_length=50)
    allow_interruption: bool = True
    voice_binding: AssetBindingRequest | None = None
    avatar_binding: AssetBindingRequest | None = None


def _binding(value: AssetBindingRequest | None) -> IdentityAssetBinding | None:
    if value is None:
        return None
    return IdentityAssetBinding(**(value.model_dump() if hasattr(value, "model_dump") else value.dict()))


def create_persona_studio_router(
    *, principal_dependency: Callable,
    studio_dependency: Callable,
    duplex_engine_factory: Callable | None = None,
) -> APIRouter:
    """Create routes only when the host provides trusted auth and storage dependencies.

    duplex_engine_factory(principal, config, compiled_preferences) must return an
    engine whose implementation is already integrated and policy-tested. Without
    it, resolve-duplex fails closed with HTTP 503 rather than pretending activation.
    """
    router = APIRouter(prefix="/api/buddy/persona", tags=["Persona Studio"])

    @router.post("/profiles")
    def save_profile(req: PersonaUpsertRequest,
                     principal: AuthenticatedPrincipal = Depends(principal_dependency),
                     studio: CustomPersonaStudio = Depends(studio_dependency)):
        try:
            values = req.model_dump() if hasattr(req, "model_dump") else req.dict()
            values["tenant_id"] = principal.tenant_id
            values["user_id"] = principal.user_id
            values["voice_binding"] = _binding(req.voice_binding)
            values["avatar_binding"] = _binding(req.avatar_binding)
            cfg = FullCustomPersonaConfig(**values)
            return studio.save_persona(cfg, principal)
        except PersonaGovernanceError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/profiles")
    def list_profiles(principal: AuthenticatedPrincipal = Depends(principal_dependency),
                      studio: CustomPersonaStudio = Depends(studio_dependency)):
        return {"personas": studio.list_personas(principal)}

    @router.get("/profiles/{persona_id}")
    def get_profile(persona_id: str,
                    principal: AuthenticatedPrincipal = Depends(principal_dependency),
                    studio: CustomPersonaStudio = Depends(studio_dependency)):
        try:
            return asdict(studio.get_persona(persona_id, principal))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Persona not found.") from exc
        except PersonaGovernanceError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @router.post("/resolve-duplex")
    def resolve_duplex(payload: dict,
                       principal: AuthenticatedPrincipal = Depends(principal_dependency),
                       studio: CustomPersonaStudio = Depends(studio_dependency)):
        persona_id = payload.get("persona_id") if isinstance(payload, dict) else None
        if not isinstance(persona_id, str) or not persona_id.strip():
            raise HTTPException(status_code=422, detail="persona_id is required.")
        try:
            config = studio.get_persona(persona_id, principal)
            compiled = studio.compile_persona_prompt(persona_id, principal)
            if duplex_engine_factory is None:
                raise HTTPException(status_code=503, detail="Duplex runtime adapter is not configured; no activation occurred.")
            engine = duplex_engine_factory(principal, config, compiled)
            return {"status": "RESOLVED", "persona_id": persona_id,
                    "compiled_preferences": compiled,
                    "voice_asset_id": config.voice_binding.asset_id if config.voice_binding else None,
                    "avatar_asset_id": config.avatar_binding.asset_id if config.avatar_binding else None,
                    "engine_type": type(engine).__name__}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Persona not found.") from exc
        except PersonaGovernanceError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    return router


def consent_policy_authorizer(consent_policy_store):
    """Adapt the existing CAP-11 ConsentPolicyStore to the registry's strict callback.

    The existing store authorizes the authenticated actor, tenant, asset, purpose,
    operation and commercial scope. This adapter additionally pins consent ID,
    modality, and identity owner to the exact grant returned by that decision.
    """
    def authorize(*, tenant_id: str, authenticated_requester_id: str, asset_id: str,
                  asset_owner_id: str, consent_id: str, modality: str,
                  purpose: str, operation: str,
                  synthetic_disclosure_provided: bool = False,
                  attribution_included: bool = False) -> bool:
        record = consent_policy_store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            asset_id=asset_id,
            purpose=purpose,
            operation=operation,
            require_commercial=False,
            synthetic_disclosure_provided=synthetic_disclosure_provided,
            attribution_included=attribution_included,
        )
        return (
            record.get("consent_id") == consent_id
            and record.get("modality") == modality
            and record.get("owner_id") == asset_owner_id
        )
    return authorize
