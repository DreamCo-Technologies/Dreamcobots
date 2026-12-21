import unittest
from unittest.mock import patch
from buddy.bootcamp.source_adapters import SourceAdapterError, google_search_discovery, google_vertex_ai_search_discovery

class GoogleSearchHardeningTests(unittest.TestCase):
    def test_rejects_blank_or_oversized_query_before_network(self):
        with self.assertRaises(ValueError): google_search_discovery(" ",api_key="k",search_engine_id="cx")
        with self.assertRaises(ValueError): google_search_discovery("x"*513,api_key="k",search_engine_id="cx")
    def test_rejects_provider_error_payload(self):
        with patch("buddy.bootcamp.source_adapters._get_json",return_value={"error":{"code":429}}):
            with self.assertRaises(SourceAdapterError): google_search_discovery("events",api_key="k",search_engine_id="cx")
    def test_discards_non_https_and_credential_urls(self):
        payload={"items":[
            {"title":"good","link":"https://events.example.org/show","displayLink":"events.example.org"},
            {"title":"bad scheme","link":"http://events.example.org/show"},
            {"title":"embedded credentials","link":"https://user:pass@events.example.org/show"}]}
        with patch("buddy.bootcamp.source_adapters._get_json",return_value=payload):
            results=google_search_discovery("events",api_key="k",search_engine_id="cx")
        self.assertEqual(len(results),1)
        self.assertEqual(results[0]["use"],"discovery_only")
        self.assertNotIn("snippet",results[0])
    def test_vertex_search_is_scoped_to_configured_corpus_and_discovery_only(self):
        payload={"results":[{"document":{"id":"doc-1","derivedStructData":{"title":"Expo","link":"https://events.example.org/expo"}}}]}
        with patch("buddy.bootcamp.source_adapters._post_json",return_value=payload) as post:
            rows=google_vertex_ai_search_discovery("trade shows",project_id="dreamco-prod1",location="us-central1",data_store_id="events-store",access_token="short-lived-token")
        self.assertEqual(rows[0]["use"],"discovery_only")
        self.assertIn("configured Vertex AI Search corpus",rows[0]["notice"])
        self.assertIn("/dataStores/events-store/",post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"],"Bearer short-lived-token")
    def test_vertex_search_rejects_invalid_resource_ids_before_network(self):
        with self.assertRaises(ValueError):
            google_vertex_ai_search_discovery("events",project_id="../bad",location="us-central1",data_store_id="events-store",access_token="token")
    def test_vertex_search_rejects_provider_errors(self):
        with patch("buddy.bootcamp.source_adapters._post_json",return_value={"error":{"code":403}}):
            with self.assertRaises(SourceAdapterError):
                google_vertex_ai_search_discovery("events",project_id="dreamco-prod1",location="us-central1",data_store_id="events-store",access_token="token")
    def test_rejects_invalid_items_shape(self):
        with patch("buddy.bootcamp.source_adapters._get_json",return_value={"items":{}}):
            with self.assertRaises(SourceAdapterError): google_search_discovery("events",api_key="k",search_engine_id="cx")

if __name__=="__main__": unittest.main()
