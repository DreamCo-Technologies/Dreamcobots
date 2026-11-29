from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stages" / "01_policy_gate"))
from manifest_signer import build_payload, sign_payload, verify_envelope
from run_ticket import sign_ticket, verify_ticket, validate_teacher_permissions


@pytest.fixture
def keys():
    private = Ed25519PrivateKey.generate()
    return private, private.public_key()


def make_manifest(tmp_path, *, license_id="MIT", pii=True, clean=True):
    shard = tmp_path / "shard.jsonl"
    shard.write_text('{"text":"DreamCo authored test"}\n', encoding="utf-8")
    spec = {"path": str(shard), "pillar": "test", "division_id": "01",
            "source_id": "dreamco-test", "license_spdx": license_id,
            "record_count": 1, "token_estimate": 5, "pii_scrubbed": pii,
            "clean_room_verified": clean, "hygiene_reviewer": "reviewer-1",
            "hygiene_approval_ref": "PRIVACY-42"}
    payload = build_payload([spec], manifest_id="test-manifest", owner_entity="DreamCo",
                            reviewer="reviewer-1", approval_ref="RIGHTS-42")
    return shard, payload


def test_manifest_sign_verify_and_shard_tamper_fails(tmp_path, keys):
    private, public = keys
    shard, payload = make_manifest(tmp_path)
    envelope = sign_payload(payload, private)
    assert verify_envelope(envelope, public) == envelope["manifest_sha256"]
    shard.write_text('{"text":"tampered"}\n', encoding="utf-8")
    with pytest.raises(PermissionError, match="tampered"):
        verify_envelope(envelope, public)


def test_noncommercial_license_fails_closed(tmp_path):
    with pytest.raises(PermissionError, match="license"):
        make_manifest(tmp_path, license_id="CC-BY-NC-4.0")


def test_missing_hygiene_attestation_fails_closed(tmp_path):
    with pytest.raises(PermissionError, match="attestations"):
        make_manifest(tmp_path, pii=False)


def test_teacher_default_deny_and_blocked_pattern(tmp_path):
    policy = tmp_path / "teachers.json"
    policy.write_text(json.dumps({"default_action":"DENY","approved_teachers":[],
        "blocked_teachers":[{"teacher_pattern":"restricted_*","reason":"terms prohibit training"}]}))
    with pytest.raises(PermissionError, match="blocked"):
        validate_teacher_permissions(policy, ["restricted_api_x"])
    with pytest.raises(PermissionError, match="lacks explicit"):
        validate_teacher_permissions(policy, ["unknown_teacher"])


def test_ticket_exact_bindings_expiry_and_commercial_release_false(keys):
    private, public = keys
    now = datetime.now(timezone.utc)
    payload = {"schema_version":"1.0.0","ticket_id":"DRMC-TEST",
        "issued_at_utc":now.isoformat(),"expires_at_utc":(now+timedelta(hours=1)).isoformat(),
        "git_commit_sha":"a"*40,"target_model_id":"division_01_adapter","division_id":"01",
        "backbone_id":"buddy-base-v1","run_mode":"qlora","manifest_id":"m1",
        "manifest_sha256":"b"*64,"teacher_policy_sha256":"c"*64,
        "approved_teacher_ids":["human_curated_dreamco_faculty"],"max_token_budget":1000,
        "run_approval_ref":"RUN-1","commercial_sale_cleared":False}
    envelope = sign_ticket(payload, private)
    kwargs = dict(expected_commit="a"*40,manifest_hash="b"*64,teacher_policy_hash="c"*64,
        target_model_id="division_01_adapter",division_id="01",backbone_id="buddy-base-v1",
        run_mode="qlora",now=now)
    assert verify_ticket(envelope, public, **kwargs)["ticket_id"] == "DRMC-TEST"
    with pytest.raises(PermissionError, match="binding mismatch"):
        verify_ticket(envelope, public, **{**kwargs,"expected_commit":"d"*40})
    with pytest.raises(PermissionError, match="not currently valid"):
        verify_ticket(envelope, public, **{**kwargs,"now":now+timedelta(hours=2)})
