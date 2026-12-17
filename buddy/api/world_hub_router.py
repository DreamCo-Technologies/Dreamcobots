"""Authenticated FastAPI adapter for Buddy Global Intelligence Hub.

The host must inject its real authenticated-principal dependency and service
dependency. There is deliberately no anonymous/global singleton router.
"""
from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub, GlobalHubError


class TravelPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: str = Field(min_length=1, max_length=300)
    destination: str = Field(min_length=1, max_length=300)
    start_date: str = Field(min_length=10, max_length=10)
    end_date: str = Field(min_length=10, max_length=10)
    budget_usd: float = Field(gt=0, allow_inf_nan=False)


class CircleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=100)


class CircleInviteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    member_user_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    relation_label: str = Field(default="Family/Friend", min_length=1, max_length=64)


class GeofenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=100)
    center_lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    center_lon: float = Field(ge=-180, le=180, allow_inf_nan=False)
    radius_miles: float = Field(default=2.0, ge=0.05, le=100, allow_inf_nan=False)


class LocationPingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)
    city: str = Field(default="", max_length=120)
    battery_pct: int | None = Field(default=None, ge=0, le=100)
    sos_active: bool = False


def create_world_hub_router(
    *,
    principal_dependency: Callable,
    hub_dependency: Callable,
) -> APIRouter:
    """Build routes only when the host supplies real authentication and storage."""
    router = APIRouter(prefix="/api/buddy/world", tags=["Buddy Global Intelligence"])

    def map_error(exc: Exception) -> HTTPException:
        if isinstance(exc, PermissionError):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, KeyError):
            return HTTPException(status_code=404, detail="Requested resource was not found.")
        if isinstance(exc, GlobalHubError):
            return HTTPException(status_code=422, detail=str(exc))
        return HTTPException(status_code=503, detail="Global intelligence service is unavailable.")

    @router.get("/brief")
    def location_brief(
        location: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        del principal
        try:
            geo = hub.resolve_location(location)
            if not geo.get("found"):
                raise HTTPException(status_code=404, detail="Location was not found.")
            country = hub.get_country_profile(geo["country_code"])
            return {
                "geography": geo,
                "country_profile": country,
                "living_standards": hub.get_living_standards(geo["country_code"]),
                "local_facilities": hub.find_local_facilities(geo["lat"], geo["lon"]),
                "funding_resources": hub.find_funding_resources(
                    geo.get("city", ""), geo.get("state", ""), geo["country_code"]
                ),
                "cultural_context": hub.get_cultural_brief(
                    geo.get("city", ""), geo.get("state", ""), geo["country_code"],
                    country.get("languages", []),
                ),
            }
        except HTTPException:
            raise
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.post("/travel/plan")
    def create_travel_plan(
        req: TravelPlanRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.build_travel_plan(
                principal.tenant_id, principal.user_id, req.origin, req.destination,
                req.start_date, req.end_date, req.budget_usd,
            )
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.get("/travel/{trip_id}")
    def get_travel_plan(
        trip_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.get_travel_plan(principal.tenant_id, principal.user_id, trip_id)
        except (GlobalHubError, PermissionError, KeyError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.delete("/travel/{trip_id}")
    def delete_travel_plan(
        trip_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.delete_travel_plan(principal.tenant_id, principal.user_id, trip_id)
        except (GlobalHubError, PermissionError, KeyError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.post("/circle")
    def create_circle(
        req: CircleCreateRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.create_circle(principal.tenant_id, principal.user_id, req.label)
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.post("/circle/{circle_id}/invites")
    def invite_member(
        circle_id: str,
        req: CircleInviteRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.invite_member(
                principal.tenant_id, principal.user_id, circle_id,
                req.member_user_id, req.display_name, req.relation_label,
            )
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.post("/circle/{circle_id}/members/{member_id}/consent")
    def grant_consent(
        circle_id: str,
        member_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.grant_member_consent(
                principal.tenant_id, principal.user_id, circle_id, member_id
            )
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.delete("/circle/{circle_id}/members/{member_id}/consent")
    def revoke_consent(
        circle_id: str,
        member_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.revoke_member_consent(
                principal.tenant_id, principal.user_id, circle_id, member_id
            )
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.post("/circle/{circle_id}/geofences")
    def add_geofence(
        circle_id: str,
        req: GeofenceRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.add_geofence(
                principal.tenant_id, principal.user_id, circle_id, req.label,
                req.center_lat, req.center_lon, req.radius_miles,
            )
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.post("/circle/{circle_id}/members/{member_id}/location")
    def update_location(
        circle_id: str,
        member_id: str,
        req: LocationPingRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.update_member_location(
                principal.tenant_id, principal.user_id, circle_id, member_id,
                req.lat, req.lon, req.city, req.battery_pct, req.sos_active,
            )
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    @router.get("/circle/{circle_id}")
    def circle_status(
        circle_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        hub: BuddyGlobalIntelligenceHub = Depends(hub_dependency),
    ) -> dict:
        try:
            return hub.get_circle_status(principal.tenant_id, principal.user_id, circle_id)
        except (GlobalHubError, PermissionError, OSError, ValueError) as exc:
            raise map_error(exc) from exc

    return router
