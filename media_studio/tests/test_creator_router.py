import hashlib

from fastapi import FastAPI
from fastapi.testclient import TestClient

from media_studio.creator.feed_and_studio import CreatorStudio
from media_studio.creator.provenance import MediaProvenanceReceiptEmitter
from media_studio.creator.router import mount_creator_studio_router
from media_studio.rights.signing import LocalHmacSigner


class EvidenceLedger:
    def record_media_provenance_receipt(self, receipt, *, signature_verifier):
        from media_studio.rights.signing import canonical_payload_digest
        payload = {key: value for key, value in receipt.items()
                   if key not in {"provenance_signature", "evidence_receipt_id"}}
        assert signature_verifier(canonical_payload_digest(payload), receipt["provenance_signature"])
        return "evidence-1"


class Principal:
    user_id = "creator-1"
    tenant_id = "tenant-1"


class ConsentVault:
    def assert_generation_authorized(self, **kwargs):
        return {"authorized": True, "mode": "SELF_OWNED", "asset_id": kwargs["asset_id"]}


class Renderer:
    def __init__(self, output_path):
        self.output_path = output_path

    def render_media(self, media_type, prompt, asset_ids, job_id):
        return {
            "output_path": str(self.output_path),
            "media_uri": "vault://render/1",
            "duration_sec": 8.0,
            "renderer_id": "test-renderer",
            "model_id": "test-model",
            "runtime_metrics": {"latency_ms": 12.0, "peak_memory_bytes": 1048576, "duration_sec": 8.0},
        }


class Moderation:
    def review_output(self, *, render_output, title, prompt, attribution_text, synthetic_disclosure_text, principal):
        return {
            "approved": True,
            "disclosure_verified": bool(synthetic_disclosure_text.strip() and attribution_text.strip()),
            "receipt_id": "moderation-test-1",
        }


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("BUDDY_SIGNING_MODE", "local_test")
    output = tmp_path / "render.mp4"
    output.write_bytes(b"verified-render")
    posts = []
    studio = CreatorStudio(
        authorize_asset=lambda **kwargs: {"authorized": True, "mode": "SELF_OWNED"},
        persist_post=posts.append,
    )
    emitter = MediaProvenanceReceiptEmitter(
        signer=LocalHmacSigner(b"x" * 32),
        evidence_ledger=EvidenceLedger(),
        media_root=tmp_path,
    )
    app = FastAPI()
    mount_creator_studio_router(
        app,
        principal_dependency=lambda: Principal(),
        consent_vault_dependency=lambda: ConsentVault(),
        renderer_dependency=lambda: Renderer(output),
        creator_studio_dependency=lambda: studio,
        provenance_emitter_dependency=lambda: emitter,
        moderation_dependency=lambda: Moderation(),
        commit_sha_dependency=lambda: "a" * 40,
    )
    return TestClient(app), posts


def payload():
    return {
        "media_type": "movie", "title": "Creator short", "prompt": "A safe original scene",
        "asset_uses": [], "purpose": "creator_video", "channel": "buddy_feed",
        "territory": "US", "monetize_on_feed": False,
        "attribution_text": "Creator's original work and approved voice use.",
        "synthetic_disclosure_text": "This media includes AI-generated elements.",
    }


def test_creator_router_is_mounted_and_public_flag_fails_closed(tmp_path, monkeypatch):
    client, posts = make_client(tmp_path, monkeypatch)
    monkeypatch.delenv("PUBLIC_CREATOR_ONBOARDING", raising=False)
    response = client.post("/api/buddy/creator-studio/render-and-publish", json=payload())
    assert response.status_code == 503
    assert posts == []


def test_creator_router_emits_signed_receipt_and_publishes_only_when_enabled(tmp_path, monkeypatch):
    client, posts = make_client(tmp_path, monkeypatch)
    monkeypatch.setenv("PUBLIC_CREATOR_ONBOARDING", "true")
    response = client.post("/api/buddy/creator-studio/render-and-publish", json=payload())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["published_to_feed"] is True
    assert body["provenance_receipt"]["output_sha256"] == hashlib.sha256(b"verified-render").hexdigest()
    assert body["provenance_receipt"]["evidence_receipt_id"] == "evidence-1"
    assert len(posts) == 1


def test_commercial_creator_publish_stays_locked_when_flag_is_off(tmp_path, monkeypatch):
    client, posts = make_client(tmp_path, monkeypatch)
    monkeypatch.setenv("PUBLIC_CREATOR_ONBOARDING", "true")
    monkeypatch.delenv("COMMERCIAL_LICENSING_ENABLED", raising=False)
    request = payload()
    request["monetize_on_feed"] = True
    response = client.post("/api/buddy/creator-studio/render-and-publish", json=request)
    assert response.status_code == 503
    assert posts == []
