from __future__ import annotations

import hashlib
import json
import stat
from dataclasses import replace

import pytest

from media_studio.core.consent_policy import ConsentPolicyStore
from media_studio.rights.signing import LocalHmacSigner
from services.creator_pipeline import (
    AssetBinding,
    CreatorAuthorizationError,
    CreatorBackendUnavailable,
    CreatorPipeline,
    CreatorPipelineError,
    CreatorProductionRequest,
    CreatorStateError,
    RenderedArtifact,
    PRODUCTION_TYPES,
)


class ApprovedModels:
    def verify_model(self, model_id, *, commercial_use):
        return {"decision": "approved", "commercial_use_allowed": True, "model_id": model_id, "checkpoint_sha256": "a" * 64, "license_id": "Apache-2.0"}


class ApprovedAssetRights:
    def __init__(self, license_id="CC0-1.0", attribution_notice=None):
        self.license_id = license_id
        self.attribution_notice = attribution_notice

    def verify_asset(self, asset_id, modality, *, source_type, commercial_use):
        return {
            "decision": "approved", "asset_id": asset_id, "modality": modality,
            "license_id": self.license_id, "provenance_sha256": "b" * 64,
            "commercial_use_allowed": True, "attribution_notice": self.attribution_notice,
        }


class StubRenderer:
    # Test-only renderer explicitly advertises its fixture capabilities; the
    # production service still rejects renderers without this declaration.
    supported_production_types = frozenset(PRODUCTION_TYPES)

    def __init__(self, callback=None):
        self.callback = callback

    def render(self, request, *, tenant_id, authenticated_owner_id):
        if self.callback:
            self.callback()
        return [
            RenderedArtifact("final.mp4", "video/mp4", b"validated-test-render"),
            RenderedArtifact("captions.vtt", "text/vtt", b"WEBVTT\n\n"),
        ]


def build_store(tmp_path):
    return ConsentPolicyStore(
        tmp_path / "consent.db", b"c" * 32,
        consent_verifier=lambda subject, attestation, context: attestation == "creator confirms authorized voice use",
        signer=LocalHmacSigner(b"c" * 32),
    )


def grant(store, *, commercial=True):
    store.create_self_consent(
        tenant_id="tenant-1",
        authenticated_subject_id="creator-1",
        asset_id="voice-1",
        modality="voice",
        allowed_purposes=["commercials"],
        allowed_operations=["generate"],
        commercial_permitted=commercial,
        consent_attestation="creator confirms authorized voice use",
    )


def request(*, commercial=True, assets=None):
    return CreatorProductionRequest(
        production_type="commercial",
        title="DreamCo launch spot",
        brief="A cinematic 30 second product launch video with narration.",
        model_ids=("approved-video-model", "approved-voice-model"),
        assets=assets if assets is not None else (AssetBinding("voice-1", "voice"),),
        duration_seconds=30,
        aspect_ratio="16:9",
        commercial_intent=commercial,
        attribution_text="Attribution for the consenting voice owner.",
        synthetic_disclosure_text="This media contains AI-generated voice content.",
    )


def pipeline(tmp_path, store, renderer=None, models=None, asset_rights=None):
    return CreatorPipeline(
        consent_store=store,
        model_verifier=models or ApprovedModels(),
        asset_rights_verifier=asset_rights,
        renderer=renderer or StubRenderer(),
        db_path=tmp_path / "jobs.db",
        artifact_root=tmp_path / "artifacts",
    )


def test_identity_generation_requires_explicit_disclosure_and_attribution(tmp_path):
    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store)
    incomplete = replace(request(), synthetic_disclosure_text="")
    with pytest.raises(CreatorAuthorizationError, match="asset consent"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="missing-disclosure", request=incomplete,
        )


