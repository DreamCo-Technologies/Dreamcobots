import hashlib

import pytest

from media_studio.creator.provenance import MediaProvenanceReceiptEmitter
from media_studio.rights.signing import LocalHmacSigner


class EvidenceLedger:
    def __init__(self):
        self.receipts = []

    def record_media_provenance_receipt(self, receipt, *, signature_verifier):
        payload = {key: value for key, value in receipt.items()
                   if key not in {"provenance_signature", "evidence_receipt_id"}}
        from media_studio.rights.signing import canonical_payload_digest
        assert signature_verifier(canonical_payload_digest(payload), receipt["provenance_signature"])
        self.receipts.append(receipt)
        return f"evidence-{len(self.receipts)}"




def emit_receipt(emitter, *, render_output, receipt_id):
    duration = render_output["duration_sec"]
    return emitter.emit(
        tenant_id="tenant-1",
        creator_buddy_uid="creator",
        media_type="movie",
        title="Short",
        render_output=render_output,
        clearances=[],
        receipt_id=receipt_id,
        commit_sha="a" * 40,
        job_id="job-test-1",
        renderer_id="test-renderer",
        model_id="test-model",
        runtime_metrics={"latency_ms": 10.0, "peak_memory_bytes": 1024, "duration_sec": duration},
        rights_decision_ids=[],
        moderation_receipt_id="moderation-test-1",
    )


def test_provenance_receipt_hashes_actual_render_bytes_and_signs(tmp_path, monkeypatch):
    monkeypatch.setenv('BUDDY_SIGNING_MODE', 'local_test')
    output = tmp_path / "render.mp4"
    output.write_bytes(b"actual rendered bytes")
    ledger = EvidenceLedger()
    emitter = MediaProvenanceReceiptEmitter(
        signer=LocalHmacSigner(b"x" * 32), evidence_ledger=ledger, media_root=tmp_path
    )
    receipt = emit_receipt(
        emitter,
        render_output={"output_path": str(output), "duration_sec": 12.5},
        receipt_id="prov-1",
    )
    assert receipt["output_sha256"] == hashlib.sha256(b"actual rendered bytes").hexdigest()
    assert receipt["evidence_receipt_id"] == "evidence-1"
    assert emitter.verify(receipt)
    assert ledger.receipts[0]["receipt_id"] == "prov-1"


def test_provenance_receipt_rejects_outside_root_and_hash_mismatch(tmp_path, monkeypatch):
    monkeypatch.setenv('BUDDY_SIGNING_MODE', 'local_test')
    root = tmp_path / "media"
    root.mkdir()
    outside = tmp_path / "outside.mp4"
    outside.write_bytes(b"not allowed")
    emitter = MediaProvenanceReceiptEmitter(
        signer=LocalHmacSigner(b"x" * 32), evidence_ledger=EvidenceLedger(), media_root=root
    )
    with pytest.raises(PermissionError):
        emit_receipt(
            emitter,
            render_output={"output_path": str(outside), "duration_sec": 2},
            receipt_id="prov-2",
        )
    inside = root / "inside.mp4"
    inside.write_bytes(b"actual")
    with pytest.raises(ValueError, match="hash"):
        emit_receipt(
            emitter,
            render_output={"output_path": str(inside), "duration_sec": 2, "output_sha256": "0" * 64},
            receipt_id="prov-3",
        )
