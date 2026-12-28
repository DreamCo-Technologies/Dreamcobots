import tempfile
import unittest
from pathlib import Path

from tools.build_buddy_auto_ingest_manifest import build_report


class BuddyAutoIngestManifestTests(unittest.TestCase):
    def test_new_sources_are_hashed_but_not_ingested_or_authorized(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "books").mkdir()
            (root / "books" / "guide.md").write_text("sample guide", encoding="utf-8")
            report, manifest = build_report(root)
            self.assertEqual(report["source_file_count"], 1)
            self.assertEqual(report["pending_rights_review_count"], 1)
            self.assertFalse(report["source_text_ingested"])
            self.assertFalse(report["model_weights_updated"])
            self.assertFalse(manifest["sources"][0]["training_authorized"])
            self.assertEqual(len(manifest["sources"][0]["sha256"]), 64)

    def test_duplicate_content_is_deduplicated_by_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "books").mkdir()
            (root / "transcripts").mkdir()
            (root / "books" / "a.md").write_text("same text", encoding="utf-8")
            (root / "transcripts" / "a.txt").write_text("same text", encoding="utf-8")
            report, manifest = build_report(root)
            self.assertEqual(report["unique_content_hash_count"], 1)
            self.assertEqual(report["duplicate_file_count"], 1)
            self.assertTrue(any(item["duplicate_of"] for item in manifest["sources"]))

    def test_youtube_urls_are_queued_without_downloading_captions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "videos").mkdir()
            (root / "videos" / "youtube_urls.txt").write_text(
                "# review later\nhttps://youtu.be/abc123\nhttps://example.com/not-youtube\n",
                encoding="utf-8",
            )
            report, manifest = build_report(root)
            self.assertEqual(report["youtube_url_count"], 1)
            self.assertEqual(report["youtube_rejected_count"], 1)
            queued = next(item for item in manifest["youtube_queue"] if "url" in item)
            self.assertFalse(queued["caption_downloaded"])
            self.assertFalse(queued["training_authorized"])

    def test_empty_folders_are_a_valid_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            report, manifest = build_report(Path(directory))
            self.assertEqual(report["source_file_count"], 0)
            self.assertEqual(manifest["sources"], [])


if __name__ == "__main__":
    unittest.main()
