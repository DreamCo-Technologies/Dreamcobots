import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from buddy.bootcamp.source_adapters import (
    SourceAdapterError, google_search_discovery, huggingface_dataset_metadata,
    import_local_source, wikipedia_article,
)

from buddy.bootcamp.source_registry import SourceUse, evaluate_source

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
        payload = {"sha": "a" * 40, "cardData": {"license": "mit"}, "gated": True}
        with patch("buddy.bootcamp.source_adapters._get_json", return_value=payload):
            result = huggingface_dataset_metadata("org/dataset")
        self.assertEqual(result["revision"], "a" * 40)
        self.assertTrue(result["gated"])
        self.assertEqual(result["use"], "training_candidate")
    def test_wikipedia_fetch_is_not_preapproved(self):
        payload = {"query": {"pages": {"1": {"title": "Physics",
            "extract": "A sample article.", "revisions": [{"revid": 42, "user": "Editor"}]}}}}
        with patch("buddy.bootcamp.source_adapters._get_json", return_value=payload):
            staged = wikipedia_article("Physics")
        self.assertEqual(staged.record.license_id, "CC BY-SA 4.0")
        self.assertEqual(staged.record.terms_reviewed_at, "")
        self.assertEqual(staged.record.revision_id, "42")
        self.assertEqual(staged.content, b"A sample article.")
        self.assertEqual(evaluate_source(staged.record).use, SourceUse.TRAINING_CANDIDATE)

    def test_local_file_staging_records_exact_hash_and_rights_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "lesson.txt"
            source.write_text("DreamCo lesson", encoding="utf-8")
            staged = import_local_source(
                str(source), source_id="lesson-1", title="Lesson",
                uri="https://dreamco.example/lesson", license_id="MIT",
                rights_basis="First-party authored content",
                commercial_use=True, redistribution_allowed=True,
                permission_evidence="dreamco-authorship:lesson-1",
                terms_reviewed_at="2026-12-02T00:00:00Z",
                attribution_text="DreamCo Technologies",
                owner_or_author="DreamCo Technologies",
            )
            self.assertEqual(staged.content, b"DreamCo lesson")
            self.assertEqual(staged.record.content_sha256,
                             hashlib.sha256(b"DreamCo lesson").hexdigest())
            self.assertEqual(staged.record.owner_or_author, "DreamCo Technologies")

if __name__ == "__main__":
    unittest.main()
