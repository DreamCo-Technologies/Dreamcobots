import unittest
from buddy.learning.continuous_ingestion import IngestionError, parse_feed, _safe_feed_url


class ContinuousIngestionTests(unittest.TestCase):
    def test_atom_candidate_is_discovery_only(self):
        xml = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Paper</title><link href="https://arxiv.org/abs/1234.5678"/><summary>Abstract text</summary></entry></feed>"""
        rows = parse_feed(xml, source_id="arxiv-cs-ai", topic="AI",
                          feed_url="https://export.arxiv.org/api/query")
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["training_eligible"])
        self.assertEqual(rows[0]["rights_status"], "REVIEW_REQUIRED")
        self.assertTrue(rows[0]["human_review_required"])
        self.assertEqual(rows[0]["summary_candidate"], "Abstract text")

    def test_rss_candidate_supported(self):
        xml = b"""<rss><channel><item><title>Release</title><link>https://example.org/release</link><description>Notes</description></item></channel></rss>"""
        rows = parse_feed(xml, source_id="releases", topic="software",
                          feed_url="https://example.org/feed.xml")
        self.assertEqual(rows[0]["title"], "Release")

    def test_rejects_non_https_and_unapproved_host(self):
        with self.assertRaises(IngestionError):
            _safe_feed_url("http://arxiv.org/feed", {"arxiv.org"})
        with self.assertRaises(IngestionError):
            _safe_feed_url("https://evil.example/feed", {"arxiv.org"})

    def test_rejects_oversized_and_malformed_feeds(self):
        with self.assertRaises(IngestionError):
            parse_feed(b"x" * 2_000_001, source_id="x", topic="x", feed_url="https://x.example")
        with self.assertRaises(IngestionError):
            parse_feed(b"<not-closed", source_id="x", topic="x", feed_url="https://x.example")


if __name__ == "__main__":
    unittest.main()
