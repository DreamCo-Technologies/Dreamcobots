"""Signed media provenance receipts for verified render outputs."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from datetime import datetime, timezone
from typing import Protocol

from media_studio.rights.signing import SignerProtocol, canonical_payload_digest


class EvidenceLedgerProtocol(Protocol):
    def record_media_provenance_receipt(self, receipt: dict, *, signature_verifier) -> str: ...


class MediaProvenanceReceiptEmitter:
    def __init__(self, *, signer: SignerProtocol, evidence_ledger: EvidenceLedgerProtocol,
                 media_root: str | Path):
        if signer is None or evidence_ledger is None:
            raise RuntimeError("FAIL-CLOSED: KMS signer and BuddyEvidenceLedger are required.")
        if getattr(signer, "key_id", "") == "local-test-only" and os.environ.get("BUDDY_SIGNING_MODE", "kms").strip().lower() != "local_test":
            raise RuntimeError("FAIL-CLOSED: production provenance receipts require KMS/HSM signing.")
        self.signer = signer
        self.evidence_ledger = evidence_ledger
        self.media_root = Path(media_root).resolve()

    def emit(self, *, tenant_id: str, creator_buddy_uid: str, media_type: str, title: str,
             render_output: dict, clearances: list[dict], receipt_id: str,
             commit_sha: str, job_id: str, renderer_id: str, model_id: str,
             runtime_metrics: dict, rights_decision_ids: list[str],
             moderation_receipt_id: str) -> dict:
        if not all((tenant_id, creator_buddy_uid, media_type, title, receipt_id, job_id,
                    renderer_id, model_id, moderation_receipt_id)):
            raise ValueError("Tenant, creator, job, renderer, model, moderation, and receipt identities are required.")
        if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit_sha):
            raise ValueError("Exact source commit SHA must be a 40- or 64-character hex digest.")
        if not isinstance(runtime_metrics, dict) or not {"latency_ms", "peak_memory_bytes", "duration_sec"} <= set(runtime_metrics):
            raise ValueError("Measured renderer latency, peak memory, and duration are required.")
        if any(not isinstance(runtime_metrics[key], (int, float)) or runtime_metrics[key] < 0
               for key in ("latency_ms", "peak_memory_bytes", "duration_sec")):
            raise ValueError("Renderer runtime metrics must be non-negative measured numbers.")
        if not isinstance(rights_decision_ids, list) or any(not value for value in rights_decision_ids):
            raise ValueError("Rights decision IDs must be an explicit list of verified decision references.")
        output_path = Path(str(render_output.get("output_path", ""))).resolve()
        try:
            output_path.relative_to(self.media_root)
        except ValueError as exc:
            raise PermissionError("BLOCKED: rendered media output is outside the approved media root.") from exc
        if not output_path.is_file():
            raise FileNotFoundError("Rendered media output does not exist.")
        duration = render_output.get("duration_sec")
        if not isinstance(duration, (int, float)) or duration <= 0:
            raise ValueError("Renderer must provide a positive measured duration.")
        output_digest = hashlib.sha256()
        with output_path.open("rb") as rendered_file:
            for chunk in iter(lambda: rendered_file.read(1024 * 1024), b""):
                output_digest.update(chunk)
        actual_sha256 = output_digest.hexdigest()
        claimed_sha256 = render_output.get("output_sha256")
        if claimed_sha256 and claimed_sha256 != actual_sha256:
            raise ValueError("TAMPER_DETECTED: renderer output hash does not match file bytes.")
        if abs(float(runtime_metrics["duration_sec"]) - float(duration)) > 0.01:
            raise ValueError("Renderer duration metric does not match the verified media duration.")
        payload = {
            "receipt_id": receipt_id,
            "tenant_id": tenant_id,
            "creator_buddy_uid": creator_buddy_uid,
            "media_type": media_type,
            "title": title,
            "commit_sha": commit_sha,
            "job_id": job_id,
            "renderer_id": renderer_id,
            "model_id": model_id,
            "output_sha256": actual_sha256,
            "duration_sec": float(duration),
            "runtime_metrics": runtime_metrics,
            "rights_decision_ids": rights_decision_ids,
            "moderation_receipt_id": moderation_receipt_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "clearances": clearances,
            "kms_key_id": self.signer.key_id,
            "kms_key_version": self.signer.key_version,
            "signature_algorithm": self.signer.algorithm,
            "signing_context": self.signer.signing_context,
        }
        signature = self.signer.sign_digest(canonical_payload_digest(payload))
        receipt = {**payload, "provenance_signature": signature}
        evidence_id = self.evidence_ledger.record_media_provenance_receipt(
            receipt, signature_verifier=self.signer.verify_digest
        )
        if not evidence_id:
            raise RuntimeError("BuddyEvidenceLedger did not return a durable receipt ID.")
        return {**receipt, "evidence_receipt_id": evidence_id}

    def verify(self, receipt: dict) -> bool:
        signature = receipt.get("provenance_signature")
        if not signature or receipt.get("kms_key_id") != self.signer.key_id:
            return False
        payload = {key: value for key, value in receipt.items()
                   if key not in {"provenance_signature", "evidence_receipt_id"}}
        return self.signer.verify_digest(canonical_payload_digest(payload), signature)
