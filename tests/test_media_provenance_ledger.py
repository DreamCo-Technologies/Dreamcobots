import hashlib
import time

import pytest

from buddy.telemetry.evidence_ledger import BuddyEvidenceLedger
from media_studio.rights.signing import LocalHmacSigner, canonical_payload_digest


def test_buddy_evidence_ledger_persists_only_verified_signed_media_receipts(tmp_path):
    ledger = BuddyEvidenceLedger(tmp_path / "buddy_evidence.db")
    signer = LocalHmacSigner(b"x" * 32)
    payload = {
        "receipt_id": "prov-1",
        "tenant_id": "tenant-a",
        "commit_sha": "a" * 40,
        "job_id": "render-job-1",
        "renderer_id": "renderer-local-v1",
        "model_id": "dreamco-media-test-v1",
        "creator_buddy_uid": "creator-a",
        "media_type": "movie",
        "title": "Original short",
        "output_sha256": hashlib.sha256(b"render").hexdigest(),
        "duration_sec": 10.0,
        "timestamp_utc": "2026-12-15T12:00:00+00:00",
        "runtime_metrics": {"render_seconds": 2.5},
        "rights_decision_ids": ["rights-1"],
        "moderation_receipt_id": "moderation-1",
        "clearances": [],
        "kms_key_id": signer.key_id,
        "kms_key_version": "test-v1",
        "signature_algorithm": "HMAC-SHA256",
        "signing_context": "test-only",
    }
    receipt = {**payload, "provenance_signature": signer.sign_digest(canonical_payload_digest(payload))}
    receipt_id = ledger.record_media_provenance_receipt(
        receipt, signature_verifier=signer.verify_digest
    )
    assert len(receipt_id) == 64
    assert ledger.fetch_media_provenance_receipts("creator-a")[0]["receipt_id"] == "prov-1"
    assert ledger.record_media_provenance_receipt(
        receipt, signature_verifier=signer.verify_digest
    ) == receipt_id


def test_buddy_evidence_ledger_rejects_invalid_or_replayed_media_receipts(tmp_path):
    ledger = BuddyEvidenceLedger(tmp_path / "buddy_evidence.db")
    signer = LocalHmacSigner(b"x" * 32)
    payload = {
        "receipt_id": "prov-1",
        "tenant_id": "tenant-a",
        "commit_sha": "a" * 40,
        "job_id": "render-job-1",
        "renderer_id": "renderer-local-v1",
        "model_id": "dreamco-media-test-v1", "creator_buddy_uid": "creator-a",
        "media_type": "music", "title": "Track",
        "output_sha256": hashlib.sha256(b"audio").hexdigest(),
        "duration_sec": 5.0, "timestamp_utc": "2026-12-15T12:00:00+00:00",
        "runtime_metrics": {"render_seconds": 2.5}, "rights_decision_ids": ["rights-1"],
        "moderation_receipt_id": "moderation-1", "clearances": [], "kms_key_id": signer.key_id,
        "tenant_id": "tenant-a", "commit_sha": "a" * 40, "job_id": "render-job-1",
        "renderer_id": "renderer-local-v1", "model_id": "dreamco-media-test-v1",
        "kms_key_version": "test-v1", "signature_algorithm": "HMAC-SHA256", "signing_context": "test-only",
    }
    receipt = {**payload, "provenance_signature": signer.sign_digest(canonical_payload_digest(payload))}
    with pytest.raises(ValueError, match="signature"):
        ledger.record_media_provenance_receipt(
            {**receipt, "title": "tampered"}, signature_verifier=signer.verify_digest
        )
    ledger.record_media_provenance_receipt(receipt, signature_verifier=signer.verify_digest)
    changed = {**payload, "title": "different"}
    changed_receipt = {**changed, "provenance_signature": signer.sign_digest(canonical_payload_digest(changed))}
    with pytest.raises(ValueError, match="replayed"):
        ledger.record_media_provenance_receipt(
            changed_receipt, signature_verifier=signer.verify_digest
        )
