import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from buddy_radar import WATCH, evidence_report, refresh, review


def fixture(path):
    if "search" in path:
        day = "2026-12-28" if "2026-12-28" in path else "2026-12-21"
        items = [
            {
                "id": i,
                "full_name": f"owner/repo{i}",
                "private": False,
                "fork": False,
                "created_at": day + "T12:00:00Z",
                "stargazers_count": i,
            }
            for i in range(100)
        ]
        return {"items": items, "total_count": 123, "incomplete_results": False}
    return [
        {
            "id": i,
            "draft": False,
            "prerelease": bool(i),
            "published_at": "2026-12-28",
            "html_url": "https://github.com/example/test/releases/tag/v1",
            "tag_name": "v1",
        }
        for i in range(2)
    ]


class RadarTest(unittest.TestCase):
    def test_rollover_dedup_and_failure(self):
        import json

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = datetime(2027, 1, 1, tzinfo=UTC)
            refresh(root, now, fixture, ["example/test"])
            previous = root / "week-2026-12-21.json"
            saved = previous.read_bytes()
            current = root / "week-2026-12-28.json"
            top = json.loads(current.read_text())["top"]
            self.assertEqual([r["stars"] for r in top], list(reversed(range(100))))
            refresh(root, now + timedelta(days=1), fixture, ["example/test"])
            self.assertEqual(previous.read_bytes(), saved)
            self.assertEqual(len(json.loads((root / "releases.json").read_text())), 1)
            before = current.read_bytes()
            with self.assertRaises(RuntimeError):
                refresh(
                    root, now, lambda p: dict(fixture(p), incomplete_results=True), []
                )
            self.assertEqual(current.read_bytes(), before)
            self.assertTrue(json.loads((root / "health.json").read_text())["failures"])

    def test_default_watch_requests_current_mlx_vlm_release_identity(self):
        import json

        calls = []

        def current_upstream(path):
            calls.append(path)
            if "search" in path:
                return fixture(path)
            repo = path.split("/repos/", 1)[1].split("/releases?", 1)[0]
            if repo == "ml-explore/mlx-vlm":
                raise RuntimeError("GitHub HTTP 404 for retired repository path")
            return [
                {
                    "id": 1,
                    "draft": False,
                    "prerelease": False,
                    "published_at": "2026-12-28",
                    "html_url": f"https://github.com/{repo}/releases/tag/v1",
                    "tag_name": "v1",
                }
            ]

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            refresh(root, datetime(2027, 1, 1, tzinfo=UTC), current_upstream)
            canonical = "Neywa-Labs/mlx-vlm"
            self.assertIn(f"/repos/{canonical}/releases?per_page=20", calls)
            self.assertNotIn("/repos/ml-explore/mlx-vlm/releases?per_page=20", calls)
            history = json.loads((root / "releases.json").read_text())
            self.assertEqual(len(history), len(WATCH))
            self.assertEqual(history[f"{canonical}/1"]["repo"], canonical)
            self.assertEqual(
                history[f"{canonical}/1"]["status"],
                "candidate only, requires evidence review",
            )
            self.assertEqual(
                json.loads((root / "health.json").read_text())["failures"], []
            )

    def test_unavailable_release_endpoint_remains_a_failure(self):
        import json

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = datetime(2027, 1, 1, tzinfo=UTC)
            refresh(root, now, fixture, ["example/test"])
            saved = (root / "releases.json").read_bytes()

            def missing_release(path):
                if "search" in path:
                    return fixture(path)
                raise RuntimeError("GitHub HTTP 404 for unavailable repository")

            with self.assertRaises(RuntimeError):
                refresh(root, now, missing_release, ["example/test"])
            self.assertEqual((root / "releases.json").read_bytes(), saved)
            health = json.loads((root / "health.json").read_text())
            self.assertEqual(len(health["failures"]), 1)
            self.assertIn("HTTP 404", health["failures"][0])

    def test_evidence_admission(self):
        import copy

        source = "https://github.com/example/test"
        key = "example/test/1"
        history = {key: {"repo": "example/test", "url": source + "/releases/tag/v1"}}
        valid = {
            "release_key": key,
            "release_url": history[key]["url"],
            "kind": "model",
            "code_license": "Apache-2.0",
            "weight_license": "MIT",
            "license_url": source + "/blob/v1/LICENSE",
            "weight_license_url": source + "/blob/v1/WEIGHTS_LICENSE",
            "offline_inference": True,
            "runtime_network_required": False,
            "tested_hardware": "fixture host",
            "minimum_hardware": "not independently tested",
            "tested_ram_gib": 24,
            "minimum_ram_gib": 8,
            "disk_gib": 2,
            "setup_dependencies": "local packages",
            "runtime_dependencies": "CPU",
            "offline_limitations": "fixture",
            "redistribution_conditions": "retain notices",
            "reviewed_by": "local fixture review",
            "implementation_opportunity": "offline adapter",
            "offline_validation_test": "separate held-out prompt suite",
            "benchmark": {
                "url": source + "/blob/v1/BENCH.md",
                "workload": "fixture case",
                "configuration": "same CPU",
                "unit": "ms",
                "runner": "fixture author",
                "baseline_revision": "v0",
                "result": 8,
                "baseline": 10,
                "direction": "lower",
            },
        }
        result = evidence_report(history, [valid])
        self.assertEqual(result["verified_improvements"], 0)
        self.assertEqual(len(result["review_candidates"]), 1)
        self.assertFalse(result["review_candidates"][0]["buddy_benchmark_run"])
        self.assertFalse(result["review_candidates"][0]["training_authorized"])
        for edits in (
            {"weight_license": "restricted"},
            {"runtime_network_required": True},
            {"minimum_ram_gib": True},
            {"release_url": "https://evil.example/data"},
            {"benchmark": dict(valid["benchmark"], result=20)},
            {"benchmark": dict(valid["benchmark"], url="https://evil.example")},
            {"benchmark": dict(valid["benchmark"], baseline=0)},
        ):
            with self.subTest(edits=edits):
                bad = copy.deepcopy(valid)
                bad.update(edits)
                self.assertEqual(len(evidence_report(history, [bad])["rejected"]), 1)
        self.assertEqual(len(evidence_report(history, [valid, valid])["rejected"]), 1)

    def test_review_artifact_offline(self):
        import json

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            refresh(root, datetime(2027, 1, 1, tzinfo=UTC), fixture, ["example/test"])
            source = root / "local-input.json"
            source.write_text(json.dumps([{"release_key": "unknown"}]))
            output = review(root, source)
            self.assertEqual(output["verified_improvements"], 0)
            self.assertEqual(output["unreviewed"], 1)
            self.assertEqual(
                json.loads((root / "evidence-review.json").read_text()), output
            )