def test_submit_execute_persists_artifacts_and_provenance_manifest(tmp_path):
    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store)
    job = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="youtube-launch-001", request=request(),
    )
    assert job["status"] == "PENDING"
    result = service.execute(
        tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"],
    )
    assert result["status"] == "SUCCEEDED"
    manifest_path = tmp_path / "artifacts" / result["result"]["manifest_relative_path"]
    manifest = json.loads(manifest_path.read_text())
    assert manifest["request_sha256"] == job["request_sha256"]
    assert manifest["commercial_intent"] is True
    assert manifest["model_authorizations"][0]["checkpoint_sha256"] == "a" * 64
    assert manifest["asset_authorizations"][0]["source_type"] == "self"
    assert manifest["rights_statement"].startswith("Requested-scope checks passed")
    artifact = manifest["artifacts"][0]
    stored = tmp_path / "artifacts" / artifact["relative_path"]
    assert hashlib.sha256(stored.read_bytes()).hexdigest() == artifact["sha256"]


def test_idempotency_reuses_same_job_but_rejects_different_request(tmp_path):
    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store)
    first = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="same-key", request=request(),
    )
    again = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="same-key", request=request(),
    )
    assert first["job_id"] == again["job_id"]
    changed = CreatorProductionRequest(
        production_type="commercial", title="Changed", brief="Changed brief",
        model_ids=("approved-video-model",), assets=(AssetBinding("voice-1", "voice"),),
        duration_seconds=30, commercial_intent=True,
        attribution_text="Attribution for the consenting voice owner.",
        synthetic_disclosure_text="This media contains AI-generated voice content.",
    )
    with pytest.raises(CreatorStateError, match="different request"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="same-key", request=changed,
        )


def test_revocation_during_render_prevents_artifact_persistence(tmp_path):
    store = build_store(tmp_path)
    grant(store)

    def revoke():
        store.revoke(tenant_id="tenant-1", authenticated_actor_id="creator-1", asset_id="voice-1")

    service = pipeline(tmp_path, store, renderer=StubRenderer(revoke))
    job = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="revoke-mid-render", request=request(),
    )
    with pytest.raises(CreatorAuthorizationError):
        service.execute(
            tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"],
        )
    failed = service.get_job(
        tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"],
    )
    assert failed["status"] == "FAILED"
    assert failed["error_code"] == "CreatorAuthorizationError"
    assert not list((tmp_path / "artifacts").rglob("final.mp4"))


def test_commercial_rights_are_required_for_each_identity_asset(tmp_path):
    store = build_store(tmp_path)
    grant(store, commercial=False)
    service = pipeline(tmp_path, store)
    with pytest.raises(CreatorAuthorizationError):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="no-commercial-rights", request=request(),
        )


def test_model_registry_must_approve_commercial_use(tmp_path):
    class PersonalOnly:
        def verify_model(self, model_id, *, commercial_use):
            return {"decision": "approved", "commercial_use_allowed": False, "model_id": model_id, "checkpoint_sha256": "a" * 64, "license_id": "Apache-2.0"}

    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store, models=PersonalOnly())
    with pytest.raises(CreatorAuthorizationError, match="commercial rights"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="model-rights-denied", request=request(),
        )


def test_missing_renderer_fails_closed_before_creating_a_job(tmp_path):
    import sqlite3

    store = build_store(tmp_path)
    grant(store)
    service = CreatorPipeline(
        consent_store=store, model_verifier=ApprovedModels(), renderer=None,
        db_path=tmp_path / "jobs.db", artifact_root=tmp_path / "artifacts",
    )
    with pytest.raises(CreatorBackendUnavailable, match="no approved media renderer"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="renderer-unavailable", request=request(),
        )
    with sqlite3.connect(tmp_path / "jobs.db") as db:
        count = db.execute("SELECT COUNT(*) FROM creator_jobs").fetchone()[0]
    assert count == 0


def test_renderer_without_capability_declaration_is_blocked(tmp_path):
    class UndeclaredRenderer:
        def render(self, request, *, tenant_id, authenticated_owner_id):
            return [RenderedArtifact("final.mp4", "video/mp4", b"test")]

    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store, renderer=UndeclaredRenderer())
    with pytest.raises(CreatorBackendUnavailable, match="capability set"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="undeclared-renderer", request=request(),
        )


