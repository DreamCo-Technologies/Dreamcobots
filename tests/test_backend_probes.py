import unittest
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from buddy.models import backend_probes


class _Response:
    def __init__(self, status=200, payload=b"{}"):
        self.status = status
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        return self.payload


class BackendProbeTests(unittest.TestCase):
    def test_loopback_url_accepts_localhost_ipv4_and_ipv6(self):
        self.assertEqual(backend_probes._loopback_url("http://localhost:11434/"), "http://localhost:11434")
        self.assertEqual(backend_probes._loopback_url("http://127.0.0.1:8080/"), "http://127.0.0.1:8080")
        self.assertEqual(backend_probes._loopback_url("http://[::1]:8080/"), "http://[::1]:8080")

    def test_loopback_url_rejects_remote_hosts_credentials_and_https(self):
        for endpoint in (
            "https://localhost:11434",
            "http://example.com:11434",
            "http://192.0.2.10:11434",
            "http://user:password@127.0.0.1:11434",
        ):
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    backend_probes._loopback_url(endpoint)

    def test_http_probe_reports_ready_and_uses_bounded_timeout(self):
        with patch.object(backend_probes, "urlopen", return_value=_Response(status=204)) as open_url:
            result = backend_probes._http_probe("http://127.0.0.1:8080", timeout_seconds=1)
        self.assertEqual(result, {"status": "ready", "http_status": 204})
        self.assertEqual(open_url.call_args.kwargs["timeout"], 1)
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:8080/health")
        self.assertEqual(request.get_method(), "GET")

    def test_http_probe_rejects_oversized_responses(self):
        with patch.object(backend_probes, "urlopen", return_value=_Response(payload=b"x" * 65537)):
            result = backend_probes._http_probe("http://127.0.0.1:8080")
        self.assertEqual(result, {"status": "unhealthy", "reason": "probe_response_too_large"})

    def test_http_probe_reports_http_and_transport_failures_without_raising(self):
        http_error = HTTPError("http://127.0.0.1/health", 503, "unavailable", None, None)
        with patch.object(backend_probes, "urlopen", side_effect=http_error):
            self.assertEqual(
                backend_probes._http_probe("http://127.0.0.1:8080"),
                {"status": "unhealthy", "http_status": 503},
            )
        with patch.object(backend_probes, "urlopen", side_effect=URLError("offline")):
            result = backend_probes._http_probe("http://127.0.0.1:8080")
        self.assertEqual(result, {"status": "unavailable", "error_type": "URLError"})

    def test_llama_cpp_probe_blocks_non_loopback_endpoints(self):
        result = backend_probes.probe_llama_cpp("http://example.com:8080")
        self.assertEqual(result["status"], "blocked")
        self.assertIn("loopback", result["reason"])

    def test_ollama_probe_reports_local_models_and_never_falls_back_remotely(self):
        with patch("buddy.learning.ollama_runtime.OllamaLocalRuntime") as runtime:
            runtime.return_value.list_models.return_value = {"models": [{}, {}]}
            result = backend_probes.probe_ollama("http://127.0.0.1:11434")
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["models_reported"], 2)
        self.assertEqual(result["endpoint_scope"], "loopback")
        self.assertFalse(result["remote_fallback"])

    def test_local_backend_summary_marks_network_policy_explicitly(self):
        with (
            patch.object(backend_probes, "probe_ollama", return_value={"status": "unavailable"}),
            patch.object(backend_probes, "probe_llama_cpp", return_value={"status": "unavailable"}),
            patch.object(backend_probes, "probe_mlx", return_value={"status": "unavailable"}),
            patch.object(backend_probes, "probe_accelerators", return_value={"cpu": {"status": "available"}}),
        ):
            result = backend_probes.probe_local_backends()
        self.assertEqual(result["schema"], "dreamco.local_backend_probe.v1")
        self.assertFalse(result["network_policy"]["remote_endpoints_probed"])
        self.assertFalse(result["network_policy"]["silent_remote_fallback"])


if __name__ == "__main__":
    unittest.main()
