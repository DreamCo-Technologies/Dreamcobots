from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from buddy.research.google_search_adapter import GoogleCustomSearchAdapter
from buddy.research.permissions import mint_research_permit

KEY = "google-adapter-test-key-at-least-thirty-two-characters"


class GoogleSearchAdapterTests(unittest.TestCase):
    def test_adapter_requires_valid_signed_scope_before_network_access(self):
        adapter = GoogleCustomSearchAdapter(api_key="key", cx_id="cx")
        with patch("urllib.request.urlopen") as opened:
            with self.assertRaises(PermissionError):
                adapter.search("Qwen docs")
            opened.assert_not_called()

    def test_adapter_uses_google_custom_search_endpoint_and_filters_domains(self):
        permit = mint_research_permit(
            approved_by="owner",
            topics=("qwen",),
            allowed_domains=("huggingface.co",),
            signing_key=KEY,
            max_queries=1,
        )
        adapter = GoogleCustomSearchAdapter(
            api_key="key", cx_id="cx", permit=permit, signing_key=KEY
        )

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(
                    {
                        "items": [
                            {
                                "title": "Model card",
                                "link": "https://huggingface.co/example/model",
                                "snippet": "card",
                            },
                            {
                                "title": "Spoofed",
                                "link": "https://huggingface.co.attacker.example/model",
                                "snippet": "bad",
                            },
                        ]
                    }
                ).encode()

        with patch("urllib.request.urlopen", return_value=Response()) as opened:
            rows = adapter.search("Qwen official model card")
        self.assertEqual([row["title"] for row in rows], ["Model card"])
        self.assertIn(
            "customsearch.googleapis.com/customsearch/v1",
            opened.call_args.args[0].full_url,
        )


if __name__ == "__main__":
    unittest.main()
