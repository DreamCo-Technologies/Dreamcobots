import unittest
from unittest.mock import patch
from buddy.bootcamp.source_adapters import (
    SourceAdapterError, google_search_discovery, huggingface_dataset_metadata,
    wikipedia_article,
)

class SourceAdapterTests(unittest.TestCase):
    def test_google_requires_credentials(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(SourceAdapterError):
                google_search_discovery("physics")
    def test_google_results_are_discovery_only(self):
        payload = {"items": [{"title": "Example", "link": "https://example.org",
                              "displayLink": "example.org", "snippet": "not training"}]}
        with patch("buddy.bootcamp.source_adapters._get_json", return_value=payload):
            rows = google_search_discovery("physics", api_key="key", search_engine_id="cx")
        self.assertEqual(rows[0]["use"], "discovery_only")
        self.assertNotIn("snippet", rows[0])
    def test_huggingface_metadata_is_revision_scoped_candidate(self):
        payload = {"sha": "abc123", "cardData": {"license": "mit"}, "gated": False}
        with patch("buddy.bootcamp.source_adapters._get_json", return_value=payload):
            result = huggingface_dataset_metadata("org/dataset")
        self.assertEqual(result["revision"], "abc123")
        self.assertEqual(result["use"], "training_candidate")
    def test_wikipedia_fetch_is_not_preapproved(self):
        payload = {"query": {"pages": {"1": {"title": "Physics",
            "extract": "A sample article.", "revisions": [{"revid": 42, "user": "Editor"}]}}}}
        with patch("buddy.bootcamp.source_adapters._get_json", return_value=payload):
            staged = wikipedia_article("Physics")
        self.assertEqual(staged.record.license_id, "CC BY-SA 4.0")
        self.assertEqual(staged.record.terms_reviewed_at, "")
        self.assertEqual(staged.content, b"A sample article.")

if __name__ == "__main__":
    unittest.main()
