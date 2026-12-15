import hashlib
import io
import json
import os
import sqlite3
import time
import zipfile

import pytest

from buddy_os.data_sovereignty.data_reclaimer import (
    DataSource, DataSourceRegistry, build_portability_request,
    export_manifest, ingest_provider_archive,
)
from buddy_os.learning.app_workflow_analyzer import AppWorkflowAnalyzer, WorkflowEvent
from media_studio.rights.consent_ledger import LicenseTerms, MutualConsentVault
from media_studio.creator.feed_and_studio import CreatorStudio, split_revenue


class FakeAdapter:
    def describe(self):
        return DataSource("photo-app", "Photo App", ("photos", "albums"),
                          ("export_request",), ("Some metadata is provider-restricted",))
    def request_export(self, categories):
        return {"status": "REQUESTED", "categories": list(categories)}


def test_registry_only_lists_registered_sources_and_limits_export():
    registry = DataSourceRegistry()
    registry.register(FakeAdapter())
    assert [item.source_id for item in registry.discover()] == ["photo-app"]
    assert registry.request_export("photo-app", ["photos"])["status"] == "REQUESTED"
    with pytest.raises(ValueError):
        registry.request_export("photo-app", ["private_messages"])
    with pytest.raises(PermissionError):
        registry.request_export("unknown", ["photos"])


def test_portability_request_requires_user_review_and_never_opts_into_training():
    source = FakeAdapter().describe()
    request = build_portability_request(source, "owner@example.test", ["photos"], "US-CA")
    assert request["provider_submission"] == "USER_REVIEW_AND_SUBMISSION_REQUIRED"
    assert request["training_allowed"] is False


def test_archive_ingest_streams_to_encrypted_sink_and_marks_training_false():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("photos/a.txt", "private-photo-metadata")
    received = []
    result = ingest_provider_archive(
        buffer.getvalue(), owner_id="owner-a", source_id="photo-app",
        encrypted_vault_writer=lambda owner, source, path, stream, metadata:
            received.append((owner, source, path, stream.read(), metadata)))
    assert result.item_count == 1
    assert received[0][3] == b"private-photo-metadata"
    assert received[0][4]["training_allowed"] is False


def test_archive_path_traversal_is_rejected():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("../escape.txt", "no")
    with pytest.raises(ValueError):
        ingest_provider_archive(buffer.getvalue(), owner_id="u", source_id="s",
                                encrypted_vault_writer=lambda *args: None)


def test_export_manifest_blocks_cross_owner_and_requires_hash():
    with pytest.raises(PermissionError):
        export_manifest("alice", [{"owner_id": "bob", "sha256": "a" * 64}])
    assert export_manifest("alice", [{"owner_id": "alice", "sha256": "a" * 64}])["training_allowed"] is False


def test_workflow_observer_requires_opt_in_and_proposes_repeated_workflow():
    analyzer = AppWorkflowAnalyzer()
    event = WorkflowEvent("alice", "app-x", "export_csv", ("report",), "csv",
                          "2026-01-01T00:00:00Z", "evt-1")
    with pytest.raises(PermissionError):
        analyzer.record(event)
    analyzer.grant_observation("alice", "app-x")
    analyzer.record(event)
    analyzer.record(event)  # idempotent duplicate
    analyzer.record(WorkflowEvent("alice", "app-x", "export_csv", ("report",), "csv",
                                  "2026-01-02T00:00:00Z", "evt-2"))
    proposals = analyzer.propose_workflows("alice", "app-x")
    assert proposals[0]["repetitions"] == 2
    assert proposals[0]["shared_training_allowed"] is False
    analyzer.revoke_observation("alice", "app-x")
    with pytest.raises(PermissionError):
        analyzer.propose_workflows("alice", "app-x")


@pytest.fixture(autouse=True)
def enable_creator_contract_flags(monkeypatch):
    monkeypatch.setenv("BUDDY_SIGNING_MODE", "local_test")
    monkeypatch.setenv("BUDDY_WORKFLOW_MEMORY_MODE", "local_test")
    monkeypatch.setenv("PUBLIC_CREATOR_ONBOARDING", "true")
    monkeypatch.setenv("COMMERCIAL_LICENSING_ENABLED", "true")


def make_vault():
    connection = sqlite3.connect(":memory:")
    return MutualConsentVault(
        connection, b"x" * 32,
        lambda uid: uid in {"alice", "bob"},
        lambda owner, digest, provenance, synthetic: provenance.get("rights") in {"verified", "self_attested"},
        commercial_identity_verifier=lambda uid: uid in {"alice", "bob"},
    )


def make_asset(vault):
    return vault.register_asset("alice", "voice", hashlib.sha256(b"voice").hexdigest(),
                                provenance={"origin": "owner_uploaded", "rights": "verified"})


def make_terms(**overrides):
    values = dict(tier="creator_monetized", purposes=("creator_video",),
                  channels=("buddy_feed",), territory="WORLDWIDE",
                  expires_at=time.time() + 3600, royalty_bps=1500, price_cents=0)
    values.update(overrides)
    return LicenseTerms(**values)


