from __future__ import annotations

import hashlib
import json

import pytest
from PIL import Image

from buddy.datasets.image_distillation import (
    ImageDistillationError,
    assign_group_split,
    compare_duplicate_candidates,
    ingest_image_asset,
)


def _rights(**overrides):
    value = {
        "source_ref": "internal://fixture/image-001",
        "source_owner": "DreamCo test fixture owner",
        "license_id": "DREAMCO_INTERNAL_OWNED",
        "rights_evidence_ref": "evidence://fixture/rights-001",
        "owner_assignment_verified": True,
        "contributor_rights_verified": True,
        "owner_approval_id": "approval-fixture-001",
        "permitted_purposes": ["evaluation", "model_training"],
        "ai_training_allowed": True,
        "content_rights_verified": True,
        "privacy_review": "PASSED",
        "consent_required": False,
        "commercial_use_allowed": False,
        "attribution_required": False,
    }
    value.update(overrides)
    return value


def _image(path, color=(20, 40, 60), size=(32, 24)):
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


def test_ingestion_writes_metadata_stripped_canonical_asset_and_manifest(tmp_path):
    source = _image(tmp_path / "source.png")
    output = tmp_path / "assets"
    manifest = ingest_image_asset(source, output, _rights())
    canonical = output / manifest["canonical_file"]
    manifest_path = output / f'{manifest["asset_id"]}.manifest.json'
    assert canonical.is_file()
    assert manifest_path.is_file()
    assert manifest["schema"] == "dreamco.image_asset_manifest.v1"
    assert manifest["training_eligibility"] == "DATASET_REVIEW_REQUIRED"
    assert manifest["signature_status"] == "UNSIGNED_NOT_TRAINING_AUTHORIZATION"
    assert manifest["canonical_format"] == "PNG"
    assert manifest["metadata_policy"] == "EXIF_ORIENTATION_APPLIED_AND_METADATA_STRIPPED"
    assert Image.open(canonical).size == (32, 24)
    assert json.loads(manifest_path.read_text())["pixel_sha256"] == manifest["pixel_sha256"]


@pytest.mark.parametrize("overrides", [
    {"ai_training_allowed": False},
    {"content_rights_verified": False},
    {"privacy_review": "PENDING"},
    {"license_id": "UNKNOWN"},
    {"permitted_purposes": ["evaluation"]},
    {"rights_evidence_ref": ""},
    {"owner_assignment_verified": False},
    {"license_id": "CC-BY-NC-4.0"},
])
def test_rights_fail_closed(overrides, tmp_path):
    source = _image(tmp_path / "source.png")
    with pytest.raises(ImageDistillationError):
        ingest_image_asset(source, tmp_path / "assets", _rights(**overrides))


def test_consent_scope_must_include_model_training(tmp_path):
    source = _image(tmp_path / "source.png")
    rights = _rights(consent_required=True, consent_status="ACTIVE",
                     consent_id="consent-123", consent_scope=["personal"],
                     consent_reference_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    with pytest.raises(ImageDistillationError, match="consent scope"):
        ingest_image_asset(source, tmp_path / "assets", rights)


def test_missing_required_attribution_is_blocked(tmp_path):
    source = _image(tmp_path / "source.png")
    with pytest.raises(ImageDistillationError, match="attribution"):
        ingest_image_asset(source, tmp_path / "assets",
                           _rights(attribution_required=True, attribution=""))


def test_corrupt_and_oversized_images_are_rejected(tmp_path):
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not an image")
    with pytest.raises(ImageDistillationError):
        ingest_image_asset(corrupt, tmp_path / "assets", _rights())
    source = _image(tmp_path / "large.png", size=(100, 100))
    with pytest.raises(ImageDistillationError, match="max_pixels"):
        ingest_image_asset(source, tmp_path / "assets", _rights(), max_pixels=100)


def test_animated_images_are_rejected_for_separate_review(tmp_path):
    source = tmp_path / "animated.gif"
    first = Image.new("RGB", (8, 8), (0, 0, 0))
    second = Image.new("RGB", (8, 8), (255, 255, 255))
    first.save(source, format="GIF", save_all=True, append_images=[second], duration=100, loop=0)
    with pytest.raises(ImageDistillationError, match="unsupported image format|multi-frame"):
        ingest_image_asset(source, tmp_path / "assets", _rights())


def test_duplicate_detection_never_deletes_assets(tmp_path):
    first = _image(tmp_path / "first.png")
    second = _image(tmp_path / "second.png")
    output = tmp_path / "assets"
    one = ingest_image_asset(first, output, _rights(source_ref="internal://fixture/one"))
    two = ingest_image_asset(second, output, _rights(source_ref="internal://fixture/two"))
    assert compare_duplicate_candidates(one, two) == "EXACT_PIXEL_DUPLICATE"
    assert (output / one["canonical_file"]).is_file()
    assert (output / two["canonical_file"]).is_file()


def test_group_split_is_stable_and_keeps_same_group_together():
    one = assign_group_split("source-batch-7", "split-v1")
    two = assign_group_split("source-batch-7", "split-v1")
    assert one == two
    assert one in {"TRAIN", "VALIDATION", "LOCKED_HOLDOUT"}


def test_split_configuration_rejects_empty_holdout():
    with pytest.raises(ImageDistillationError):
        assign_group_split("group", "seed", holdout_percent=0)
    with pytest.raises(ImageDistillationError):
        assign_group_split("group", "seed", holdout_percent=50, validation_percent=50)


def test_private_user_assets_are_not_shared_without_explicit_authorization(tmp_path):
    source = _image(tmp_path / "private.png")
    rights = _rights(source_scope="private_user", shared_training_authorized=False)
    with pytest.raises(ImageDistillationError, match="private user assets"):
        ingest_image_asset(source, tmp_path / "assets", rights)


def test_consent_must_match_exact_source_hash(tmp_path):
    source = _image(tmp_path / "consented.png")
    rights = _rights(consent_required=True, consent_status="ACTIVE",
                     consent_id="consent-456", consent_scope=["model_training"],
                     consent_reference_sha256="0" * 64)
    with pytest.raises(ImageDistillationError, match="exact source image hash"):
        ingest_image_asset(source, tmp_path / "assets", rights)
