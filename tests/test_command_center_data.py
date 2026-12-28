import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "command_center_generator", ROOT / "tools" / "generate_command_center_data.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(MODULE)
CONNECT_SPEC = importlib.util.spec_from_file_location(
    "repository_page_connector", ROOT / "tools" / "connect_repository_pages.py"
)
CONNECT_MODULE = importlib.util.module_from_spec(CONNECT_SPEC)
assert CONNECT_SPEC.loader
CONNECT_SPEC.loader.exec_module(CONNECT_MODULE)


class CommandCenterDataTests(unittest.TestCase):
    def test_repository_controls_loader_detects_dynamic_dataset_attribute(self):
        source = (ROOT / "website" / "desk-chrome.js").read_text(encoding="utf-8")
        self.assertTrue(CONNECT_MODULE.has_repository_actions_loader(source))
        self.assertTrue(
            CONNECT_MODULE.has_repository_actions_loader(
                '<script data-repository-actions="true"></script>'
            )
        )
        self.assertFalse(
            CONNECT_MODULE.has_repository_actions_loader("const page = true;")
        )

    @classmethod
    def setUpClass(cls):
        cls.payloads = MODULE.build_bundle()

    def test_bundle_is_deterministic(self):
        first = MODULE.canonical_json(self.payloads)
        second = MODULE.canonical_json(MODULE.build_bundle())
        self.assertEqual(first, second)

    def test_runtime_test_caches_are_not_repository_evidence(self):
        self.assertIn(".pytest_cache", MODULE.IGNORED_PARTS)
        self.assertIn("data-observability.json", MODULE.GENERATED_NAMES)

    def test_repository_inventory_uses_only_git_tracked_files(self):
        tracked = {
            value.decode("utf-8")
            for value in subprocess.run(
                ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True
            ).stdout.split(b"\0")
            if value
        }
        actual = {
            path.relative_to(ROOT).as_posix() for path in MODULE.repository_files()
        }
        self.assertTrue(actual)
        self.assertTrue(actual.issubset(tracked))
        self.assertNotIn("config/generated/actions-health-report.json", actual)
        self.assertNotIn("tmp/dreamco-verification/latest.json", actual)

    def test_every_certified_fleet_division_has_a_prospectus(self):
        evidence = json.loads(
            (ROOT / "website/data/bot-fleet-e2e.json").read_text(encoding="utf-8")
        )
        divisions = self.payloads["divisions.json"]
        bots = self.payloads["bots.json"]
        capabilities = self.payloads["capabilities.json"]
        self.assertEqual(
            bots["summary"]["registered_bots"], evidence["summary"]["profilesTested"]
        )
        self.assertEqual(
            bots["summary"]["declared_capability_tests"],
            evidence["summary"]["declaredCapabilitiesTested"],
        )
        self.assertEqual(
            capabilities["summary"]["declared_capability_tests"],
            evidence["summary"]["declaredCapabilitiesTested"],
        )
        self.assertGreater(
            capabilities["summary"]["supplemental_declared_capability_tests"], 0
        )
        self.assertEqual(
            {row["id"] for row in bots["items"]},
            {profile["slug"] for profile in evidence["profiles"]},
        )
        profile_by_slug = {profile["slug"]: profile for profile in evidence["profiles"]}
        for bot in bots["items"]:
            profile = profile_by_slug[bot["id"]]
            self.assertEqual(
                bot["division_id"], profile["division"].lower().replace(" ", "-")
            )
            self.assertEqual(bot["status"], "sandbox_verified")
        self.assertEqual(
            divisions["summary"]["registered_divisions"],
            evidence["summary"]["divisionsTested"],
        )
        by_name = {row["name"]: row for row in divisions["items"]}
        self.assertEqual(
            set(by_name), {row["division"] for row in evidence["divisions"]}
        )
        profiles = {}
        for profile in evidence["profiles"]:
            profiles.setdefault(profile["division"], []).append(profile["slug"])
        for name, slugs in profiles.items():
            self.assertEqual(by_name[name]["bot_ids"], sorted(slugs))
            self.assertEqual(by_name[name]["status"], "sandbox_verified")
            self.assertIn(
                "website/data/bot-fleet-e2e.json", by_name[name]["evidence_refs"]
            )

    def test_benchmarks_bundle_includes_fail_closed_language_arena_projection(self):
        arena = self.payloads["benchmarks.json"]["language_arena"]
        self.assertEqual(arena["schema"], "dreamco.language_arena_leaderboard.v1")
        self.assertIn(arena["status"], {"not_available", "evidence_available"})
        self.assertIsInstance(arena["challenges"], list)
        if arena["status"] == "not_available":
            self.assertEqual(arena["summary"]["challenge_count"], 0)
            self.assertEqual(arena["challenges"], [])
        else:
            for challenge in arena["challenges"]:
                self.assertEqual(
                    challenge["comparison_scope"],
                    "same challenge and same environment only",
                )
                for contender in challenge["contenders"]:
                    self.assertNotIn("stdout", contender)
                    self.assertNotIn("stderr", contender)
                    self.assertEqual(len(contender["source_sha256"]), 64)
                    self.assertIn(
                        contender["peak_rss_status"], {"MEASURED", "UNAVAILABLE"}
                    )
                    self.assertEqual(
                        contender["peak_rss_bytes"] is None,
                        contender["peak_rss_status"] == "UNAVAILABLE",
                    )

    def test_command_center_arena_tab_uses_existing_benchmark_bundle(self):
        source = (ROOT / "website" / "command-center" / "app.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("data/command-center/benchmarks.json", source)
        self.assertIn("benchmarkBundle.language_arena", source)
        self.assertNotIn("data/language-arena-leaderboard.json", source)

    def test_all_statuses_use_evidence_taxonomy(self):
        allowed = set(MODULE.EVIDENCE_TAXONOMY)
        for payload in self.payloads.values():
            if "status" in payload:
                self.assertIn(payload["status"], allowed)
            for item in payload.get("items", []) + payload.get("checks", []):
                if "status" in item:
                    self.assertIn(item["status"], allowed)
                    if item["status"] != "catalogued":
                        self.assertTrue(item.get("evidence_refs"), item.get("id"))

    def test_original_bots_are_preserved_and_indexed(self):
        bots = self.payloads["bots.json"]
        expected = sorted(
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "original-bots").rglob("*")
            if path.is_file()
        )
        self.assertEqual(bots["original_bot_sources"], expected)
        self.assertEqual(bots["summary"]["preserved_original_bot_files"], len(expected))
        self.assertGreater(bots["summary"]["registered_bots"], 0)

    def test_repository_organization_covers_every_file_without_destructive_moves(self):
        inventory = self.payloads["repository-inventory.json"]
        organization = inventory["organization"]
        self.assertFalse(organization["destructive_reorganization_allowed"])
        self.assertEqual(organization["coverage"], "all_scanned_files")
        self.assertEqual(
            organization["classified_file_count"],
            inventory["summary"]["tracked_and_untracked_files_scanned"],
        )
        areas = {row["path"]: row for row in organization["areas"]}
        self.assertEqual(areas["original-bots"]["preservation"], "preserve_in_place")
        self.assertEqual(areas["original-bots"]["kind"], "legacy_preserved")
        self.assertEqual(areas["buddy_os"]["kind"], "runtime")

    def test_data_observability_tracks_sources_without_exposing_rows(self):
        payload = self.payloads["data-observability.json"]
        self.assertEqual(
            payload["schema"], "dreamco.command_center.data_observability.v1"
        )
        self.assertGreaterEqual(
            payload["summary"]["external_sources_with_metadata_adapters"], 4
        )
        self.assertFalse(payload["privacy"]["raw_dataset_rows_exposed"])
        self.assertFalse(payload["privacy"]["credentials_exposed"])
        self.assertIn("training_job_manifests", payload["summary"])

    def test_bootcamp_projection_is_candidate_only_and_source_bound(self):
        import hashlib
        from unittest.mock import patch

        bootcamp = self.payloads["bootcamp-readiness.json"]
        self.assertEqual(
            bootcamp["schema"], "dreamco.command_center.bootcamp_readiness.v1"
        )
        s = bootcamp["summary"]
        self.assertEqual(
            (
                s["independent_training_targets"],
                s["masterbot_targets"],
                s["domain_model_targets"],
            ),
            (120, 65, 55),
        )
        self.assertEqual((s["colleges"], s["levels"]), (7, 7))
        self.assertGreater(s["original_lesson_drafts"], 0)
        self.assertEqual(
            bootcamp["validation"]["candidate_release_contract"], "PASS_CANDIDATES_ONLY"
        )
        self.assertIsNone(bootcamp["verified_evidence"]["trained_full_weight_models"])
        self.assertIsNone(bootcamp["verified_evidence"]["published_courses"])
        self.assertIsNone(bootcamp["verified_evidence"]["course_test_execution"])
        self.assertFalse(bootcamp["truth"]["production_ready"])
        self.assertFalse(bootcamp["truth"]["training_jobs_started_by_generator"])
        for entry in bootcamp["source_files"]:
            self.assertEqual(
                hashlib.sha256((ROOT / entry["path"]).read_bytes()).hexdigest(),
                entry["sha256"],
            )
        read_actual = MODULE.read_json

        def catalog_with_stale_claim(path):
            data = read_actual(path)
            if path.name == "canonical-120-division-catalog.json":
                data["divisions"][0]["model_status"] = "PRODUCTION_READY"
            return data

        with patch.object(MODULE, "read_json", side_effect=catalog_with_stale_claim):
            changed = MODULE.build_bootcamp_readiness()
        self.assertEqual(
            changed["summary"]["catalog_model_status_counts"]["PRODUCTION_READY"], 1
        )
        self.assertIsNone(changed["verified_evidence"]["trained_full_weight_models"])
        self.assertFalse(changed["truth"]["production_ready"])

    def test_public_and_canonical_outputs_match(self):
        with tempfile.TemporaryDirectory() as temporary:
            old_command, old_website = MODULE.COMMAND_DATA, MODULE.WEBSITE_DATA
            try:
                MODULE.COMMAND_DATA = Path(temporary) / "command"
                MODULE.WEBSITE_DATA = Path(temporary) / "website"
                MODULE.write_or_check(self.payloads, check=False)
                for name in MODULE.GENERATED_NAMES:
                    canonical = json.loads((MODULE.COMMAND_DATA / name).read_text())
                    public = json.loads((MODULE.WEBSITE_DATA / name).read_text())
                    self.assertEqual(canonical, public)
            finally:
                MODULE.COMMAND_DATA, MODULE.WEBSITE_DATA = old_command, old_website


if __name__ == "__main__":
    unittest.main()
