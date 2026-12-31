import base64
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from scripts.build_image_training_corpus import build
from scripts.provenance_signature_verifier import canonical_payload


def signed_manifest(root: Path) -> tuple[Path, str, Ed25519PrivateKey, str]:
    assets = []
    for index, split in enumerate(("TRAIN", "VALIDATION", "LOCKED_HOLDOUT")):
        asset_id = f"asset-{index}"
        folder = root / "assets" / asset_id
        folder.mkdir(parents=True)
        image = folder / "image.bin"
        image.write_bytes(f"synthetic-image-{index}".encode())
        asset_manifest = {
            "asset_id": asset_id,
            "training_eligibility": "DATASET_REVIEW_REQUIRED",
            "canonical_file": "image.bin",
            "canonical_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
            "commercial_use_allowed": True,
            "privacy_review": "PASSED",
            "ai_training_allowed": True,
            "rights_evidence_ref": f"rights://asset/{index}",
            "license_id": "Apache-2.0",
        }
        asset_manifest_path = folder / "asset.json"
        asset_manifest_path.write_text(
            json.dumps(asset_manifest, sort_keys=True), encoding="utf-8"
        )
        assets.append(
            {
                "asset_id": asset_id,
                "asset_manifest_path": asset_manifest_path.relative_to(root).as_posix(),
                "asset_manifest_sha256": hashlib.sha256(
                    asset_manifest_path.read_bytes()
                ).hexdigest(),
                "group_id": f"group-{index}",
                "split": split,
                "label": "synthetic",
            }
        )

    manifest = {
        "schema": "dreamco.image_training_dataset.v1",
        "dataset_id": "synthetic-test-dataset",
        "dataset_version": "1",
        "dataset_status": "APPROVED",
        "signature_status": "VERIFIED",
        "signed_provenance_receipt": "receipt://synthetic/test",
        "training_permission": True,
        "commercial_use_permission": True,
        "privacy_review": "PASSED",
        "private_holdout_locked": True,
        "assets": assets,
    }
    private_key = Ed25519PrivateKey.generate()
    public_pem = (
        private_key.public_key()
        .public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
        .decode("ascii")
    )
    manifest["provenance_public_key_pem"] = public_pem
    manifest["provenance_signature_base64"] = ""
    manifest["provenance_signature_base64"] = base64.b64encode(
        private_key.sign(canonical_payload(manifest))
    ).decode("ascii")
    fingerprint = hashlib.sha256(public_pem.encode("utf-8")).hexdigest()
    path = root / "dataset.json"
    path.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
    return path, fingerprint, private_key, public_pem


class ImageTrainingCorpusTests(unittest.TestCase):
    def test_valid_external_key_signature_and_asset_manifest_hashes_are_required(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path, fingerprint, _, _ = signed_manifest(root)
            with patch.dict(
                os.environ, {"BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256": fingerprint}
            ):
                result = build(manifest_path, root=root)
            self.assertEqual(
                result["split_counts"],
                {"TRAIN": 1, "VALIDATION": 1, "LOCKED_HOLDOUT": 1},
            )
            self.assertFalse(result["training_authorized"])
            self.assertEqual(
                result["provenance_verification"]["trusted_key_fingerprint_sha256"],
                fingerprint,
            )

    def test_self_reported_verified_status_and_receipt_are_not_enough(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path, _, _, _ = signed_manifest(root)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest.pop("provenance_signature_base64")
            manifest.pop("provenance_public_key_pem")
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with (
                patch.dict(os.environ, {}, clear=True),
                self.assertRaisesRegex(ValueError, "cryptographically verified"),
            ):
                build(manifest_path, root=root)

    def test_asset_manifest_tampering_is_detected_after_dataset_signature(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path, fingerprint, _, _ = signed_manifest(root)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            asset_path = root / manifest["assets"][0]["asset_manifest_path"]
            asset = json.loads(asset_path.read_text(encoding="utf-8"))
            asset["commercial_use_allowed"] = False
            asset_path.write_text(json.dumps(asset, sort_keys=True), encoding="utf-8")
            with (
                patch.dict(
                    os.environ,
                    {"BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256": fingerprint},
                ),
                self.assertRaisesRegex(ValueError, "asset manifest is not bound"),
            ):
                build(manifest_path, root=root)

    def test_signed_asset_with_unknown_license_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path, fingerprint, private_key, public_pem = signed_manifest(root)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            asset_path = root / manifest["assets"][0]["asset_manifest_path"]
            asset = json.loads(asset_path.read_text(encoding="utf-8"))
            asset["license_id"] = "UNKNOWN"
            asset_path.write_text(json.dumps(asset, sort_keys=True), encoding="utf-8")
            manifest["assets"][0]["asset_manifest_sha256"] = hashlib.sha256(
                asset_path.read_bytes()
            ).hexdigest()
            manifest["provenance_public_key_pem"] = public_pem
            manifest["provenance_signature_base64"] = ""
            manifest["provenance_signature_base64"] = base64.b64encode(
                private_key.sign(canonical_payload(manifest))
            ).decode("ascii")
            manifest_path.write_text(
                json.dumps(manifest, sort_keys=True), encoding="utf-8"
            )
            with (
                patch.dict(
                    os.environ,
                    {"BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256": fingerprint},
                ),
                self.assertRaisesRegex(ValueError, "license is not allowlisted"),
            ):
                build(manifest_path, root=root)


if __name__ == "__main__":
    unittest.main()
