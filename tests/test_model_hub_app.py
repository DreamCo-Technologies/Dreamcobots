from __future__ import annotations

import json
import os
import unittest
from unittest.mock import patch

from buddy.api.model_hub_app import create_model_hub_wsgi_app


class ModelHubApplicationWiringTests(unittest.TestCase):
    def call_wsgi(self, app, path):
        captured = {}
        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)
        body = b"".join(app({
            "REQUEST_METHOD": "GET",
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "CONTENT_LENGTH": "0",
            "wsgi.input": __import__("io").BytesIO(b""),
        }, start_response))
        return captured, json.loads(body)

    def test_missing_trust_configuration_is_live_but_not_ready(self):
        with patch.dict(os.environ, {}, clear=True):
            app = create_model_hub_wsgi_app()
        live, live_body = self.call_wsgi(app, "/health/live")
        ready, ready_body = self.call_wsgi(app, "/health/ready")
        self.assertEqual(live["status"], "200 OK")
        self.assertEqual(live_body["status"], "live")
        self.assertEqual(ready["status"], "503 Service Unavailable")
        self.assertEqual(ready_body["status"], "not_ready")
        self.assertIn("DREAMCO_MODEL_HUB_AUTH_KEY", ready_body["missing_configuration"])


if __name__ == "__main__":
    unittest.main()
