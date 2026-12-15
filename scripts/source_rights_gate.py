"""Fail-closed validation for dataset-level rights and cryptographically verified provenance."""
from __future__ import annotations

import re
from typing import Any

from scripts.provenance_signature_verifier import (
    ProvenanceVerificationError,
    verify_provenance_signature,
)

ALLOWED_LICENSES = {
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause",
    "CC-BY-4.0", "PUBLIC_DOMAIN", "DREAMCO_INTERNAL_OWNED",
}


def evaluate(manifest: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    provenance: dict[str, str] | None = None
    if manifest.get("rights_review_status") != "APPROVED":
        errors.append("rights_review_not_approved")

    # Never trust signature_status or a non-empty receipt string by themselves.
    try:
        provenance = verify_provenance_signature(manifest)
    except ProvenanceVerificationError:
        errors.append("independently_verified_signed_provenance_required")

    if manifest.get("training_permission") is not True:
        errors.append("training_permission_not_granted")
    if manifest.get("commercial_use_permission") is not True:
        errors.append("commercial_use_permission_not_granted")
    if manifest.get("privacy_review") != "PASSED":
        errors.append("privacy_review_not_passed")

    records = manifest.get("records")
    if not isinstance(records, list) or not records:
        errors.append("dataset_records_missing")
        records = []

    for index, record in enumerate(records):
        prefix = f"record_{index}"
        if not isinstance(record, dict):
            errors.append(f"{prefix}_invalid")
            continue
        if record.get("approval_status") != "APPROVED":
            errors.append(f"{prefix}_not_approved")
        if record.get("privacy_review") != "PASSED":
            errors.append(f"{prefix}_privacy_review_not_passed")
        if record.get("training_permission") is not True:
            errors.append(f"{prefix}_training_permission_missing")
        if record.get("commercial_use_permission") is not True:
            errors.append(f"{prefix}_commercial_permission_missing")
        if not record.get("source_rights_refs"):
            errors.append(f"{prefix}_source_rights_refs_missing")
        license_id = record.get("license_id")
        if license_id not in ALLOWED_LICENSES:
            errors.append(f"{prefix}_license_not_allowlisted")
        if license_id == "DREAMCO_INTERNAL_OWNED" and record.get("ownership_verified") is not True:
            errors.append(f"{prefix}_dreamco_ownership_not_verified")
        content_hash = record.get("content_sha256")
        if not isinstance(content_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", content_hash):
            errors.append(f"{prefix}_content_hash_invalid")

    return {
        "eligible_for_training_gate": not errors,
        "errors": sorted(set(errors)),
        "provenance_verification": provenance,
        "training_started": False,
        "note": (
            "This is a rights/provenance preflight only. Signature verification uses an externally "
            "pinned Ed25519 key; the canonical five-prerequisite training gate and worker must "
            "independently authorize execution."
        ),
    }
