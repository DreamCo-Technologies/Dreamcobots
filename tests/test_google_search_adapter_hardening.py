import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from buddy.bootcamp.source_adapters import (
    SourceAdapterError,
    _get_json,
    google_search_discovery,
    google_vertex_ai_search_discovery,
)


class GoogleSearchHardeningTests(unittest.TestCase):
    def test_rejects_blank_or_oversized_query_before_network(self):
        with self.assertRaises(ValueError):
            google_search_discovery(" ", api_key="k", search_engine_id="cx")
        with self.assertRaises(ValueError):
            google_search_discovery("x" * 513, api_key="k", search_engine_id="cx")

    def test_rejects_provider_error_payload(self):
        with (
            patch(
                "buddy.bootcamp.source_adapters._get_json",
                return_value={"error": {"code": 429}},
            ),
            self.assertRaises(SourceAdapterError),
        ):
            google_search_discovery("events", api_key="k", search_engine_id="cx")

    def test_discards_non_https_and_credential_urls(self):
        payload = {
            "items": [
                {
                    "title": "good",
                    "link": "https://events.example.org/show",
                    "displayLink": "events.example.org",
                },
                {"title": "bad scheme", "link": "http://events.example.org/show"},
                {
                    "title": "embedded credentials",
                    "link": "https://user:pass@events.example.org/show",
                },
                {"title": "empty username", "link": "https://@events.example.org/show"},
                {
                    "title": "invalid port",
                    "link": "https://events.example.org:bogus/show",
                },
                {"title": "broken IPv6", "link": "https://[broken"},
            ]
        }
        with patch("buddy.bootcamp.source_adapters._get_json", return_value=payload):
            results = google_search_discovery(
                "events", api_key="k", search_engine_id="cx"
            )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["use"], "discovery_only")
        self.assertNotIn("snippet", results[0])

    def test_vertex_search_is_scoped_to_configured_corpus_and_discovery_only(self):
        payload = {
            "results": [
                {
                    "document": {
                        "id": "doc-1",
                        "derivedStructData": {
                            "title": "Expo",
                            "link": "https://events.example.org/expo",
                        },
                    }
                }
            ]
        }
        with patch(
            "buddy.bootcamp.source_adapters._post_json", return_value=payload
        ) as post:
            rows = google_vertex_ai_search_discovery(
                "trade shows",
                project_id="dreamco-prod1",
                location="us",
                data_store_id="events-store",
                access_token="short-lived-token",
            )
        self.assertEqual(rows[0]["use"], "discovery_only")
        self.assertIn("configured Vertex AI Search corpus", rows[0]["notice"])
        self.assertIn("/dataStores/events-store/", post.call_args.args[0])
        self.assertTrue(
            post.call_args.args[0].startswith(
                "https://us-discoveryengine.googleapis.com/"
            )
        )
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"],
            "Bearer short-lived-token",
        )

    def test_vertex_search_uses_only_documented_global_us_and_eu_hosts(self):
        payload = {"results": []}
        expected = {
            "global": "https://discoveryengine.googleapis.com/",
            "us": "https://us-discoveryengine.googleapis.com/",
            "eu": "https://eu-discoveryengine.googleapis.com/",
        }
        for location, prefix in expected.items():
            with (
                self.subTest(location=location),
                patch(
                    "buddy.bootcamp.source_adapters._post_json", return_value=payload
                ) as post,
            ):
                google_vertex_ai_search_discovery(
                    "events",
                    project_id="dreamco-prod1",
                    location=location,
                    data_store_id="events-store",
                    access_token="token",
                )
                self.assertTrue(post.call_args.args[0].startswith(prefix))

    def test_vertex_search_rejects_invalid_resource_ids_before_network(self):
        with self.assertRaises(ValueError):
            google_vertex_ai_search_discovery(
                "events",
                project_id="../bad",
                location="us-central1",
                data_store_id="events-store",
                access_token="token",
            )

    def test_vertex_search_rejects_provider_errors(self):
        with (
            patch(
                "buddy.bootcamp.source_adapters._post_json",
                return_value={"error": {"code": 403}},
            ),
            self.assertRaises(SourceAdapterError),
        ):
            google_vertex_ai_search_discovery(
                "events",
                project_id="dreamco-prod1",
                location="us",
                data_store_id="events-store",
                access_token="token",
            )

    def test_vertex_rejects_unsupported_location_before_network(self):
        with (
            patch("buddy.bootcamp.source_adapters._post_json") as post,
            self.assertRaisesRegex(ValueError, "global, us, or eu"),
        ):
            google_vertex_ai_search_discovery(
                "events",
                project_id="dreamco-prod1",
                location="us-central1",
                data_store_id="events-store",
                access_token="synthetic",
            )
        post.assert_not_called()

    def test_vertex_skips_malformed_https_result_and_retains_valid_result(self):
        payload = {
            "results": [
                {"document": {"derivedStructData": {"link": "https://[broken"}}},
                {
                    "document": {
                        "derivedStructData": {"link": "https://@example.org/event"}
                    }
                },
                {
                    "document": {
                        "derivedStructData": {
                            "link": "https://example.org/event",
                            "title": "Event",
                        }
                    }
                },
            ]
        }
        with patch("buddy.bootcamp.source_adapters._post_json", return_value=payload):
            rows = google_vertex_ai_search_discovery(
                "events",
                project_id="dreamco-prod1",
                location="us",
                data_store_id="events-store",
                access_token="synthetic",
            )
        self.assertEqual([row["uri"] for row in rows], ["https://example.org/event"])

    def test_metadata_get_rejects_redirects(self):
        fake_opener = Mock()
        fake_opener.open.side_effect = HTTPError(
            "https://example.org/api", 302, "redirect", {}, None
        )
        with (
            patch(
                "buddy.bootcamp.source_adapters.urllib.request.build_opener",
                return_value=fake_opener,
            ) as build,
            self.assertRaisesRegex(SourceAdapterError, "HTTP 302"),
        ):
            _get_json(
                "https://example.org/api", headers={"Authorization": "Bearer synthetic"}
            )
        handler = build.call_args.args[0]
        self.assertIsNone(
            handler.redirect_request(
                None, None, 302, "redirect", {}, "https://other.example.org"
            )
        )

    def test_provider_error_does_not_expose_untrusted_error_text(self):
        with (
            patch(
                "buddy.bootcamp.source_adapters._get_json",
                return_value={"error": {"code": "unexpected provider detail"}},
            ),
            self.assertRaisesRegex(SourceAdapterError, "provider error: unknown"),
        ):
            google_search_discovery(
                "events", api_key="synthetic", search_engine_id="cx"
            )

    def test_rejects_invalid_items_shape(self):
        with (
            patch(
                "buddy.bootcamp.source_adapters._get_json", return_value={"items": {}}
            ),
            self.assertRaises(SourceAdapterError),
        ):
            google_search_discovery("events", api_key="k", search_engine_id="cx")


if __name__ == "__main__":
    unittest.main()