def test_voice_license_requires_two_verified_accounts_and_acceptance():
    vault = make_vault()
    asset = make_asset(vault)
    with pytest.raises(PermissionError):
        vault.send_or_sell_license(asset_id=asset, owner_buddy_uid="alice",
                                   grantee_buddy_uid="mallory", terms=make_terms())
    offer = vault.send_or_sell_license(asset_id=asset, owner_buddy_uid="alice",
                                       grantee_buddy_uid="bob", terms=make_terms())
    with pytest.raises(PermissionError):
        vault.assert_generation_authorized(requester_buddy_uid="bob", asset_id=asset,
            required_tier="creator_monetized", purpose="creator_video", channel="buddy_feed",
            territory="US", asset_sha256=hashlib.sha256(b"voice").hexdigest())
    vault.accept_license(offer.license_id, "bob")
    result = vault.assert_generation_authorized(requester_buddy_uid="bob", asset_id=asset,
        required_tier="creator_monetized", purpose="creator_video", channel="buddy_feed",
        territory="US", asset_sha256=hashlib.sha256(b"voice").hexdigest())
    assert result["authorized"] is True
    assert result["royalty_bps"] == 1500


def test_license_scope_hash_and_revocation_are_enforced():
    vault = make_vault()
    asset = make_asset(vault)
    offer = vault.send_or_sell_license(asset_id=asset, owner_buddy_uid="alice",
                                       grantee_buddy_uid="bob", terms=make_terms())
    vault.accept_license(offer.license_id, "bob")
    args = dict(requester_buddy_uid="bob", asset_id=asset,
                required_tier="commercial_broadcast", purpose="creator_video",
                channel="buddy_feed", territory="US",
                asset_sha256=hashlib.sha256(b"voice").hexdigest())
    with pytest.raises(PermissionError):
        vault.assert_generation_authorized(**args)
    args["required_tier"] = "creator_monetized"
    args["purpose"] = "advertising"
    with pytest.raises(PermissionError):
        vault.assert_generation_authorized(**args)
    args["purpose"] = "creator_video"
    args["asset_sha256"] = hashlib.sha256(b"changed").hexdigest()
    with pytest.raises(PermissionError):
        vault.assert_generation_authorized(**args)
    vault.revoke_license(offer.license_id, "alice")
    args["asset_sha256"] = hashlib.sha256(b"voice").hexdigest()
    with pytest.raises(PermissionError):
        vault.assert_generation_authorized(**args)


def test_creator_feed_requires_rights_certificate_for_external_assets():
    vault = make_vault()
    asset = make_asset(vault)
    offer = vault.send_or_sell_license(asset_id=asset, owner_buddy_uid="alice",
                                       grantee_buddy_uid="bob", terms=make_terms())
    vault.accept_license(offer.license_id, "bob")
    stored = []
    studio = CreatorStudio(vault.assert_generation_authorized, stored.append)
    post = studio.publish_post(post_id="p1", creator_buddy_uid="bob",
        media_type="video", media_uri="vault://render/1", media_sha256="a" * 64,
        caption="A creator video", asset_uses=[{"asset_id": asset,
        "required_tier": "creator_monetized",
        "asset_sha256": hashlib.sha256(b"voice").hexdigest()}],
        purpose="creator_video", channel="buddy_feed", territory="US", monetization_enabled=True)
    assert post.rights_certificate_hashes
    assert stored == [post]


def test_revenue_split_rejects_over_allocation_and_is_deterministic():
    result = split_revenue(10000, [1500, 500])
    assert result["royalty_shares_cents"] == [1500, 500]
    assert result["creator_cents"] == 8000
    with pytest.raises(ValueError):
        split_revenue(10000, [7000, 4000])


def test_commercial_license_offer_is_blocked_when_release_flag_is_disabled(monkeypatch):
    vault = make_vault()
    monkeypatch.delenv("COMMERCIAL_LICENSING_ENABLED", raising=False)
    asset = make_asset(vault)
    with pytest.raises(PermissionError, match="COMMERCIAL_LICENSING_ENABLED"):
        vault.send_or_sell_license(
            asset_id=asset, owner_buddy_uid="alice", grantee_buddy_uid="bob",
            terms=make_terms(),
        )


def test_public_creator_feed_is_blocked_when_onboarding_flag_is_disabled(monkeypatch):
    vault = make_vault()
    studio = CreatorStudio(vault.assert_generation_authorized, lambda post: None)
    monkeypatch.delenv("PUBLIC_CREATOR_ONBOARDING", raising=False)
    with pytest.raises(PermissionError, match="PUBLIC_CREATOR_ONBOARDING"):
        studio.publish_post(
            post_id="post-blocked", creator_buddy_uid="alice",
            media_type="video", media_uri="vault://render/blocked",
            media_sha256="a" * 64, caption="blocked", asset_uses=[],
            purpose="creator_video", channel="buddy_feed", territory="US",
        )
