#!/usr/bin/env python3
"""Build a rights-gated index of normalized image assets; never imports raw images into training."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.provenance_signature_verifier import (
    ProvenanceVerificationError,
    verify_provenance_signature,
)

REQUIRED_SPLITS = {"TRAIN", "VALIDATION", "LOCKED_HOLDOUT"}
ALLOWED_LICENSES = {
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "CC-BY-4.0",
    "PUBLIC_DOMAIN",
    "DREAMCO_INTERNAL_OWNED",
}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build(manifest_path: Path, root: Path = ROOT) -> dict[str, Any]:
    source = json.loads(manifest_path.read_text(encoding="utf-8"))
    try:
        provenance = verify_provenance_signature(source)
    except ProvenanceVerificationError as exc:
        raise ValueError(
            "cryptographically verified dataset provenance is required"
        ) from exc
    if source.get("dataset_status") != "APPROVED":
        raise ValueError("dataset approval is required")
    if (
        source.get("training_permission") is not True
        or source.get("commercial_use_permission") is not True
        or source.get("privacy_review") != "PASSED"
    ):
        raise ValueError(
            "training permission, commercial-use permission, and privacy review must all pass"
        )
    if source.get("private_holdout_locked") is not True:
        raise ValueError("private holdout must be locked")
    assets = source.get("assets")
    if not isinstance(assets, list) or not assets:
        raise ValueError("dataset must contain at least one asset record")

    seen_ids = set()
    group_splits: dict[str, str] = {}
    split_counts = {key: 0 for key in REQUIRED_SPLITS}
    records = []
    for row in assets:
        asset_id = row.get("asset_id")
        split = row.get("split")
        group_id = row.get("group_id")
        if not asset_id or asset_id in seen_ids:
            raise ValueError("asset IDs must be present and unique")
        if split not in REQUIRED_SPLITS:
            raise ValueError(f"{asset_id}: invalid or missing split")
        if not group_id:
            raise ValueError(
                f"{asset_id}: source/subject/duplicate group ID is required"
            )
        previous = group_splits.setdefault(group_id, split)
        if previous != split:
            raise ValueError(f"{group_id}: related assets cross dataset splits")
        seen_ids.add(asset_id)
        manifest_ref = Path(str(row.get("asset_manifest_path", "")))
        if manifest_ref.is_absolute() or ".." in manifest_ref.parts:
            raise ValueError(
                f"{asset_id}: asset manifest path must remain within the repository"
            )
        asset_manifest_path = (root / manifest_ref).resolve()
        if root.resolve() not in asset_manifest_path.parents:
            raise ValueError(f"{asset_id}: asset manifest path escapes the repository")
        expected_asset_manifest_sha256 = row.get("asset_manifest_sha256")
        if not isinstance(expected_asset_manifest_sha256, str) or not re.fullmatch(
            r"[0-9a-f]{64}", expected_asset_manifest_sha256
        ):
            raise ValueError(
                f"{asset_id}: signed dataset row requires the asset manifest SHA-256"
            )
        if digest(asset_manifest_path) != expected_asset_manifest_sha256:
            raise ValueError(
                f"{asset_id}: asset manifest is not bound to the signed dataset manifest"
            )
        asset_manifest = json.loads(asset_manifest_path.read_text(encoding="utf-8"))
        if asset_manifest.get("asset_id") != asset_id:
            raise ValueError(f"{asset_id}: asset manifest identity mismatch")
        if asset_manifest.get("training_eligibility") != "DATASET_REVIEW_REQUIRED":
            raise ValueError(
                f"{asset_id}: only review-required ingested assets are accepted at this staging step"
            )
        image_path = (
            asset_manifest_path.parent / str(asset_manifest.get("canonical_file", ""))
        ).resolve()
        if root.resolve() not in image_path.parents:
            raise ValueError(f"{asset_id}: canonical image path escapes the repository")
        if asset_manifest.get("commercial_use_allowed") is not True:
            raise ValueError(f"{asset_id}: commercial-use permission is not approved")
        license_id = asset_manifest.get("license_id")
        if license_id not in ALLOWED_LICENSES:
            raise ValueError(f"{asset_id}: license is not allowlisted")
        if (
            license_id == "DREAMCO_INTERNAL_OWNED"
            and asset_manifest.get("ownership_verified") is not True
        ):
            raise ValueError(
                f"{asset_id}: DreamCo ownership is not independently verified"
            )
        if not asset_manifest.get("rights_evidence_ref"):
            raise ValueError(
                f"{asset_id}: source rights evidence reference is required"
            )
        if not image_path.is_file() or digest(image_path) != asset_manifest.get(
            "canonical_sha256"
        ):
            raise ValueError(f"{asset_id}: canonical image hash mismatch")
        if (
            asset_manifest.get("privacy_review") != "PASSED"
            or asset_manifest.get("ai_training_allowed") is not True
        ):
            raise ValueError(
                f"{asset_id}: asset rights or privacy fields are not approved"
            )
        split_counts[split] += 1
        records.append(
            {
                "asset_id": asset_id,
                "group_id": group_id,
                "split": split,
                "canonical_file": image_path.relative_to(root).as_posix(),
                "canonical_sha256": asset_manifest["canonical_sha256"],
                "pixel_sha256": asset_manifest.get("pixel_sha256"),
                "rights_evidence_ref": asset_manifest.get("rights_evidence_ref"),
                "license_id": asset_manifest.get("license_id"),
                "label": row.get("label"),
                "task_type": row.get("task_type", "image_classification"),
            }
        )
    if not all(split_counts.values()):
        raise ValueError(
            "train, validation, and locked holdout splits must all be non-empty"
        )
    return {
        "schema": "dreamco.image_training_corpus_index.v1",
        "dataset_id": source.get("dataset_id"),
        "dataset_version": source.get("dataset_version"),
        "signed_provenance_receipt": source.get("signed_provenance_receipt"),
        "signature_status": "VERIFIED",
        "provenance_verification": provenance,
        "training_permission": True,
        "privacy_review": "PASSED",
        "split_counts": split_counts,
        "private_holdout_locked": True,
        "records": sorted(records, key=lambda item: item["asset_id"]),
        "training_authorized": False,
        "note": "This index is a staging artifact. The canonical five-prerequisite training gate must separately authorize a training run.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "data/dreamco_training/images/image-corpus-index.json",
    )
    args = parser.parse_args()
    payload = build(args.manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "dataset_id": payload["dataset_id"],
                "records": len(payload["records"]),
                "split_counts": payload["split_counts"],
                "training_authorized": False,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
