import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from buddy.bootcamp.source_adapters import (
    SourceAdapterError,
    _post_json,
    google_search_discovery,
    google_vertex_ai_search_discovery,
    huggingface_dataset_metadata,
    import_local_source,
    wikipedia_article,
)


class BuddyBootcampSourceAdapterTests(unittest.TestCase):
    def test_google_search_discovery_returns_validated_metadata_only(self):
        payload = {
            "items": [
                {
                    "title": "Official opportunity",
                    "link": "https://example.test/opportunity",
                    "displayLink": "example.test",
                    "snippet": "This snippet must not become training data.",
                },
                {"title": "Insecure", "link": "http://example.test/insecure"},
                {
                    "title": "Credential URL",
                    "link": "https://user:pass@example.test/private",
                },
                "not-an-object",
            ]
        }
        with patch(
            "buddy.bootcamp.source_adapters._get_json", return_value=payload
        ) as get_json:
            rows = google_search_discovery(
                "community events",
                api_key="test-key",
                search_engine_id="test-engine",
            )
        get_json.assert_called_once()
        assert len(rows) == 1
        assert rows[0]["uri"] == "https://example.test/opportunity"
        assert rows[0]["use"] == "discovery_only"
        assert "snippet" not in rows[0]
        assert "training data" in rows[0]["notice"]

    def test_google_search_discovery_fails_closed_on_invalid_query_or_missing_credentials(
        self,
    ):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "query must contain"):
                google_search_discovery("")
            with self.assertRaisesRegex(
                SourceAdapterError, "credentials are not configured"
            ):
                google_search_discovery("events", api_key="", search_engine_id="")

    def test_vertex_search_uses_only_valid_https_documents_from_configured_corpus(self):
        payload = {
            "results": [
                {
                    "document": {
                        "derivedStructData": {
                            "title": "Verified venue calendar",
                            "link": "https://venue.example.test/calendar",
                        }
                    }
                },
                {
                    "document": {
                        "structData": {"title": "Insecure", "url": "http://bad.example"}
                    }
                },
                {"document": {"derivedStructData": []}},
            ]
        }
        with patch(
            "buddy.bootcamp.source_adapters._post_json", return_value=payload
        ) as post_json:
            rows = google_vertex_ai_search_discovery(
                "venue calendar",
                project_id="dreamco-project1",
                location="us",
                data_store_id="events_store",
                access_token="synthetic-token",
            )
        post_json.assert_called_once()
        assert len(rows) == 1
        assert rows[0]["kind"] == "google_vertex_ai_search"
        assert rows[0]["use"] == "discovery_only"

    def test_authenticated_vertex_metadata_rejects_redirects(self):
        fake_opener = Mock()
        fake_opener.open.side_effect = HTTPError(
            "https://discoveryengine.googleapis.com/", 302, "redirect", {}, None
        )
        with (
            patch(
                "buddy.bootcamp.source_adapters.urllib.request.build_opener",
                return_value=fake_opener,
            ) as build_opener,
            self.assertRaisesRegex(SourceAdapterError, "HTTP 302"),
        ):
            _post_json(
                "https://discoveryengine.googleapis.com/v1/search",
                headers={"Authorization": "Bearer synthetic-token"},
                body={"query": "events"},
            )
        handler = build_opener.call_args.args[0]
        assert handler.__class__.__name__ == "_NoRedirectHandler"
        assert (
            handler.redirect_request(
                None, None, 302, "redirect", {}, "http://attacker.test"
            )
            is None
        )

    def test_huggingface_metadata_is_revision_and_license_metadata_only(self):
        payload = {
            "sha": "a" * 40,
            "cardData": {"license": "mit"},
            "gated": False,
            "private": False,
            "tags": ["text"],
        }
        with patch(
            "buddy.bootcamp.source_adapters._get_json", return_value=payload
        ) as get_json:
            row = huggingface_dataset_metadata("owner/dataset")
        get_json.assert_called_once()
        assert row["revision"] == "a" * 40
        assert row["license"] == "mit"
        assert row["use"] == "training_candidate"
        assert (
            "do not download" in row["notice"].lower()
            or "before staging" in row["notice"].lower()
        )

    def test_wikipedia_article_records_revision_and_content_hash(self):
        payload = {
            "query": {
                "pages": {
                    "123": {
                        "title": "Example Article",
                        "extract": "Public article text.",
                        "revisions": [{"revid": 456, "user": "Example Author"}],
                    }
                }
            }
        }
        with patch("buddy.bootcamp.source_adapters._get_json", return_value=payload):
            staged = wikipedia_article("Example Article")
        assert staged.record.revision_id == "456"
        assert staged.record.owner_or_author == "Example Author"
        assert staged.record.license_id == "CC BY-SA 4.0"
        assert (
            staged.record.content_sha256
            == hashlib.sha256(b"Public article text.").hexdigest()
        )
        assert staged.content == b"Public article text."

    def test_local_source_staging_hashes_user_supplied_bytes_without_granting_training_rights(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "lesson.txt"
            source.write_bytes(b"owner supplied content")
            staged = import_local_source(
                str(source),
                source_id="local-lesson",
                title="Owner lesson",
                uri="https://owner.example.test/lesson",
                license_id="proprietary",
                rights_basis="Owner supplied file",
                commercial_use=False,
                redistribution_allowed=False,
                permission_evidence="rights-review:owner-confirmed",
                terms_reviewed_at="2026-12-22T00:00:00+00:00",
            )
        assert staged.content == b"owner supplied content"
        assert (
            staged.record.content_sha256 == hashlib.sha256(staged.content).hexdigest()
        )
        assert staged.record.commercial_use is False
        assert staged.record.redistribution_allowed is False
