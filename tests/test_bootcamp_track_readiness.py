"""Offline tests for DreamCo curriculum readiness and optional source references."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.audit_bootcamp_track_readiness import build_report


def write_json(root: Path, relative: str, payload: dict) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def valid_google_track() -> dict:
    modules = []
    for index in range(1, 16):
        module_id = f"GCAP-{index:03d}"
        modules.append({
            "id": module_id,
            "capability_id": module_id,
            "title": f"Original module {index}",
            "objective": "Build and verify an original systems engineering capability.",
            "technical_scope": "Contracts, implementation, testing, observability and recovery.",
            "practice_lab": "Use deterministic local fixtures and synthetic inputs.",
            "acceptance_evidence": "Automated tests and a human-reviewed evidence receipt.",
            "safety_boundary": "No external writes or paid cloud actions without approval.",
            "canonical_division": None,
        })
    return {
        "schema": "dreamco.google_bootcamp_track.v1",
        "curriculum_ownership": {
            "external_category_dependencies": [],
            "preserve_existing_bootcamp": True,
        },
        "capability_target": {
            "base_capability_ids": {
                "source_path_expected": "registry/taxonomy_300.json",
                "expected_count": 300,
                "verified_count": 0,
            }
        },
        "division_mapping_policy": {"current_main_registry_resolution": "pending_owner_crosswalk"},
        "study_plan_document": "study_plans/GOOGLE_BOOTCAMP_GCAP.md",
        "modules": modules,
    }


def valid_fcc_catalog(*, complete: bool = False) -> dict:
    inventory = {
        "enumerator": "yt-dlp" if complete else "unknown",
        "enumerator_version": "fixture",
        "expected_entry_count": 1 if complete else None,
        "observed_entry_count": 1,
        "null_entry_count": 0 if complete else None,
        "duplicate_video_id_count": 0 if complete else None,
        "complete": complete,
        "completeness_basis": "test fixture" if complete else "no upstream count",
    }
    return {
        "schema": "dreamco.freecodecamp_catalog.v1",
        "source": {"channel_id": "UC8butISFwT-Wl7EV0hUK0BQ"},
        "inventory_status": "complete" if complete else "partial",
        "inventory": inventory,
        "video_count": 1,
        "categories": [{"id": "python_and_automation"}],
        "videos": [{
            "video_id": "fixture-video",
            "title": "Original Python topic",
            "url": "https://example.com/watch?v=fixture-video",
            "categories": ["python_and_automation"],
        }],
        "rights_policy": {
            "media_download_enabled": False,
            "transcript_ingestion_enabled": False,
            "model_training_requires_review": True,
        },
    }


def valid_manifest() -> dict:
    return {
        "schema": "dreamco.authorized_transcript_manifest.v1",
        "transcripts": [],
        "rights_policy": {
            "automatic_caption_scraping": False,
            "automatic_transcript_download": False,
            "automatic_model_training": False,
        },
    }


class BootcampTrackReadinessTests(unittest.TestCase):
    def fixture_root(self, root: Path, *, complete_catalog: bool = False) -> None:
        write_json(root, "registry/google_bootcamp_track.json", valid_google_track())
        write_json(root, "config/buddy-course-track-registry.json", {
            "schema": "dreamco.buddy_course_track_registry.v1",
            "tracks": [{
                "id": "google-systems-engineering",
                "source": "registry/google_bootcamp_track.json",
                "parser": "google_bootcamp",
                "learner_visible": False,
            }],
        })
        write_json(root, "buddy/bootcamp/sources/freecodecamp/catalog.json",
                   valid_fcc_catalog(complete=complete_catalog))
        write_json(root, "config/authorized-transcripts/manifest.json", valid_manifest())
        plan = root / "study_plans/GOOGLE_BOOTCAMP_GCAP.md"
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text("# Original DreamCo Google track\n", encoding="utf-8")

    def test_partial_inventory_and_unresolved_google_mappings_are_blockers_not_fake_passes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture_root(root)
            report = build_report(root)
        self.assertEqual(report["validation_status"], "passed")
        self.assertEqual(report["release_readiness"], "blocked")
        self.assertNotIn("freecodecamp_upstream_video_inventory_not_proven_complete", report["blockers"])
        self.assertIn("freecodecamp_upstream_video_inventory_not_proven_complete", report["optional_reference_blockers"])
        self.assertIn("google_canonical_division_crosswalk_not_approved", report["blockers"])
        self.assertFalse(report["execution"]["model_training"])

    def test_malformed_google_module_sequence_fails_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture_root(root)
            track_path = root / "registry/google_bootcamp_track.json"
            track = json.loads(track_path.read_text(encoding="utf-8"))
            track["modules"].pop()
            track_path.write_text(json.dumps(track), encoding="utf-8")
            report = build_report(root)
        self.assertEqual(report["validation_status"], "failed")
        self.assertTrue(any("GCAP_001_through_GCAP_015" in item for item in report["errors"]))

    def test_duplicate_freecodecamp_video_ids_fail_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture_root(root)
            catalog_path = root / "buddy/bootcamp/sources/freecodecamp/catalog.json"
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            catalog["videos"].append(dict(catalog["videos"][0]))
            catalog["video_count"] = 2
            catalog["inventory"]["observed_entry_count"] = 2
            catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
            report = build_report(root)
        self.assertEqual(report["validation_status"], "passed")
        self.assertIn("freecodecamp_catalog_contains_duplicate_video_ids", report["optional_reference_errors"])

    def test_automatic_transcript_download_cannot_be_enabled(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture_root(root)
            manifest_path = root / "config/authorized-transcripts/manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["rights_policy"]["automatic_transcript_download"] = True
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            report = build_report(root)
        self.assertEqual(report["validation_status"], "passed")
        self.assertIn("automatic_transcript_download_must_remain_disabled", report["optional_reference_errors"])


if __name__ == "__main__":
    unittest.main()
