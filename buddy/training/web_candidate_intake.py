"""Prepare local metadata-only WEB review candidates for Foundry review.

Never calls a trainer, fetches a URL, emits training rows, or grants a signed
manifest/ticket. A locally selected consent file pins each reviewed digest and
its requested language/model/method; its declarations are not signatures.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import stat
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from buddy.training.training_gate import canonical_json

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config/model-fleet-120-registry.json"
SHA = re.compile(r"[a-f0-9]{64}\Z")
LANGUAGES = frozenset({"python", "c", "cpp", "rust", "swift"})
METHODS = frozenset({"sft", "qlora"})
MAX_BATCH = 1000
MAX_JSON = 8 * 1024 * 1024


def _digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _receipt_digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("ascii")
    ).hexdigest()


def _hash(value: Any) -> str:
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError("Expected lowercase SHA-256")
    return value


def _same(left: Any, right: Any) -> bool:
    return hmac.compare_digest(_hash(left), _hash(right))


def _expires(value: Any, now: datetime) -> None:
    if not isinstance(value, str) or len(value) > 40:
        raise PermissionError("Rights/consent expiry missing")
    try:
        expires = datetime.fromisoformat(value)
    except ValueError as error:
        raise PermissionError("Rights/consent expiry invalid") from error
    if expires.tzinfo is None or expires <= now:
        raise PermissionError("Rights/consent expired or timezone missing")


def _models(registry: dict) -> dict:
    rows = registry.get("masterbot_models", []) + registry.get("domain_models", [])
    if (
        len(registry.get("masterbot_models", [])) != 65
        or len(registry.get("domain_models", [])) != 55
    ):
        raise ValueError("Canonical 120 target registry required")
    models = {row["model_id"]: row for row in rows}
    if len(models) != 120:
        raise ValueError("Duplicate model identity")
    return models


def prepare(
    receipts: list[dict], consents: list[dict], registry: dict, *, now: datetime
) -> dict:
    """Bind each private candidate to an independently selected local consent.

    Holdout sources are tracked for overlap detection, never accepted into
    training candidates. No raw facts, steps, rationale or license references
    are exported; later supervised compilation requires separate human review
    and the existing signed Foundry manifest and compute ticket.
    """
    if now.tzinfo is None:
        raise ValueError("Timezone-aware clock required")
    if not isinstance(receipts, list) or not isinstance(consents, list):
        raise TypeError("Expected a receipt and a consent array")
    if not 0 < len(receipts) == len(consents) <= MAX_BATCH:
        raise ValueError("Bounded matching receipt and consent batches required")
    if (
        len(canonical_json(receipts)) > MAX_JSON
        or len(canonical_json(consents)) > MAX_JSON
    ):
        raise ValueError("Oversized candidate batch")
    models = _models(registry)
    approvals = {}
    for item in consents:
        if not isinstance(item, dict) or set(item) != {
            "receipt_sha256",
            "source_sha256",
            "rights_manifest_sha256",
            "review_sha256",
            "model_id",
            "model_version",
            "language",
            "method",
            "split",
            "expires_at",
            "user_consented",
            "registry_sha256",
        }:
            raise PermissionError("Incomplete or unexpected local consent")
        key = _hash(item["receipt_sha256"])
        if key in approvals:
            raise PermissionError("Duplicate local consent")
        approvals[key] = item
    seen_receipts = set()
    source_splits = {}
    identities = set()
    entries = []
    holds = 0
    for receipt in receipts:
        if (
            not isinstance(receipt, dict)
            or receipt.get("schema") != "dreamco.authorized_web_review.v1"
        ):
            raise PermissionError("Unsupported source review schema")
        digest = _hash(receipt.get("receipt_sha256"))
        payload = {
            key: value for key, value in receipt.items() if key != "receipt_sha256"
        }
        if digest in seen_receipts or not _same(digest, _receipt_digest(payload)):
            raise PermissionError("Invalid or duplicate receipt digest")
        seen_receipts.add(digest)
        consent = approvals.get(digest)
        if consent is None or consent["user_consented"] is not True:
            raise PermissionError("Explicit local consent required")
        for key in ("source_sha256", "rights_manifest_sha256", "review_sha256"):
            if not _same(receipt.get(key), consent[key]):
                raise PermissionError("Receipt/consent source or review mismatch")
        if not _same(consent["registry_sha256"], _digest(registry)):
            raise PermissionError("Model registry digest mismatch")
        _expires(consent["expires_at"], now)
        rights = receipt.get("rights")
        provider = receipt.get("provider")
        if (
            not isinstance(rights, dict)
            or rights.get("rights_reviewed") is not True
            or rights.get("training_consent") is not True
        ):
            raise PermissionError(
                "Explicit rights review and source training consent required"
            )
        if rights.get("permitted_uses") != ["local_review", "training_candidate"]:
            raise PermissionError("No exact training-candidate rights")
        if not all(
            isinstance(rights.get(key), str) and rights[key].strip()
            for key in (
                "permission_ref",
                "reviewer_ref",
                "attribution",
                "provider_permission_ref",
                "commercial_clearance_ref",
            )
        ):
            raise PermissionError("Source rights evidence missing")
        license_id = rights.get("license")
        if provider == "wikipedia":
            if license_id not in {
                "CC-BY-SA-4.0",
                "CC-BY-SA-3.0",
                "CC-BY-4.0",
                "CC0-1.0",
                "FIRST-PARTY-SYNTHETIC",
            }:
                raise PermissionError("Source license unsupported")
            if (
                license_id.startswith("CC-BY-SA")
                and rights.get("sharealike_reviewed") is not True
            ):
                raise PermissionError("Share-alike review missing")
        elif provider in {"reddit", "youtube"}:
            if license_id not in {
                "RIGHTSHOLDER-EXPRESS-PERMISSION",
                "FIRST-PARTY-SYNTHETIC",
            } or any(
                rights[key] == "not-applicable"
                for key in ("provider_permission_ref", "commercial_clearance_ref")
            ):
                raise PermissionError("Provider or rightsholder clearance absent")
        else:
            raise PermissionError("Unrecognized provider")
        overlap = receipt.get("overlap")
        if (
            not isinstance(overlap, dict)
            or type(overlap.get("shared_fivegrams")) is not int
            or overlap["shared_fivegrams"] != 0
            or overlap.get("ownership_proof") is not False
        ):
            raise PermissionError("Review overlap gate absent")
        if any(
            not isinstance(receipt.get(key), str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", receipt[key])
            for key in ("source_id", "source_revision")
        ):
            raise PermissionError("Invalid source identity")
        identity = (provider, receipt["source_id"])
        if identity in identities:
            raise PermissionError("Reused source identity across candidate/holdout")
        identities.add(identity)
        _expires(rights.get("expires_at"), now)
        if any(
            receipt.get(key) is not False
            for key in (
                "production_ready",
                "independently_verified",
                "raw_content_exported",
            )
        ):
            raise PermissionError("Source truth boundary absent")
        model = models.get(consent["model_id"])
        if model is None or model["model_version"] != consent["model_version"]:
            raise PermissionError("Unknown or wrong-version model assignment")
        if consent["language"] not in LANGUAGES or consent["method"] not in METHODS:
            raise PermissionError("Unrecognized language or supervised method")
        split = receipt.get("split")
        if split not in ("train", "holdout") or split != consent["split"]:
            raise PermissionError("Source split mismatch")
        source = _hash(receipt["source_sha256"])
        if source in source_splits:
            raise PermissionError("Duplicate source or train/holdout overlap")
        source_splits[source] = split
        if split == "holdout":
            if receipt.get("training_candidate_eligible") is not False:
                raise PermissionError("Holdout cannot be training eligible")
            holds += 1
            continue
        if receipt.get("training_candidate_eligible") is not True:
            raise PermissionError("Review not eligible for candidate preparation")
        entries.append(
            {
                "receipt_sha256": digest,
                "source_sha256": source,
                "rights_manifest_sha256": receipt["rights_manifest_sha256"],
                "review_sha256": receipt["review_sha256"],
                "model_id": consent["model_id"],
                "model_version": consent["model_version"],
                "language": consent["language"],
                "method": consent["method"],
                "split": "train",
                "status": "REVIEW_CANDIDATE_ONLY",
                "signed_manifest_required": True,
                "run_ticket_required": True,
                "full_weight_target_credit": False,
            }
        )
    summary = {
        "schema": "dreamco.web_training_intake_summary.v1",
        "holdout_check_scope": "current_batch_only",
        "language_scope": "python_c_cpp_rust_swift_only",
        "review_candidates": len(entries),
        "holdouts_excluded": holds,
        "languages": {
            language: sum(row["language"] == language for row in entries)
            for language in sorted(LANGUAGES)
        },
        "methods": {
            method: sum(row["method"] == method for row in entries)
            for method in sorted(METHODS)
        },
        "training_rows_exported": 0,
        "weight_updates": 0,
        "training_authorized": False,
        "production_ready": False,
    }
    return {
        "schema": "dreamco.web_training_intake_candidates.v1",
        "registry_sha256": _digest(registry),
        "candidates": entries,
        "public_summary": summary,
    }


def _read(path: Path) -> Any:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_JSON:
        raise ValueError("Bounded regular local JSON file required")
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_JSON:
            raise ValueError("Bounded regular local JSON file required")
        raw = file.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON or len(raw) != info.st_size:
        raise ValueError("Oversized or modified JSON")

    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("Duplicate JSON field")
            out[key] = value
        return out

    def reject(_):
        raise ValueError("Non-finite JSON value")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--consents", type=Path, required=True)
    parser.add_argument("--public-summary", action="store_true")
    args = parser.parse_args()
    result = prepare(
        _read(args.receipts),
        _read(args.consents),
        _read(REGISTRY),
        now=datetime.now(UTC),
    )
    print(
        json.dumps(
            result["public_summary"] if args.public_summary else result, sort_keys=True
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
