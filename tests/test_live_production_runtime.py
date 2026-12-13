from __future__ import annotations

import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from io import BytesIO

from tools.verify_live_production_runtime import (
    build_receipt,
    request_json,
    validate_https_url,
)
from tools.build_full_system_certification import live_production_runtime_smoke_ready


def live_health():
    return {
        "ok": True,
        "environment": "production",
        "runtimeMode": "full",
        "routeRuntimeInitialized": True,
        "routeRuntimeFailure": None,
    }


def live_readiness():
    return {
        "ready": True,
        "checks": {
            "databaseConfigured": True,
            "databaseHealthy": True,
            "routeRuntimeInitialized": True,
            "routeRuntimeFailure": None,
            "stripeConfigured": True,
            "stripeWebhookConfigured": True,
            "openaiConfigured": True,
        },
    }


def receipt(**overrides):
    payload = build_receipt(
        health_status=200,
        health=live_health(),
        health_raw=b'{"ok":true}',
        health_error=None,
        readiness_status=200,
        readiness=live_readiness(),
        readiness_raw=b'{"ready":true}',
        readiness_error=None,
        health_url="https://dreamco.example/api/health",
        readiness_url="https://dreamco.example/api/ready",
        target_host="dreamco.example",
        commit_sha="a" * 40,
        run_id="123456",
        run_attempt="1",
        tested_at="2026-12-13T18:00:00+00:00",
    )
    payload.update(overrides)
    return payload


class LiveProductionRuntimeProbeTests(unittest.TestCase):
    def test_only_https_external_targets_are_accepted(self):
        self.assertEqual(validate_https_url("https://dreamco.example")[1], "dreamco.example")
        for value in (
            "http://dreamco.example",
            "https://user:pass@dreamco.example",
            "https://dreamco.example?token=secret",
            "https://localhost",
            "https://127.0.0.1",
            "https://192.168.1.5",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_https_url(value)

    def test_live_receipt_is_read_only_and_commit_run_bound(self):
        payload = receipt()
        self.assertTrue(live_production_runtime_smoke_ready(payload))
        self.assertTrue(payload["read_only"])
        self.assertFalse(payload["writes_performed"])
        self.assertFalse(payload["deployment_performed"])
        self.assertEqual(payload["commit_sha"], "a" * 40)
        self.assertEqual(payload["run_id"], 123456)
        self.assertEqual(payload["run_attempt"], 1)
        self.assertEqual(payload["evidence_reference"], "config/generated/live-production-runtime-smoke.json")

    def test_live_receipt_fails_closed_for_missing_provider_configuration(self):
        payload = receipt(external_configuration={"stripe": False, "stripe_webhook": True, "openai": True})
        self.assertFalse(live_production_runtime_smoke_ready(payload))

    def test_live_receipt_fails_closed_for_wrong_commit_or_environment(self):
        self.assertFalse(live_production_runtime_smoke_ready(receipt(commit_sha="not-a-commit")))
        self.assertFalse(live_production_runtime_smoke_ready(receipt(environment="sandbox")))
        self.assertFalse(live_production_runtime_smoke_ready(receipt(writes_performed=True)))
        self.assertFalse(live_production_runtime_smoke_ready(receipt(readiness_status=503)))

    def test_live_receipt_fails_closed_for_missing_run_provenance_or_hashes(self):
        self.assertFalse(live_production_runtime_smoke_ready(receipt(run_id=None)))
        self.assertFalse(live_production_runtime_smoke_ready(receipt(health_payload_sha256="bad")))
        self.assertFalse(live_production_runtime_smoke_ready(receipt(tested_at="yesterday")))

    def test_request_json_uses_get_and_never_logs_authorization(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return b'{"ok":true}'
        with patch("tools.verify_live_production_runtime.urllib.request.urlopen", return_value=Response()) as mocked:
            status, body, raw, error = request_json("https://dreamco.example/api/health", "secret-token")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        self.assertEqual(raw, b'{"ok":true}')
        self.assertIsNone(error)
        request = mocked.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer secret-token")

    def test_http_error_body_is_captured_without_raising(self):
        error = HTTPError("https://dreamco.example/api/ready", 503, "not ready", {}, BytesIO(b'{"ready":false}'))
        with patch("tools.verify_live_production_runtime.urllib.request.urlopen", side_effect=error):
            status, body, raw, code = request_json("https://dreamco.example/api/ready")
        self.assertEqual(status, 503)
        self.assertEqual(body, {"ready": False})
        self.assertEqual(raw, b'{"ready":false}')
        self.assertEqual(code, "http_503")

    def test_receipt_does_not_store_full_urls_or_auth_tokens(self):
        payload = receipt()
        serialized = json.dumps(payload)
        self.assertNotIn("https://dreamco.example", serialized)
        self.assertNotIn("secret-token", serialized)
        self.assertEqual(payload["target_host"], "dreamco.example")
        self.assertEqual(len(payload["target_url_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
