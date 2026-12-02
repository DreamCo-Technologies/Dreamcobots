from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient

from media_studio.server.app import create_app


def _token(secret_hex: str, *, sub="user-1", tenant="tenant-a", projects=None, scopes=None):
    now = int(time.time())
    payload = {
        "sub": sub,
        "tenant_id": tenant,
        "projects": projects or ["project-1"],
        "scopes": scopes or ["consent:invite", "consent:revoke"],
        "iss": "dreamco-identity",
        "aud": "dreamco-media-studio",
        "iat": now,
        "exp": now + 300,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    encoded = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    signature = hmac.new(bytes.fromhex(secret_hex), raw, hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


@pytest.fixture
def client(tmp_path, monkeypatch):
    vault_secret = "a" * 64
    api_secret = "b" * 64
    monkeypatch.setenv("DREAMCO_MEDIA_STUDIO_MODE", "consent-only")
    monkeypatch.setenv("DREAMCO_VAULT_KEY", vault_secret)
    monkeypatch.setenv("DREAMCO_API_TOKEN_HMAC_HEX", api_secret)
    monkeypatch.setenv("DREAMCO_CONSENT_DB", str(tmp_path / "vault.db"))
    monkeypatch.setenv("DREAMCO_EMBEDDINGS_DIR", str(tmp_path / "embeddings"))
    application = create_app()
    with TestClient(application) as test_client:
        yield test_client, api_secret


def test_liveness_does_not_claim_readiness(client):
    test_client, _ = client
    assert test_client.get("/healthz").json() == {"status": "alive"}
    ready = test_client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json()["model_inference_enabled"] is False
    assert ready.json()["production_ready"] is False


def test_invite_requires_authenticated_scoped_project(client):
    test_client, secret = client
    missing = test_client.post("/v1/consent/invites", json={"project_id": "project-1"})
    assert missing.status_code == 401

    token = _token(secret, projects=["other-project"])
    denied = test_client.post(
        "/v1/consent/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert denied.status_code == 403
    assert denied.json()["detail"] == "project_access_denied"


def test_invite_returns_one_time_secret_without_caching(client):
    test_client, secret = client
    token = _token(secret)
    response = test_client.post(
        "/v1/consent/invites",
        json={"project_id": "project-1", "ttl_hours": 12},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert len(body["invite_token"]) >= 32
    assert body["delivery"] == "caller_managed"
    assert "invite_url" not in body


def test_invalid_signature_is_rejected(client):
    test_client, secret = client
    token = _token(secret)[:-1] + ("0" if _token(secret)[-1] != "0" else "1")
    response = test_client.post(
        "/v1/consent/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_revoke_checks_authenticated_owner_and_tenant_project(client):
    test_client, secret = client
    vault = test_client.app.state.vault
    identity = vault.enroll_self(
        owner_id="user-1",
        project_id="tenant-a:project-1",
        display_name="Owner",
        voice_emb=None,
        face_emb=None,
        explicit_consent=True,
    ) if False else None
    # The ledger intentionally refuses an identity without a real embedding.
    import torch
    identity = vault.enroll_self(
        owner_id="user-1",
        project_id="tenant-a:project-1",
        display_name="Owner",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )
    token = _token(secret, tenant="tenant-b")
    response = test_client.post(
        "/v1/consent/revoke",
        json={"project_id": "project-1", "identity_id": identity},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert vault.load_verified_embeddings(identity, "tenant-a:project-1")["voice_emb"].shape == (1, 8)


def test_revoke_succeeds_only_for_owner_in_project(client):
    test_client, secret = client
    import torch
    vault = test_client.app.state.vault
    identity = vault.enroll_self(
        owner_id="user-1",
        project_id="tenant-a:project-1",
        display_name="Owner",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )
    token = _token(secret)
    response = test_client.post(
        "/v1/consent/revoke",
        json={"project_id": "project-1", "identity_id": identity},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    with pytest.raises(PermissionError):
        vault.load_verified_embeddings(identity, "tenant-a:project-1")


def test_request_models_reject_extra_fields(client):
    test_client, secret = client
    token = _token(secret)
    response = test_client.post(
        "/v1/consent/invites",
        json={"project_id": "project-1", "tenant_id": "attacker"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
