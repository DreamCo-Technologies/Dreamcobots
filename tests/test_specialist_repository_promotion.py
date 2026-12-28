"""Fail-closed tests for the 15-repository specialist federation."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from buddy_os.assets import DreamCoAssetRegistryExtension as PackageExport
from buddy_os.assets.digital_asset_registry import (
    DreamCoAssetRegistryExtension,
    SpecialistRegistryError,
)

ROOT = Path(__file__).resolve().parents[1]
VALID_SHA = "9f8e7d6c5b4a32109876543210fedcba98765432"
VALID_DIGEST = "a" * 64


def evidence(commit: str = VALID_SHA, *, approved: bool = False) -> dict:
    row = {
        "source_url": "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/123",
        "commit_sha": commit,
        "artifact_sha256": VALID_DIGEST,
        "verified_by": "test-verifier",
        "verified_at": "2026-12-02T12:00:00Z",
        "result": "passed",
    }
    if approved:
        row["approved"] = True
    return row


class SpecialistRepositoryPromotionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / "evidence.json"
        self.registry = DreamCoAssetRegistryExtension(
            catalog_path=str(ROOT / "config/specialist-repository-registry.json"),
            state_path=self.state,
            evidence_verifier=lambda repository, gate, record: True,
        )

    def test_all_fifteen_catalog_entries_are_unique_and_unverified(self):
        self.assertEqual(len(self.registry.assets), 15)
        self.assertEqual(len({a.capability_id for a in self.registry.assets.values()}), 15)
        self.assertTrue(all(not a.runtime_verified for a in self.registry.assets.values()))
        self.assertTrue(all(asset.division_owners for asset in self.registry.assets.values()))
        self.assertEqual(self.registry.assets["repo_dreamco_media_studio"].division_owners, ["DreamContent", "DreamArts", "DreamInfluence"])

        media = self.registry.assets["repo_dreamco_media_studio"]
        self.assertEqual(media.registry_status, "catalogued")
        self.assertEqual(media.current_state, "discovered")
        self.assertFalse(media.local_orchestration)
        self.assertEqual(media.manifest_path, ".dreamco/capability.json")


    def test_specialist_repositories_are_registered_as_buddy_digital_assets(self):
        media = self.registry.get("specialist_repo:repo_dreamco_media_studio")
        self.assertIsNotNone(media)
        self.assertEqual(media.asset_type, "repository")
        self.assertEqual(media.lifecycle, "discovered")
        self.assertIn("dreamco.media_studio", media.capabilities)
        self.assertEqual(len(self.registry.search(asset_type="repository")), 15)

    def test_catalogued_asset_cannot_skip_sandbox_verification(self):
        with self.assertRaisesRegex(SpecialistRegistryError, "invalid_lifecycle_transition"):
            self.registry.promote_to_production("repo_dreamco_media_studio", VALID_SHA)

    def test_all_fifteen_block_skipped_lifecycle_and_missing_manifest_evidence(self):
        for asset_id in self.registry.assets:
            with self.subTest(asset_id=asset_id):
                with self.assertRaisesRegex(SpecialistRegistryError, "invalid_lifecycle_transition"):
                    self.registry.promote_to_production(asset_id, VALID_SHA)
                with self.assertRaisesRegex(PermissionError, "manifest_schema_valid"):
                    self.registry.mark_configured(asset_id, VALID_SHA)
                with self.assertRaisesRegex(SpecialistRegistryError, "immutable_40_hex"):
                    self.registry.mark_configured(asset_id, "HEAD")

    def test_evidence_requires_immutable_sha_digest_and_explicit_approval(self):
        gate = "human_approval_recorded"
        with self.assertRaisesRegex(SpecialistRegistryError, "explicitly_record_approval"):
            self.registry.record_evidence("repo_dreamco_media_studio", gate, evidence())
        bad = evidence(approved=True)
        bad["artifact_sha256"] = "not-a-digest"
        with self.assertRaisesRegex(SpecialistRegistryError, "artifact_sha256_invalid"):
            self.registry.record_evidence("repo_dreamco_media_studio", gate, bad)

    def test_media_studio_requires_all_sandbox_and_production_evidence(self):
        catalog_path = ROOT / "config/specialist-repository-registry.json"
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "catalog.json"
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            media = next(row for row in catalog["specialist_repositories"] if row["repository"] == "dreamco-media-studio")
            media["status"] = "catalogued"
            fixture.write_text(json.dumps(catalog), encoding="utf-8")
            verifier = lambda repository, gate, record: True
            registry = DreamCoAssetRegistryExtension(catalog_path=str(fixture), state_path=Path(directory) / "state.json", evidence_verifier=verifier)

            sandbox_gates = media["promotion_requirements"]["to_sandbox_verified"]
            missing_gate = "dispatch_receipt_sha256_verified"
            for gate in sandbox_gates:
                if gate != missing_gate:
                    registry.record_evidence(
                        "repo_dreamco_media_studio",
                        gate,
                        evidence(approved=(gate == "human_approval_recorded")),
                    )

            # The lifecycle cannot skip configuration, connection, authorization, or health.
            with self.assertRaisesRegex(SpecialistRegistryError, "invalid_lifecycle_transition"):
                registry.mark_connected("repo_dreamco_media_studio", VALID_SHA)
            registry.mark_configured("repo_dreamco_media_studio", VALID_SHA)
            registry.mark_connected("repo_dreamco_media_studio", VALID_SHA)
            registry.mark_authorized("repo_dreamco_media_studio", VALID_SHA)
            registry.mark_healthy("repo_dreamco_media_studio", VALID_SHA)

            with self.assertRaisesRegex(PermissionError, "dispatch_receipt_sha256_verified"):
                registry.mark_sandbox_verified("repo_dreamco_media_studio", VALID_SHA)

            registry.record_evidence("repo_dreamco_media_studio", missing_gate, evidence())

            # Add the remaining production-only evidence before promotion.
            for gate in media["promotion_requirements"]["to_production_verified"]:
                if gate not in sandbox_gates:
                    registry.record_evidence(
                        "repo_dreamco_media_studio",
                        gate,
                        evidence(approved=(gate == "human_approval_recorded")),
                    )
            registry.mark_sandbox_verified("repo_dreamco_media_studio", VALID_SHA)
            self.assertEqual(registry.assets["repo_dreamco_media_studio"].current_state, "sandbox-verified")
            self.assertFalse(registry.assets["repo_dreamco_media_studio"].runtime_verified)

            sandbox_reload = DreamCoAssetRegistryExtension(
                catalog_path=str(fixture),
                state_path=Path(directory) / "state.json",
                evidence_verifier=verifier,
            )
            self.assertEqual(
                sandbox_reload.assets["repo_dreamco_media_studio"].current_state,
                "sandbox-verified",
            )
            self.assertFalse(sandbox_reload.assets["repo_dreamco_media_studio"].runtime_verified)

            promoted = registry.promote_to_production("repo_dreamco_media_studio", VALID_SHA)
            self.assertEqual(promoted.current_state, "production-verified")
            self.assertTrue(promoted.runtime_verified)

            reloaded = DreamCoAssetRegistryExtension(catalog_path=str(fixture), state_path=Path(directory) / "state.json", evidence_verifier=verifier)
            self.assertEqual(reloaded.assets["repo_dreamco_media_studio"].current_state, "production-verified")
            self.assertEqual(reloaded.assets["repo_dreamco_media_studio"].pinned_commit, VALID_SHA)

    def test_registry_assets_are_keyed_by_stable_asset_id(self):
        for asset_id, asset in self.registry.assets.items():
            with self.subTest(asset_id=asset_id):
                self.assertEqual(asset.asset_id, asset_id)
                self.assertEqual(asset_id, "repo_" + asset.repository.replace("-", "_"))

    def test_registry_extension_is_exported_from_assets_package(self):
        self.assertIs(PackageExport, DreamCoAssetRegistryExtension)

    def test_default_registry_fails_closed_without_external_evidence_verifier(self):
        no_verifier = DreamCoAssetRegistryExtension(
            catalog_path=str(ROOT / "config/specialist-repository-registry.json"),
            state_path=Path(self.temp.name) / "no-verifier.json",
        )
        with self.assertRaisesRegex(SpecialistRegistryError, "external_evidence_verifier_not_configured"):
            no_verifier.record_evidence("repo_dreamco_media_studio", "human_approval_recorded", evidence(approved=True))

    def test_wrong_commit_and_unknown_gate_are_rejected(self):
        with self.assertRaisesRegex(SpecialistRegistryError, "not_declared"):
            self.registry.record_evidence("repo_dreamco_media_studio", "made_up_gate", evidence())
        with self.assertRaisesRegex(SpecialistRegistryError, "immutable_40_hex"):
            self.registry.mark_sandbox_verified("repo_dreamco_media_studio", "HEAD")


if __name__ == "__main__":
    unittest.main()
