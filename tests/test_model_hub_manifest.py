from __future__ import annotations

import unittest

from buddy.models.hub_manifest import ModelManifestError, validate_model_manifest


def valid_manifest():
    return {
        "schema": "dreamco.model_hub_manifest.v1",
        "model_id": "dreamco/masterbot/001",
        "revision": "a" * 40,
        "version": "1.0.0",
        "model_format": "safetensors",
        "architecture": "dreamco_decoder",
        "license": "DREAMCO_INTERNAL_OWNED",
        "license_url": "https://example.org/rights/model-001",
        "rights_report_id": "rights-report-001",
        "visibility": "organization_private",
        "artifacts": [{
            "path": "weights/model.safetensors",
            "format": "safetensors",
            "sha256": "b" * 64,
            "size_bytes": 1024,
        }],
        "remote_code": False,
        "sbom_sha256": "c" * 64,
        "signature": {"key_id": "test-key", "value": "test-signature"},
    }


class ModelHubManifestTests(unittest.TestCase):
    def test_manifest_requires_trusted_signature_and_rights(self):
        result = validate_model_manifest(
            valid_manifest(),
            signature_verifier=lambda payload, key_id, signature: bool(payload) and key_id == "test-key",
            rights_verifier=lambda manifest: manifest["rights_report_id"] == "rights-report-001",
        )
        self.assertEqual(result["status"], "MANIFEST_VERIFIED")
        self.assertFalse(result["activation_authorized"])
        self.assertEqual(result["artifact_count"], 1)

    def test_missing_signature_verifier_fails_closed(self):
        with self.assertRaisesRegex(ModelManifestError, "signature_untrusted"):
            validate_model_manifest(valid_manifest(), signature_verifier=None, rights_verifier=lambda _: True)

    def test_missing_rights_verifier_fails_closed(self):
        with self.assertRaisesRegex(ModelManifestError, "rights_not_verified"):
            validate_model_manifest(valid_manifest(), signature_verifier=lambda *_: True, rights_verifier=None)

    def test_path_traversal_is_blocked(self):
        manifest = valid_manifest()
        manifest["artifacts"][0]["path"] = "../outside/model.safetensors"
        with self.assertRaisesRegex(ModelManifestError, "path_traversal"):
            validate_model_manifest(manifest, signature_verifier=lambda *_: True, rights_verifier=lambda *_: True)

    def test_pickle_and_remote_code_are_blocked(self):
        manifest = valid_manifest()
        manifest["artifacts"][0]["path"] = "weights/model.pt"
        with self.assertRaisesRegex(ModelManifestError, "unsafe_pickle"):
            validate_model_manifest(manifest, signature_verifier=lambda *_: True, rights_verifier=lambda *_: True)
        manifest = valid_manifest()
        manifest["remote_code"] = True
        with self.assertRaisesRegex(ModelManifestError, "remote_code"):
            validate_model_manifest(manifest, signature_verifier=lambda *_: True, rights_verifier=lambda *_: True)

    def test_duplicate_paths_and_unpinned_artifacts_are_blocked(self):
        manifest = valid_manifest()
        manifest["artifacts"].append(dict(manifest["artifacts"][0]))
        with self.assertRaisesRegex(ModelManifestError, "duplicate_artifact"):
            validate_model_manifest(manifest, signature_verifier=lambda *_: True, rights_verifier=lambda *_: True)
        manifest = valid_manifest()
        manifest["artifacts"][0]["sha256"] = "not-a-hash"
        with self.assertRaisesRegex(ModelManifestError, "artifact_sha256"):
            validate_model_manifest(manifest, signature_verifier=lambda *_: True, rights_verifier=lambda *_: True)


if __name__ == "__main__":
    unittest.main()
