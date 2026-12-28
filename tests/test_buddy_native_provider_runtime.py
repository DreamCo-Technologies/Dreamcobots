import json
import os
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from buddy.models.native_provider_runtime import (
    NativeProviderError,
    anthropic_messages,
    gemini_generate_content,
)


class Response:
    def __init__(self, payload):
        self.payload = payload
        self.status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        raw = json.dumps(self.payload).encode()
        return raw if size < 0 else raw[:size]


class NativeProviderTests(unittest.TestCase):
    def test_anthropic_native_protocol_and_evidence(self):
        captured = {}

        def opener(req, timeout):
            captured.update(
                url=req.full_url,
                key=req.get_header("X-api-key"),
                version=req.get_header("Anthropic-version"),
                body=json.loads(req.data),
            )
            return Response(
                {
                    "model": "claude-test",
                    "content": [{"type": "text", "text": "teacher response"}],
                    "usage": {"input_tokens": 11, "output_tokens": 7},
                }
            )

        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret"}, clear=True):
            result = anthropic_messages(
                "claude-test",
                [{"role": "user", "content": "teach"}],
                allowed_models=["claude-test"],
                paid_approval_id="approval-1",
                opener=opener,
            )
        self.assertEqual(result["response_text"], "teacher response")
        self.assertEqual(result["usage"]["prompt_tokens"], 11)
        self.assertEqual(captured["url"], "https://api.anthropic.com/v1/messages")
        self.assertEqual(captured["key"], "secret")
        self.assertEqual(captured["body"]["messages"][0]["role"], "user")
        self.assertFalse(result["credentials_emitted"])

    def test_gemini_native_protocol_and_evidence(self):
        captured = {}

        def opener(req, timeout):
            captured.update(
                url=req.full_url,
                key=req.get_header("X-goog-api-key"),
                body=json.loads(req.data),
            )
            return Response(
                {
                    "candidates": [
                        {"content": {"parts": [{"text": "Gemini teacher"}]}}
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 3,
                        "candidatesTokenCount": 4,
                        "totalTokenCount": 7,
                    },
                }
            )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True):
            result = gemini_generate_content(
                "gemini-test",
                [
                    {"role": "assistant", "content": "prior"},
                    {"role": "user", "content": "next"},
                ],
                allowed_models=["gemini-test"],
                paid_approval_id="approval-2",
                opener=opener,
            )
        self.assertEqual(result["response_text"], "Gemini teacher")
        self.assertEqual(captured["key"], "secret")
        self.assertTrue(captured["url"].endswith("/models/gemini-test:generateContent"))
        self.assertEqual(captured["body"]["contents"][0]["role"], "model")

    def test_approval_and_allowlist_are_mandatory(self):
        env = {"ANTHROPIC_API_KEY": "secret", "GEMINI_API_KEY": "secret"}
        with (
            patch.dict(os.environ, env, clear=True),
            self.assertRaisesRegex(NativeProviderError, "approval"),
        ):
            anthropic_messages(
                "x",
                [{"role": "user", "content": "hi"}],
                allowed_models=["x"],
                paid_approval_id="",
            )
        with (
            patch.dict(os.environ, env, clear=True),
            self.assertRaisesRegex(NativeProviderError, "allowlist"),
        ):
            gemini_generate_content(
                "x",
                [{"role": "user", "content": "hi"}],
                allowed_models=["y"],
                paid_approval_id="A",
            )

    def test_gemini_rejects_path_like_model_ids(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True),
            self.assertRaisesRegex(NativeProviderError, "invalid_gemini_model_id"),
        ):
            gemini_generate_content(
                "gemini-test/../../other",
                [{"role": "user", "content": "hi"}],
                allowed_models=["gemini-test/../../other"],
                paid_approval_id="A",
            )

    def test_gemini_rejects_malformed_candidate_content(self):
        def opener(req, timeout):
            return Response({"candidates": [{"content": "not-an-object"}]})

        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True),
            self.assertRaisesRegex(
                NativeProviderError, "gemini_response_content_invalid"
            ),
        ):
            gemini_generate_content(
                "gemini-test",
                [{"role": "user", "content": "hi"}],
                allowed_models=["gemini-test"],
                paid_approval_id="A",
                opener=opener,
            )

    def test_gemini_rejects_malformed_usage_metadata(self):
        def opener(req, timeout):
            return Response(
                {
                    "candidates": [{"content": {"parts": [{"text": "answer"}]}}],
                    "usageMetadata": ["invalid"],
                }
            )

        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic"}, clear=True),
            self.assertRaisesRegex(
                NativeProviderError, "gemini_response_usage_invalid"
            ),
        ):
            gemini_generate_content(
                "gemini-test",
                [{"role": "user", "content": "hi"}],
                allowed_models=["gemini-test"],
                paid_approval_id="test",
                opener=opener,
            )

    def test_default_native_provider_transport_does_not_follow_redirects(self):
        fake_opener = Mock()
        fake_opener.open.side_effect = HTTPError(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent",
            302,
            "redirect",
            {},
            None,
        )
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic"}, clear=True),
            patch(
                "buddy.models.native_provider_runtime.build_opener",
                return_value=fake_opener,
            ) as build,
            self.assertRaisesRegex(NativeProviderError, "provider_http_status_302"),
        ):
            gemini_generate_content(
                "gemini-test",
                [{"role": "user", "content": "hi"}],
                allowed_models=["gemini-test"],
                paid_approval_id="test",
            )
        handler = build.call_args.args[0]
        self.assertIsNone(
            handler.redirect_request(
                None, None, 302, "redirect", {}, "https://other.example.org"
            )
        )

    def test_provider_response_is_bounded(self):
        class Oversized:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, size=-1):
                return b"x" * (size + 1)

        def opener(req, timeout):
            return Oversized()

        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True),
            self.assertRaisesRegex(NativeProviderError, "exceeds_2_mib"),
        ):
            gemini_generate_content(
                "gemini-test",
                [{"role": "user", "content": "hi"}],
                allowed_models=["gemini-test"],
                paid_approval_id="A",
                opener=opener,
            )

    def test_missing_credentials_block_calls(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            self.assertRaisesRegex(NativeProviderError, "credential_not_configured"),
        ):
            anthropic_messages(
                "claude-test",
                [{"role": "user", "content": "hi"}],
                allowed_models=["claude-test"],
                paid_approval_id="A",
            )
        with (
            patch.dict(os.environ, {}, clear=True),
            self.assertRaisesRegex(NativeProviderError, "credential_not_configured"),
        ):
            gemini_generate_content(
                "gemini-test",
                [{"role": "user", "content": "hi"}],
                allowed_models=["gemini-test"],
                paid_approval_id="A",
            )

    def test_invalid_roles_and_bounds_rejected(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True),
            self.assertRaises(NativeProviderError),
        ):
            gemini_generate_content(
                "gemini-test",
                [{"role": "system", "content": "blocked"}],
                allowed_models=["gemini-test"],
                paid_approval_id="A",
            )
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True),
            self.assertRaises(NativeProviderError),
        ):
            gemini_generate_content(
                "gemini-test",
                [{"role": "user", "content": "hi"}],
                allowed_models=["gemini-test"],
                paid_approval_id="A",
                max_tokens=9000,
            )


if __name__ == "__main__":
    unittest.main()
