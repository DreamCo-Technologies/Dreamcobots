import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from tools import build_production_readiness_evidence_manifest as producer
from tools.build_production_readiness_evidence_manifest import SCHEMA, build_manifest


class ProductionReadinessEvidenceManifestTests(unittest.TestCase):
    def test_only_successful_checks_for_exact_revision_are_recorded(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").mkdir()
            (root / "src/router.py").write_text("router")
            mapping = {
                "schema": "dreamco.production_readiness_evidence_map.v1",
                "areas": {
                    "buddy_orchestration": [
                        {
                            "path": "src/router.py",
                            "check_names": ["governed-local-tests"],
                        }
                    ]
                },
            }
            runs = [
                {
                    "id": 123,
                    "name": "governed-local-tests",
                    "head_sha": "a" * 40,
                    "status": "completed",
                    "conclusion": "success",
                }
            ]
            manifest = build_manifest(mapping, "a" * 40, runs, root)
            self.assertEqual(manifest["schema"], SCHEMA)
            self.assertEqual(
                manifest["areas"]["buddy_orchestration"]["status"], "VERIFIED"
            )
            self.assertEqual(
                manifest["areas"]["buddy_orchestration"]["evidence"][0]["check_id"],
                "123",
            )

    def test_failed_or_stale_checks_leave_area_unverified(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "router.py").write_text("router")
            mapping = {
                "schema": "dreamco.production_readiness_evidence_map.v1",
                "areas": {
                    "buddy_orchestration": [
                        {"path": "router.py", "check_names": ["governed-local-tests"]}
                    ]
                },
            }
            runs = [
                {
                    "id": 123,
                    "name": "governed-local-tests",
                    "head_sha": "b" * 40,
                    "status": "completed",
                    "conclusion": "success",
                },
                {
                    "id": 124,
                    "name": "governed-local-tests",
                    "head_sha": "a" * 40,
                    "status": "completed",
                    "conclusion": "failure",
                },
            ]
            manifest = build_manifest(mapping, "a" * 40, runs, root)
            self.assertEqual(
                manifest["areas"]["buddy_orchestration"]["status"], "UNVERIFIED"
            )
            self.assertEqual(manifest["areas"]["buddy_orchestration"]["evidence"], [])

    def test_missing_artifacts_and_unsafe_paths_are_not_certified(self):
        with tempfile.TemporaryDirectory() as temp:
            mapping = {
                "schema": "dreamco.production_readiness_evidence_map.v1",
                "areas": {
                    "security": [
                        {"path": "../secret.txt", "check_names": ["trusted-code"]},
                        {"path": "missing.txt", "check_names": ["trusted-code"]},
                    ]
                },
            }
            manifest = build_manifest(mapping, "a" * 40, [], Path(temp))
            self.assertEqual(manifest["areas"]["security"]["status"], "UNVERIFIED")
            self.assertEqual(len(manifest["areas"]["security"]["resolution_errors"]), 2)

    def test_critical_area_map_does_not_overclaim_missing_production_evidence(self):
        import json

        from tools.build_production_readiness_evidence_manifest import MAP, ROOT

        evidence_map = json.loads(MAP.read_text(encoding="utf-8"))
        names = {
            name
            for items in evidence_map["areas"].values()
            for item in items
            for name in item.get("check_names", [])
        }
        runs = [
            {
                "id": index + 1,
                "name": name,
                "head_sha": "a" * 40,
                "status": "completed",
                "conclusion": "success",
            }
            for index, name in enumerate(sorted(names))
        ]
        manifest = build_manifest(evidence_map, "a" * 40, runs, ROOT)
        contract = json.loads(
            (ROOT / "config/production-readiness-contract.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            set(manifest["areas"]), {area["id"] for area in contract["areas"]}
        )
        self.assertEqual(manifest["areas"]["buddy_orchestration"]["status"], "VERIFIED")
        for area in ("benchmark_framework", "security", "deployment", "observability"):
            self.assertEqual(manifest["areas"][area]["status"], "PARTIAL", area)
            self.assertTrue(manifest["areas"][area]["resolution_errors"], area)
        for area in (
            "capability_genome",
            "model_research",
            "teacher_model",
            "experiment_engine",
            "ablation",
            "distillation",
            "free_first",
            "resource_optimization",
            "regression",
            "actions",
            "daily_scan",
            "source_ingestion",
            "superbot",
            "cost_accounting",
        ):
            self.assertEqual(manifest["areas"][area]["status"], "UNVERIFIED", area)


SHA = "a" * 40


def check(run_id):
    return {
        "id": run_id,
        "head_sha": SHA,
        "name": "verified",
        "status": "completed",
        "conclusion": "success",
    }


def response(total, batch):
    return io.BytesIO(json.dumps({"total_count": total, "check_runs": batch}).encode())


class CheckSnapshotTests(unittest.TestCase):
    def test_complete_pagination(self):
        with patch.object(
            producer.urllib.request,
            "urlopen",
            side_effect=[
                response(101, [check(i) for i in range(1, 101)]),
                response(101, [check(101)]),
            ],
        ) as opener:
            self.assertEqual(
                len(producer.fetch_check_runs("owner/repo", SHA, "test")), 101
            )
            self.assertEqual(opener.call_count, 2)

    def test_incomplete_invalid_duplicate_and_stale_snapshots_are_rejected(self):
        invalid = [
            [response(2, [check(1)])],
            [response(1001, [])],
            [response(2, [check(1), check(1)])],
            [response(1, [{**check(1), "head_sha": "b" * 40}])],
            [response(101, [check(i) for i in range(1, 101)]), response(100, [])],
        ]
        for replies in invalid:
            with (
                self.subTest(replies=len(replies)),
                patch.object(producer.urllib.request, "urlopen", side_effect=replies),
                self.assertRaises(producer.CheckSnapshotError),
            ):
                producer.fetch_check_runs("owner/repo", SHA, "test")

    def test_http_failure_receipt_discards_previous_poll_and_stops(self):
        mapping = {
            "schema": "dreamco.production_readiness_evidence_map.v1",
            "areas": {"a": [{"path": "missing", "check_names": ["missing"]}]},
        }
        for status, headers, reason in [
            (403, {"X-RateLimit-Remaining": "0"}, "rate_limited"),
            (403, {}, "http_403"),
            (429, {}, "rate_limited"),
        ]:
            with (
                self.subTest(status=status, reason=reason),
                tempfile.TemporaryDirectory() as temp,
            ):
                root = Path(temp)
                mapfile = root / "map.json"
                output = root / "receipt.json"
                mapfile.write_text(json.dumps(mapping))
                output.write_text("stale")
                error = urllib.error.HTTPError(
                    "https://api.github.com", status, "error", headers, None
                )
                with (
                    patch.object(producer, "MAP", mapfile),
                    patch.dict(
                        producer.os.environ,
                        {"GITHUB_SHA": SHA, "GITHUB_TOKEN": "test"},
                        clear=True,
                    ),
                    patch.object(
                        sys,
                        "argv",
                        ["producer", "--output", str(output), "--wait-seconds", "600"],
                    ),
                    patch.object(
                        producer.urllib.request,
                        "urlopen",
                        side_effect=[response(1, [check(1)]), error],
                    ) as opener,
                    patch.object(producer.time, "sleep"),
                    patch("builtins.print"),
                ):
                    self.assertEqual(producer.main(), 2)
                    self.assertEqual(opener.call_count, 2)
                receipt = json.loads(output.read_text())
                self.assertEqual(receipt["revision"], SHA)
                self.assertEqual(
                    receipt["check_snapshot"],
                    {"status": "UNAVAILABLE", "reason": reason},
                )
                self.assertEqual(receipt["areas"]["a"]["status"], "UNVERIFIED")
                self.assertFalse(receipt["areas"]["a"]["evidence"])


if __name__ == "__main__":
    unittest.main()
