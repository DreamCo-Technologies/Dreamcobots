from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.server.creator_studio_api import create_creator_studio_router
from media_studio.services.creator_pipeline import (
    CreatorAuthorizationError,
    CreatorBackendUnavailable,
    CreatorStateError,
)


class FakePipeline:
    def __init__(self):
        self.submitted = None
        self.job = {"job_id": "crj_test", "status": "PENDING"}
        self.submit_error = None

    def submit(self, **kwargs):
        self.submitted = kwargs
        if self.submit_error:
            raise self.submit_error
        return self.job

    def get_job(self, **kwargs):
        if kwargs["tenant_id"] != "tenant-auth" or kwargs["authenticated_owner_id"] != "owner-auth":
            raise KeyError(kwargs["job_id"])
        return self.job


def build_client():
    pipeline = FakePipeline()
    principal = AuthenticatedPrincipal(tenant_id="tenant-auth", user_id="owner-auth")

    def principal_dependency():
        return principal

    def pipeline_dependency():
        return pipeline

    app = FastAPI()
    app.include_router(create_creator_studio_router(
        principal_dependency=principal_dependency,
        pipeline_dependency=pipeline_dependency,
    ))
    return TestClient(app), pipeline


def payload():
    return {
        "production_type": "youtube_video",
        "title": "First Creator Video",
        "brief": "Create a short educational video with original narration.",
        "model_ids": ["approved-voice", "approved-video"],
        "assets": [{"asset_id": "voice-1", "modality": "voice", "source_type": "self"}],
        "duration_seconds": 45,
        "aspect_ratio": "16:9",
        "commercial_intent": False,
        "visual_style": "1990s hip-hop noir",
        "music_genre": "hip-hop",
        "target_platform": "youtube",
        "script_text": "A short original creator introduction.",
    }


def test_submit_uses_verified_principal_and_returns_accepted_job():
    client, pipeline = build_client()
    response = client.post(
        "/api/buddy/creator/jobs",
        headers={"Idempotency-Key": "creator-video-001"},
        json=payload(),
    )
    assert response.status_code == 202
    assert response.json()["job"]["job_id"] == "crj_test"
    assert pipeline.submitted["tenant_id"] == "tenant-auth"
    assert pipeline.submitted["authenticated_owner_id"] == "owner-auth"
    assert pipeline.submitted["idempotency_key"] == "creator-video-001"
    assert pipeline.submitted["request"].production_type == "youtube_video"
    assert pipeline.submitted["request"].assets[0].source_type == "self"
    assert pipeline.submitted["request"].visual_style == "1990s hip-hop noir"
    assert pipeline.submitted["request"].music_genre == "hip-hop"
    assert pipeline.submitted["request"].target_platform == "youtube"
    assert pipeline.submitted["request"].script_text.startswith("A short original")


def test_request_cannot_override_tenant_or_owner_identity():
    client, pipeline = build_client()
    request = {**payload(), "tenant_id": "attacker-tenant", "user_id": "attacker"}
    response = client.post(
        "/api/buddy/creator/jobs",
        headers={"Idempotency-Key": "forged-principal"},
        json=request,
    )
    assert response.status_code == 422
    assert pipeline.submitted is None


def test_job_lookup_is_scoped_to_authenticated_principal():
    client, _ = build_client()
    response = client.get("/api/buddy/creator/jobs/crj_test")
    assert response.status_code == 200
    assert response.json()["job"]["job_id"] == "crj_test"


def test_idempotency_header_is_required():
    client, pipeline = build_client()
    response = client.post("/api/buddy/creator/jobs", json=payload())
    assert response.status_code == 422
    assert pipeline.submitted is None


def test_authorization_denial_maps_to_forbidden():
    client, pipeline = build_client()
    pipeline.submit_error = CreatorAuthorizationError("consent denied")
    response = client.post(
        "/api/buddy/creator/jobs",
        headers={"Idempotency-Key": "consent-denied"},
        json=payload(),
    )
    assert response.status_code == 403


def test_missing_backend_maps_to_service_unavailable():
    client, pipeline = build_client()
    pipeline.submit_error = CreatorBackendUnavailable("model registry unavailable")
    response = client.post(
        "/api/buddy/creator/jobs",
        headers={"Idempotency-Key": "backend-missing"},
        json=payload(),
    )
    assert response.status_code == 503


def test_invalid_state_maps_to_conflict():
    client, pipeline = build_client()
    pipeline.submit_error = CreatorStateError("idempotency conflict")
    response = client.post(
        "/api/buddy/creator/jobs",
        headers={"Idempotency-Key": "conflict"},
        json=payload(),
    )
    assert response.status_code == 409



def test_open_source_asset_source_type_is_preserved_for_registry_verification():
    client, pipeline = build_client()
    request = payload()
    request["assets"] = [{
        "asset_id": "licensed-voice",
        "modality": "voice",
        "source_type": "open_source_licensed",
    }]
    response = client.post(
        "/api/buddy/creator/jobs",
        headers={"Idempotency-Key": "licensed-voice-001"},
        json=request,
    )
    assert response.status_code == 202
    assert pipeline.submitted["request"].assets[0].source_type == "open_source_licensed"
