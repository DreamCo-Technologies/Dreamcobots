"""Fail-closed image ingestion primitives for governed Buddy distillation.

This module prepares and fingerprints image assets. It does not train a model,
approve a dataset, or certify commercial rights.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import uuid
import warnings
from pathlib import Path
from typing import Any, Mapping

from PIL import Image, ImageOps, UnidentifiedImageError

from .license_policy import ALLOWLIST, normalize_license


class ImageDistillationError(ValueError):
    """Raised when an image cannot safely enter the governed ingestion flow."""


_ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "TIFF"}
_UNKNOWN_RIGHTS = {"", "unknown", "other", "none", "null", "noassertion"}


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_training_rights(rights: Mapping[str, Any]) -> None:
    """Require item-level rights; a public URL or license label is insufficient."""
    required_text = ("source_ref", "source_owner", "license_id", "rights_evidence_ref")
    missing = [key for key in required_text if not str(rights.get(key) or "").strip()]
    if missing:
        raise ImageDistillationError("missing rights fields: " + ", ".join(missing))

    license_id = normalize_license(rights["license_id"])
    if str(license_id).strip().lower() in _UNKNOWN_RIGHTS:
        raise ImageDistillationError("unknown image license is blocked")
    if license_id == "DREAMCO_INTERNAL_OWNED":
        internal_requirements = (
            rights.get("owner_assignment_verified") is True,
            rights.get("contributor_rights_verified") is True,
            bool(str(rights.get("owner_approval_id") or "").strip()),
        )
        if not all(internal_requirements):
            raise ImageDistillationError("internal ownership and contributor-rights evidence is incomplete")
    elif license_id not in ALLOWLIST:
        raise ImageDistillationError("image license is not on the approved training-candidate allowlist")
    if rights.get("ai_training_allowed") is not True:
        raise ImageDistillationError("explicit AI-training permission is required")
    if rights.get("content_rights_verified") is not True:
        raise ImageDistillationError("underlying image content rights are not verified")
    if rights.get("privacy_review") != "PASSED":
        raise ImageDistillationError("image privacy review must be PASSED")
    purposes = rights.get("permitted_purposes")
    if not isinstance(purposes, list) or "model_training" not in purposes:
        raise ImageDistillationError("model_training must be an explicitly permitted purpose")
    if rights.get("attribution_required") is True and not str(rights.get("attribution") or "").strip():
        raise ImageDistillationError("required attribution text is missing")

    if rights.get("consent_required") is True:
        if rights.get("consent_status") != "ACTIVE":
            raise ImageDistillationError("active item-level consent is required")
        scopes = rights.get("consent_scope")
        if not isinstance(scopes, list) or "model_training" not in scopes:
            raise ImageDistillationError("consent scope does not authorize model training")
        if not str(rights.get("consent_id") or "").strip():
            raise ImageDistillationError("consent_id is required when consent is required")


def _average_hash(image: Image.Image) -> str:
    """Return a compact 64-bit average hash for candidate matching, not deletion."""
    sample = image.convert("L").resize((8, 8), Image.Resampling.LANCZOS)
    values = list(sample.getdata())
    mean = sum(values) / len(values)
    bits = sum((1 << index) for index, value in enumerate(values) if value >= mean)
    return f"{bits:016x}"


def _hamming_hex(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


def compare_duplicate_candidates(
    left: Mapping[str, Any], right: Mapping[str, Any], near_duplicate_distance: int = 4
) -> str:
    """Classify a pair; near matches are review candidates, never auto-deleted."""
    if left.get("source_sha256") == right.get("source_sha256"):
        return "EXACT_FILE_DUPLICATE"
    if left.get("pixel_sha256") == right.get("pixel_sha256"):
        return "EXACT_PIXEL_DUPLICATE"
    left_hash, right_hash = left.get("average_hash"), right.get("average_hash")
    if isinstance(left_hash, str) and isinstance(right_hash, str):
        if _hamming_hex(left_hash, right_hash) <= near_duplicate_distance:
            return "NEAR_DUPLICATE_CANDIDATE"
    return "UNIQUE"


def assign_group_split(
    group_key: str,
    seed: str,
    holdout_percent: int = 10,
    validation_percent: int = 10,
) -> str:
    """Deterministically assign a whole source/subject/duplicate group to one split."""
    if not group_key.strip() or not seed.strip():
        raise ImageDistillationError("group_key and seed are required")
    if holdout_percent < 1 or validation_percent < 1:
        raise ImageDistillationError("holdout and validation splits must both be non-empty")
    if holdout_percent + validation_percent >= 100:
        raise ImageDistillationError("holdout and validation splits must total less than 100")
    bucket = int.from_bytes(
        hashlib.sha256(f"{seed}:{group_key}".encode("utf-8")).digest()[:8], "big"
    ) % 100
    if bucket < holdout_percent:
        return "LOCKED_HOLDOUT"
    if bucket < holdout_percent + validation_percent:
        return "VALIDATION"
    return "TRAIN"


def ingest_image_asset(
    source_path: str | Path,
    output_dir: str | Path,
    rights: Mapping[str, Any],
    *,
    max_file_bytes: int = 25 * 1024 * 1024,
    max_pixels: int = 40_000_000,
    max_aspect_ratio: float = 20.0,
) -> dict[str, Any]:
    """Validate rights and decode an image, then write a metadata-stripped PNG + manifest.

    Returned eligibility is only DATASET_REVIEW_REQUIRED. A later signed dataset
    approval and compatible model-training authorization are still mandatory.
    """
    _require_training_rights(rights)
    source = Path(source_path)
    if not source.is_file():
        raise ImageDistillationError("source image does not exist or is not a regular file")
    size_bytes = source.stat().st_size
    if size_bytes <= 0 or size_bytes > max_file_bytes:
        raise ImageDistillationError("source image is empty or exceeds max_file_bytes")
    source_sha256 = _sha256_file(source)
    if rights.get("source_scope") == "private_user" and rights.get("shared_training_authorized") is not True:
        raise ImageDistillationError("private user assets are excluded from shared training by default")
    if rights.get("consent_required") is True and rights.get("consent_reference_sha256") != source_sha256:
        raise ImageDistillationError("consent is not bound to the exact source image hash")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(source) as probe:
                original_format = probe.format
                probe.verify()
            with Image.open(source) as opened:
                if original_format not in _ALLOWED_FORMATS:
                    raise ImageDistillationError(f"unsupported image format: {original_format}")
                if getattr(opened, "n_frames", 1) != 1:
                    raise ImageDistillationError("animated or multi-frame images require a separate review pipeline")
                width, height = opened.size
                if width <= 0 or height <= 0 or width * height > max_pixels:
                    raise ImageDistillationError("image dimensions are invalid or exceed max_pixels")
                if max(width / height, height / width) > max_aspect_ratio:
                    raise ImageDistillationError("image aspect ratio exceeds max_aspect_ratio")
                normalized = ImageOps.exif_transpose(opened).convert("RGB")
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ImageDistillationError("image exceeds safe decoder limits") from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ImageDistillationError("image content is corrupt or unsupported") from exc

    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)
    asset_id = "img_" + uuid.uuid4().hex
    canonical_name = asset_id + ".png"
    canonical_path = output_root / canonical_name
    fd, temporary_name = tempfile.mkstemp(prefix=asset_id + ".", suffix=".tmp", dir=output_root)
    os.close(fd)
    temporary_path = Path(temporary_name)
    try:
        normalized.save(temporary_path, format="PNG", optimize=False, compress_level=9)
        os.replace(temporary_path, canonical_path)
    finally:
        temporary_path.unlink(missing_ok=True)

    canonical_bytes = canonical_path.read_bytes()
    pixel_bytes = normalized.tobytes()
    manifest = {
        "schema": "dreamco.image_asset_manifest.v1",
        "asset_id": asset_id,
        "source_ref": str(rights["source_ref"]),
        "source_scope": rights.get("source_scope", "authorized_external_or_internal"),
        "shared_training_authorized": rights.get("shared_training_authorized") is True,
        "source_owner": str(rights["source_owner"]),
        "license_id": str(rights["license_id"]),
        "rights_evidence_ref": str(rights["rights_evidence_ref"]),
        "owner_approval_id": rights.get("owner_approval_id"),
        "permitted_purposes": list(rights["permitted_purposes"]),
        "ai_training_allowed": True,
        "content_rights_verified": True,
        "privacy_review": "PASSED",
        "consent_required": rights.get("consent_required") is True,
        "consent_id": rights.get("consent_id"),
        "consent_status": rights.get("consent_status"),
        "consent_scope": rights.get("consent_scope", []),
        "attribution_required": rights.get("attribution_required") is True,
        "attribution": rights.get("attribution"),
        "commercial_use_allowed": rights.get("commercial_use_allowed") is True,
        "source_sha256": source_sha256,
        "canonical_sha256": _sha256_bytes(canonical_bytes),
        "pixel_sha256": _sha256_bytes(pixel_bytes),
        "average_hash": _average_hash(normalized),
        "original_format": original_format,
        "canonical_format": "PNG",
        "width": normalized.width,
        "height": normalized.height,
        "color_mode": "RGB",
        "source_bytes": size_bytes,
        "canonical_bytes": len(canonical_bytes),
        "metadata_policy": "EXIF_ORIENTATION_APPLIED_AND_METADATA_STRIPPED",
        "transformation_lineage": ["decode_verified", "exif_transpose", "rgb_normalize", "metadata_strip", "png_encode"],
        "synthetic": rights.get("synthetic") is True,
        "source_model_id": rights.get("source_model_id"),
        "source_prompt_hash": rights.get("source_prompt_hash"),
        "training_eligibility": "DATASET_REVIEW_REQUIRED",
        "signature_status": "UNSIGNED_NOT_TRAINING_AUTHORIZATION",
        "canonical_file": canonical_name,
    }
    manifest_path = output_root / (asset_id + ".manifest.json")
    fd, temporary_name = tempfile.mkstemp(prefix=asset_id + ".manifest.", suffix=".tmp", dir=output_root)
    os.close(fd)
    temporary_path = Path(temporary_name)
    try:
        temporary_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary_path, manifest_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return manifest
