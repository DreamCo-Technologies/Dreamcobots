"""Exercise the production radar policy with local metadata fixtures."""

import json
import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.buddy_radar import WATCH, evidence_report, refresh


class BuddyRadarContractTests(unittest.TestCase):
    def test_watch_identity_and_release_candidate_cannot_self_certify(self):
        requests = []

        def metadata(path):
            requests.append(path)
            if path.startswith("/search"):
                date = "2026-12-28" if "2026-12-28" in path else "2026-12-21"
                return {
                    "total_count": 1,
                    "incomplete_results": False,
                    "items": [
                        {
                            "id": 99,
                            "full_name": "example/radar-test",
                            "private": False,
                            "fork": False,
                            "created_at": date + "T12:00:00Z",
                            "stargazers_count": 2,
                        }
                    ],
                }
            repo = path.split("/repos/", 1)[1].split("/releases?", 1)[0]
            return [
                {
                    "id": 12,
                    "draft": False,
                    "prerelease": False,
                    "published_at": "2026-12-28",
                    "html_url": f"https://github.com/{repo}/releases/tag/v1",
                    "tag_name": "v1",
                }
            ]

        with TemporaryDirectory() as directory:
            root = Path(directory)
            refresh(root, datetime(2027, 1, 1, tzinfo=UTC), metadata)
            history = json.loads((root / "releases.json").read_text())
            self.assertEqual(len(history), len(WATCH))
            key = "Neywa-Labs/mlx-vlm/12"
            self.assertIn(key, history)
            self.assertIn("/repos/Neywa-Labs/mlx-vlm/releases?per_page=20", requests)
            self.assertTrue(
                history[key]["url"].startswith("https://github.com/Neywa-Labs/mlx-vlm/")
            )
            result = evidence_report(
                history, [{"release_key": key, "training_authorized": True}]
            )
            self.assertEqual(result["verified_improvements"], 0)
            self.assertEqual(result["review_candidates"], [])
            self.assertEqual(len(result["rejected"]), 1)
