from __future__ import annotations

import time

import jwt
import pytest
import torch
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from media_studio.server.app import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    monkeypatch.setenv("DREAMCO_MEDIA_STUDIO_MODE", "consent-only")
    monkeypatch.setenv("DREAMCO_VAULT_KEY", "v" * 64)
    monkeypatch.setenv("DREAMCO_AUTH_PUBLIC_KEY_PEM", public_pem)
    monkeypatch.setenv("DREAMCO_TOKEN_ISSUER", "dreamco-test-issuer")
    monkeypatch.setenv("DREAMCO_TOKEN_AUDIENCE", "dreamco-media-studio")
    monkeypatch.setenv("DREAMCO_CONSENT_DB", str(tmp_path / "vault.db"))
    monkeypatch.setenv("DREAMCO_EMBEDDINGS_DIR", str(tmp_path / "embeddings"))
    monkeypatch.setenv("DREAMCO_ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")
    application = create_app()
    with TestClient(application) as test_client:
        yield test_client, private_key


def _token(private_key, *, sub="user-1", tenant="tenant-a", projects=None, scopes=None,
           issuer="dreamco-test-issuer", audience="dreamco-media-studio", expires_in=300):
    now = int(time.time())
    claims = {
        "sub": sub,
        "tenant_id": tenant,
        "projects": projects if projects is not None else ["project-1"],
        "scopes": scopes if scopes is not None else ["projects:invite", "consent:revoke"],
        "iss": issuer,
        "aud": audience,
        "iat": now,
        "exp": now + expires_in,
    }
    return jwt.encode(claims, private_key, algorithm="RS256")


def test_liveness_does_not_claim_readiness(client):
    test_client, _ = client
    assert test_client.get("/healthz").json() == {"status": "alive"}
    ready = test_client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json()["model_inference_enabled"] is False
    assert ready.json()["production_ready"] is False
    assert ready.json()["audit_chain_valid"] is True


def test_invite_requires_authenticated_scoped_project(client):
    test_client, private_key = client
    missing = test_client.post("/v1/projects/invites", json={"project_id": "project-1"})
    assert missing.status_code == 401

    token = _token(private_key, projects=["other-project"])
    denied = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert denied.status_code == 403
    assert denied.json()["detail"] == "project_access_denied"


def test_invite_returns_one_time_secret_without_caching(client):
    test_client, private_key = client
    token = _token(private_key)
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1", "ttl_hours": 12},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert len(body["invite_token"]) >= 32
    assert body["delivery"] == "caller_managed"
    assert body["invite_type"] == "project_access_request"
    assert body["consent_granted"] is False
    assert "invite_url" not in body
    assert test_client.app.state.vault.verify_audit_chain() is True


def test_invalid_signature_is_rejected(client):
    test_client, private_key = client
    token = _token(private_key)
    prefix, signature = token.rsplit(".", 1)
    signature = ("A" if signature[0] != "A" else "B") + signature[1:]
    token = prefix + "." + signature
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_expired_token_is_rejected(client):
    test_client, private_key = client
    token = _token(private_key, expires_in=-60)
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_wrong_issuer_is_rejected(client):
    test_client, private_key = client
    token = _token(private_key, issuer="attacker-issuer")
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_wrong_audience_is_rejected(client):
    test_client, private_key = client
    token = _token(private_key, audience="another-service")
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_missing_scope_is_rejected(client):
    test_client, private_key = client
    token = _token(private_key, scopes=["consent:read"])
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "required_scope_missing"