def test_renderer_without_requested_production_type_is_blocked_before_queueing(tmp_path):
    class VoiceOnlyRenderer:
        supported_production_types = frozenset({"voiceover", "podcast", "audiobook"})

        def render(self, request, *, tenant_id, authenticated_owner_id):
            raise AssertionError("unsupported work must never reach render")

    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store, renderer=VoiceOnlyRenderer())
    with pytest.raises(CreatorBackendUnavailable, match="supports production type"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="unsupported-commercial", request=request(),
        )


def test_tenant_and_owner_scoping_prevents_job_disclosure(tmp_path):
    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store)
    job = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="private-job", request=request(),
    )
    with pytest.raises(KeyError):
        service.get_job(tenant_id="tenant-2", authenticated_owner_id="creator-1", job_id=job["job_id"])
    with pytest.raises(KeyError):
        service.get_job(tenant_id="tenant-1", authenticated_owner_id="intruder", job_id=job["job_id"])


def test_renderer_output_names_and_types_are_validated(tmp_path):
    class UnsafeRenderer:
        supported_production_types = frozenset({"commercial"})

        def render(self, request, *, tenant_id, authenticated_owner_id):
            return [RenderedArtifact("../escape", "video/mp4", b"bad")]

    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store, renderer=UnsafeRenderer())
    job = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="unsafe-output", request=request(),
    )
    with pytest.raises(CreatorPipelineError):
        service.execute(
            tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"],
        )
    assert not list(tmp_path.rglob("escape"))



def test_model_registry_cannot_substitute_a_different_model_or_unhashed_checkpoint(tmp_path):
    class MismatchedModel:
        def verify_model(self, model_id, *, commercial_use):
            return {
                "decision": "approved",
                "commercial_use_allowed": True,
                "model_id": "different-model",
                "checkpoint_sha256": "a" * 64,
                "license_id": "Apache-2.0",
            }

    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store, models=MismatchedModel())
    with pytest.raises(CreatorAuthorizationError, match="different model"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="model-substitution", request=request(),
        )


def test_stale_running_jobs_are_failed_and_incomplete_artifacts_removed(tmp_path):
    import sqlite3

    now = [1000.0]
    store = build_store(tmp_path)
    grant(store)
    service = CreatorPipeline(
        consent_store=store, model_verifier=ApprovedModels(), renderer=StubRenderer(),
        db_path=tmp_path / "jobs.db", artifact_root=tmp_path / "artifacts",
        clock=lambda: now[0],
    )
    job = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="interrupted-worker", request=request(),
    )
    with sqlite3.connect(tmp_path / "jobs.db") as db:
        db.execute(
            "UPDATE creator_jobs SET status='RUNNING',updated_at=? WHERE job_id=?",
            (1000.0, job["job_id"]),
        )
    directory = service._artifact_directory("tenant-1", job["job_id"])
    (directory / "partial.mp4").write_bytes(b"partial")
    now[0] = 1100.0
    service.heartbeat(tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"])
    now[0] = 1300.0
    assert service.recover_stale_jobs(stale_after_seconds=300) == 0
    now[0] = 1500.0
    assert service.recover_stale_jobs(stale_after_seconds=300) == 1
    recovered = service.get_job(
        tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"],
    )
    assert recovered["status"] == "FAILED"
    assert recovered["error_code"] == "WorkerInterrupted"
    assert not directory.exists()



def test_database_and_artifact_roots_are_private(tmp_path):
    store = build_store(tmp_path)
    service = pipeline(tmp_path, store)
    assert stat.S_IMODE((tmp_path / "jobs.db").stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / "artifacts").stat().st_mode) == 0o700


