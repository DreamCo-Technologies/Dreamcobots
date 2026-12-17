from __future__ import annotations

import base64
import json

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from buddy.api.world_hub_router import create_world_hub_router
from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub


def _test_seal(payload: dict) -> str:
    encoded = base64.urlsafe_b64encode(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    return "enc:v1:" + encoded


def _test_open(envelope: str) -> dict:
    if not envelope.startswith("enc:v1:"):
        raise ValueError("invalid test envelope")
    raw = base64.urlsafe_b64decode(envelope.removeprefix("enc:v1:").encode("ascii"))
    return json.loads(raw.decode("utf-8"))


def test_world_hub_router_enforces_authenticated_member_consent_and_owner_scope(tmp_path):
    hub = BuddyGlobalIntelligenceHub(
        tmp_path / "router.sqlite3",
        private_data_sealer=_test_seal,
        private_data_opener=_test_open,
    )
    principal = {"value": AuthenticatedPrincipal(tenant_id="tenant-a", user_id="owner-a")}
    app = FastAPI()

    def current_principal():
        return principal["value"]

    app.include_router(create_world_hub_router(
        principal_dependency=current_principal,
        hub_dependency=lambda: hub,
    ))
    client = TestClient(app)

    created = client.post("/api/buddy/world/circle", json={"label": "Family"})
    assert created.status_code == 200
    circle_id = created.json()["circle_id"]

    forged = client.post(
        "/api/buddy/world/circle",
        json={"label": "Forged", "tenant_id": "tenant-b", "owner_user_id": "attacker"},
    )
    assert forged.status_code == 422

    invited = client.post(
        f"/api/buddy/world/circle/{circle_id}/invites",
        json={"member_user_id": "member-a", "display_name": "Member"},
    )
    assert invited.status_code == 200
    member_id = invited.json()["member_id"]

    owner_consent = client.post(
        f"/api/buddy/world/circle/{circle_id}/members/{member_id}/consent"
    )
    assert owner_consent.status_code == 403

    principal["value"] = AuthenticatedPrincipal(tenant_id="tenant-a", user_id="member-a")
    consent = client.post(
        f"/api/buddy/world/circle/{circle_id}/members/{member_id}/consent"
    )
    assert consent.status_code == 200
    ping = client.post(
        f"/api/buddy/world/circle/{circle_id}/members/{member_id}/location",
        json={"lat": 42.68, "lon": -89.01, "city": "Janesville", "battery_pct": 90},
    )
    assert ping.status_code == 200

    principal["value"] = AuthenticatedPrincipal(tenant_id="tenant-b", user_id="owner-a")
    cross_tenant = client.get(f"/api/buddy/world/circle/{circle_id}")
    assert cross_tenant.status_code == 403

    principal["value"] = AuthenticatedPrincipal(tenant_id="tenant-a", user_id="owner-a")
    status = client.get(f"/api/buddy/world/circle/{circle_id}")
    assert status.status_code == 200
    assert status.json()["members"][0]["last_city"] == "Janesville"


def test_world_hub_router_reads_travel_plan_only_for_authenticated_owner(tmp_path):
    def fetcher(url, **kwargs):
        if "nominatim.openstreetmap.org/search" in url:
            return [{
                "display_name": "Madison, Wisconsin, United States",
                "lat": "43.0731",
                "lon": "-89.4012",
                "address": {"city": "Madison", "state": "Wisconsin", "country_code": "us"},
            }]
        raise AssertionError(f"Unexpected external URL: {url}")

    hub = BuddyGlobalIntelligenceHub(
        tmp_path / "travel-router.sqlite3",
        json_fetcher=fetcher,
        private_data_sealer=_test_seal,
        private_data_opener=_test_open,
    )
    created = hub.build_travel_plan(
        "tenant-a", "owner-a", "Janesville, WI", "Madison, WI",
        "2026-12-20", "2026-12-22", 500.0,
    )
    principal = {"value": AuthenticatedPrincipal(tenant_id="tenant-a", user_id="owner-a")}
    app = FastAPI()
    app.include_router(create_world_hub_router(
        principal_dependency=lambda: principal["value"],
        hub_dependency=lambda: hub,
    ))
    client = TestClient(app)

    response = client.get(f"/api/buddy/world/travel/{created['trip_id']}")
    assert response.status_code == 200
    assert response.json() == created

    principal["value"] = AuthenticatedPrincipal(tenant_id="tenant-a", user_id="other-user")
    denied = client.get(f"/api/buddy/world/travel/{created['trip_id']}")
    assert denied.status_code == 404
    denied_delete = client.delete(f"/api/buddy/world/travel/{created['trip_id']}")
    assert denied_delete.status_code == 404

    principal["value"] = AuthenticatedPrincipal(tenant_id="tenant-a", user_id="owner-a")
    deleted = client.delete(f"/api/buddy/world/travel/{created['trip_id']}")
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "deleted"
    missing = client.get(f"/api/buddy/world/travel/{created['trip_id']}")
    assert missing.status_code == 404


def test_world_hub_router_rejects_unauthenticated_requests(tmp_path):
    hub = BuddyGlobalIntelligenceHub(tmp_path / "unauth.sqlite3")
    app = FastAPI()

    def reject_anonymous():
        raise HTTPException(status_code=401, detail="Authentication required")

    app.include_router(create_world_hub_router(
        principal_dependency=reject_anonymous,
        hub_dependency=lambda: hub,
    ))
    response = TestClient(app).post("/api/buddy/world/circle", json={"label": "Family"})
    assert response.status_code == 401