def test_revoke_checks_authenticated_owner_and_tenant_project(client):
    test_client, private_key = client
    vault = test_client.app.state.vault
    identity = vault.enroll_self(
        owner_id="user-1",
        project_id="tenant-a:project-1",
        display_name="Owner",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )
    token = _token(private_key, tenant="tenant-b")
    response = test_client.post(
        "/v1/consent/revoke",
        json={"project_id": "project-1", "identity_id": identity},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert vault.load_verified_embeddings(identity, "tenant-a:project-1")["voice_emb"].shape == (1, 8)


def test_revoke_succeeds_only_for_owner_in_project(client):
    test_client, private_key = client
    vault = test_client.app.state.vault
    identity = vault.enroll_self(
        owner_id="user-1",
        project_id="tenant-a:project-1",
        display_name="Owner",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )
    token = _token(private_key)
    response = test_client.post(
        "/v1/consent/revoke",
        json={"project_id": "project-1", "identity_id": identity},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    with pytest.raises(PermissionError):
        vault.load_verified_embeddings(identity, "tenant-a:project-1")
    assert vault.verify_audit_chain() is True


def test_revoke_rejects_tampered_identity_record(client):
    test_client, private_key = client
    vault = test_client.app.state.vault
    identity = vault.enroll_self(
        owner_id="user-1",
        project_id="tenant-a:project-1",
        display_name="Owner",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )
    with vault._connect() as db:
        db.execute("UPDATE identities SET owner_id='attacker' WHERE identity_id=?", (identity,))
    token = _token(private_key)
    response = test_client.post(
        "/v1/consent/revoke",
        json={"project_id": "project-1", "identity_id": identity},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503


def test_audit_chain_detects_event_tampering(client):
    test_client, private_key = client
    vault = test_client.app.state.vault
    vault.create_friend_invite("user-1", "tenant-a:project-1")
    assert vault.verify_audit_chain() is True
    with vault._connect() as db:
        with pytest.raises(Exception, match="audit_events_are_append_only"):
            db.execute("UPDATE audit_events SET event_type='forged' WHERE sequence=1")
        db.execute("DROP TRIGGER audit_events_no_update")
        db.execute("UPDATE audit_events SET event_type='forged' WHERE sequence=1")
    assert vault.verify_audit_chain() is False
    assert test_client.get("/readyz").status_code == 503


def test_oversized_request_is_rejected_before_parsing(client):
    test_client, private_key = client
    token = _token(private_key)
    response = test_client.post(
        "/v1/projects/invites",
        content=b" " * 70_000,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    assert response.status_code == 413


def test_request_models_reject_extra_fields(client):
    test_client, private_key = client
    token = _token(private_key)
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1", "tenant_id": "attacker"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


def test_production_mode_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("DREAMCO_MEDIA_STUDIO_MODE", "production")
    monkeypatch.setenv("DREAMCO_VAULT_KEY", "v" * 64)
    monkeypatch.setenv("DREAMCO_AUTH_PUBLIC_KEY_PEM", "unused")
    monkeypatch.setenv("DREAMCO_TOKEN_ISSUER", "issuer")
    monkeypatch.setenv("DREAMCO_CONSENT_DB", str(tmp_path / "vault.db"))
    monkeypatch.setenv("DREAMCO_EMBEDDINGS_DIR", str(tmp_path / "embeddings"))
    application = create_app()
    with pytest.raises(RuntimeError, match="Only DREAMCO_MEDIA_STUDIO_MODE=consent-only"):
        with TestClient(application):
            pass



def test_startup_requires_vault_key(tmp_path, monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    monkeypatch.setenv("DREAMCO_MEDIA_STUDIO_MODE", "consent-only")
    monkeypatch.delenv("DREAMCO_VAULT_KEY", raising=False)
    monkeypatch.setenv("DREAMCO_AUTH_PUBLIC_KEY_PEM", public_pem)
    monkeypatch.setenv("DREAMCO_TOKEN_ISSUER", "dreamco-test-issuer")
    monkeypatch.setenv("DREAMCO_CONSENT_DB", str(tmp_path / "vault.db"))
    monkeypatch.setenv("DREAMCO_EMBEDDINGS_DIR", str(tmp_path / "embeddings"))
    with pytest.raises(RuntimeError, match="DREAMCO_VAULT_KEY must contain at least 32 bytes"):
        with TestClient(create_app()):
            pass



def test_invite_expiry_is_covered_by_record_signature(client):
    test_client, _ = client
    vault = test_client.app.state.vault
    vault.create_friend_invite("user-1", "tenant-a:project-1")
    with vault._connect() as db:
        db.execute("UPDATE invites SET expires_at=expires_at+86400")
    assert vault.verify_audit_chain() is False
    assert test_client.get("/readyz").status_code == 503


def test_failed_friend_enrollment_rolls_back_invite_redemption(client):
    test_client, _ = client
    vault = test_client.app.state.vault
    invite = vault.create_friend_invite("user-1", "tenant-a:project-1")
    with pytest.raises(ValueError, match="at least one embedding"):
        vault.redeem_friend_invite(
            invite, "friend-1", "Friend", explicit_consent=True
        )
    assert vault.verify_audit_chain() is True
    identity = vault.redeem_friend_invite(
        invite,
        "friend-1",
        "Friend",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )
    assert identity.startswith("id_")
    assert vault.verify_audit_chain() is True



def test_request_models_reject_boolean_for_integer_ttl(client):
    test_client, private_key = client
    token = _token(private_key)
    response = test_client.post(
        "/v1/projects/invites",
        json={"project_id": "project-1", "ttl_hours": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422



def test_startup_requires_nonempty_token_audience(tmp_path, monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    monkeypatch.setenv("DREAMCO_MEDIA_STUDIO_MODE", "consent-only")
    monkeypatch.setenv("DREAMCO_VAULT_KEY", "v" * 64)
    monkeypatch.setenv("DREAMCO_AUTH_PUBLIC_KEY_PEM", public_pem)
    monkeypatch.setenv("DREAMCO_TOKEN_ISSUER", "dreamco-test-issuer")
    monkeypatch.setenv("DREAMCO_TOKEN_AUDIENCE", " ")
    monkeypatch.setenv("DREAMCO_CONSENT_DB", str(tmp_path / "vault.db"))
    monkeypatch.setenv("DREAMCO_EMBEDDINGS_DIR", str(tmp_path / "embeddings"))
    with pytest.raises(RuntimeError, match="DREAMCO_TOKEN_AUDIENCE must be a non-empty"):
        with TestClient(create_app()):
            pass