def test_aggregate_artifact_limit_fails_before_persisting_outputs(tmp_path):
    store = build_store(tmp_path)
    grant(store)
    service = CreatorPipeline(
        consent_store=store, model_verifier=ApprovedModels(), renderer=StubRenderer(),
        db_path=tmp_path / "jobs.db", artifact_root=tmp_path / "artifacts",
        max_artifact_bytes=24, max_total_artifact_bytes=24,
    )
    job = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="aggregate-limit", request=request(),
    )
    with pytest.raises(CreatorPipelineError, match="aggregate size limit"):
        service.execute(
            tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"],
        )
    assert not list((tmp_path / "artifacts").rglob("final.mp4"))



def test_trusted_worker_runs_a_bounded_pending_job_batch(tmp_path):
    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store)
    first = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="worker-batch-1", request=request(),
    )
    second = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="worker-batch-2", request=request(),
    )
    results = service.run_pending(limit=1)
    assert len(results) == 1
    assert results[0]["status"] == "SUCCEEDED"
    assert service.get_job(
        tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=first["job_id"],
    )["status"] == "SUCCEEDED"
    assert service.get_job(
        tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=second["job_id"],
    )["status"] == "PENDING"



def test_open_source_asset_requires_trusted_provenance_and_commercial_license(tmp_path):
    store = build_store(tmp_path)
    service = pipeline(tmp_path, store, asset_rights=ApprovedAssetRights())
    job = service.submit(
        tenant_id="tenant-1", authenticated_owner_id="creator-1",
        idempotency_key="open-source-voice", request=request(
            assets=(AssetBinding("cc0-voice", "voice", "open_source_licensed"),),
        ),
    )
    result = service.execute(
        tenant_id="tenant-1", authenticated_owner_id="creator-1", job_id=job["job_id"],
    )
    assert result["status"] == "SUCCEEDED"
    manifest = json.loads(
        (tmp_path / "artifacts" / result["result"]["manifest_relative_path"]).read_text()
    )
    assert manifest["asset_authorizations"][0]["license_id"] == "CC0-1.0"
    assert manifest["asset_authorizations"][0]["provenance_sha256"] == "b" * 64


def test_open_source_asset_without_registry_is_blocked(tmp_path):
    store = build_store(tmp_path)
    service = pipeline(tmp_path, store)
    with pytest.raises(CreatorBackendUnavailable, match="asset provenance"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="unverified-open-source", request=request(
                assets=(AssetBinding("unknown-open-source", "voice", "open_source_licensed"),),
            ),
        )


def test_open_source_noncommercial_license_is_blocked_for_commercial_job(tmp_path):
    store = build_store(tmp_path)
    service = pipeline(tmp_path, store, asset_rights=ApprovedAssetRights("CC-BY-NC-4.0"))
    with pytest.raises(CreatorAuthorizationError, match="not commercially approved"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="noncommercial-license", request=request(
                assets=(AssetBinding("nc-voice", "voice", "open_source_licensed"),),
            ),
        )


def test_cc_by_asset_requires_attribution_evidence(tmp_path):
    store = build_store(tmp_path)
    service = pipeline(
        tmp_path, store, asset_rights=ApprovedAssetRights("CC-BY-4.0", attribution_notice=None),
    )
    with pytest.raises(CreatorAuthorizationError, match="attribution"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="missing-attribution", request=request(
                assets=(AssetBinding("cc-by-avatar", "likeness", "open_source_licensed"),),
            ),
        )



def test_self_owned_asset_cannot_be_mislabeled_as_collaborator_consent(tmp_path):
    store = build_store(tmp_path)
    grant(store)
    service = pipeline(tmp_path, store)
    with pytest.raises(CreatorAuthorizationError, match="distinct consenting owner"):
        service.submit(
            tenant_id="tenant-1", authenticated_owner_id="creator-1",
            idempotency_key="false-collaborator-label", request=request(
                assets=(AssetBinding("voice-1", "voice", "collaborator_approved"),),
            ),
        )
