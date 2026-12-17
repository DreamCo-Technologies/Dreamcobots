from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class NoSilentFallbackTests(unittest.TestCase):
    def test_github_routes_do_not_swallow_fallback_or_partial_push_errors(self):
        source = (ROOT / "server/routes.ts").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"catch\s*\{\s*\}")
        self.assertIn("README update failed after bot files were processed", source)
        self.assertIn("[github/status] unauthenticated public fallback failed", source)
        self.assertIn("[github/pull-requests] unauthenticated public fallback failed", source)
        self.assertIn("[github/repo-tree] unauthenticated public fallback failed", source)

    def test_dreamcode_lab_only_suppresses_malformed_stream_syntax(self):
        source = (ROOT / "client/src/pages/DreamCodeLabPage.tsx").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"catch\s*\{\s*\}")
        self.assertEqual(source.count("streamError instanceof SyntaxError"), 3)
        self.assertIn("Ignored malformed server-sent event", source)


if __name__ == "__main__":
    unittest.main()
