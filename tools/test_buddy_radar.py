import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from buddy_radar import refresh


def fixture(path):
    if "search" in path:
        day = "2026-12-28" if "2026-12-28" in path else "2026-12-21"
        items = [dict(id=i, full_name=f"owner/repo{i}", private=False, fork=False,
                      created_at=day + "T12:00:00Z", stargazers_count=i) for i in range(100)]
        return dict(items=items, total_count=123, incomplete_results=False)
    return [dict(id=i, draft=False, prerelease=bool(i), published_at="2026-12-28",
                 html_url="https://github.com/example/test", tag_name="v1") for i in range(2)]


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
                refresh(root, now, lambda p: dict(fixture(p), incomplete_results=True), [])
            self.assertEqual(current.read_bytes(), before)
            self.assertTrue(json.loads((root / "health.json").read_text())["failures"])
