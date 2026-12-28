from __future__ import annotations

import base64
import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import urlencode

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools import write_runtime_connection_probe as probe
from tools.runtime_device_probe_server import DeviceChallengeResponder


class RuntimeProbeWriterTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.key = Ed25519PrivateKey.generate()
        self.device = Ed25519PrivateKey.generate()
        self.registry = {
            "schema": "dreamco.runtime_probe_trusted_signers.v1",
            "signers": [
                {
                    "signer_id": "sandbox-review",
                    "approved": True,
                    "environments": ["sandbox"],
                    "connection_ids": sorted(probe.CONNECTION_IDS),
                    "public_key_ed25519": base64.b64encode(
                        self.key.public_key().public_bytes_raw()
                    ).decode(),
                }
            ],
        }
        self.config = {
            "commit_sha": "a" * 40,
            "environment": "sandbox",
            "github_login": "fixture-owner",
            "custom_app_endpoint": "https://api.example.com/health",
            "custom_app_expected_field": "status",
            "custom_app_expected_value": "ok",
            "device_endpoint": "https://device.example.com/runtime-probe",
            "device_public_key_ed25519": base64.b64encode(
                self.device.public_key().public_bytes_raw()
            ).decode(),
        }
        self.token = "synthetic" + "-not-a-real-credential"

    def request(self, endpoint, token, query):
        if token is None:
            return 401, {}
        self.assertEqual(token, self.token)
        if endpoint == probe.GITHUB_USER:
            return 200, {"login": "fixture-owner", "private": self.token}
        if endpoint == probe.GITHUB_REPO:
            return 200, {"full_name": "DreamCo-Technologies/Dreamcobots"}
        if endpoint == self.config["custom_app_endpoint"]:
            return 200, {"status": "ok", "private": self.token}
        return 200, probe.sign_device_challenge(query, self.device, self.now)

    def payload(self, connection="github"):
        return probe.perform_probe(
            connection,
            self.config,
            self.token,
            request=self.request,
            clock=lambda: self.now,
        )

    def test_real_writer_contract_mock_sandbox_all_three_and_no_secret_leakage(self):
        for connection in probe.CONNECTION_IDS:
            payload = self.payload(connection)
            signed = probe.sign_receipt(
                payload, self.key, self.registry, "sandbox-review"
            )
            probe.verify_receipt_signature(signed, self.registry, self.now)
            self.assertEqual(signed["environment"], "sandbox")
            raw = json.dumps(signed)
            self.assertNotIn(self.token, raw)
            self.assertNotIn("fixture-owner", raw)
        with self.assertRaisesRegex(probe.ProbeError, "signer_scope_denied"):
            probe.sign_receipt(
                {**self.payload(), "environment": "production"},
                self.key,
                self.registry,
                "sandbox-review",
            )

    def test_no_auth_public_health_and_wrong_github_repo_are_rejected(self):
        with self.assertRaisesRegex(
            probe.ProbeError, "endpoint_does_not_prove_authentication"
        ):
            probe.perform_probe(
                "custom_app",
                self.config,
                self.token,
                request=lambda *_: (200, {"status": "ok"}),
            )

        def bad_repo(endpoint, token, query):
            if endpoint == probe.GITHUB_REPO:
                return 200, {"full_name": "some-other/repo"}
            return self.request(endpoint, token, query)

        with self.assertRaisesRegex(probe.ProbeError, "github_repository_mismatch"):
            probe.perform_probe("github", self.config, self.token, request=bad_repo)
        with self.assertRaisesRegex(
            probe.ProbeError, "connection_or_credential_missing"
        ):
            probe.perform_probe("github", self.config, "", request=self.request)

    def test_custom_contract_and_unknown_endpoint_fail_closed(self):
        for endpoint in (
            "http://api.example.com/health",
            "https://127.0.0.1/health",
            "https://user:pass@api.example.com/health",
            "https://api.example.com/health?q=other",
            "https://api.example.com/../health",
            "https://api.example.com:444/health",
        ):
            with (
                self.subTest(endpoint_type=endpoint.split(":", 1)[0]),
                self.assertRaisesRegex(probe.ProbeError, "endpoint_not_allowed"),
            ):
                probe.validate_endpoint(endpoint)
        with self.assertRaisesRegex(
            probe.ProbeError, "custom_app_response_contract_failed"
        ):
            probe.perform_probe(
                "custom_app",
                {**self.config, "custom_app_expected_value": "different"},
                self.token,
                request=self.request,
            )

    def test_private_and_mixed_dns_denied_before_connect(self):
        def addr(value):
            return (2, 1, 6, "", (value, 443))

        for addresses in (
            ["127.0.0.1"],
            ["93.184.216.34", "169.254.169.254"],
            ["10.1.2.3"],
            ["224.0.0.1"],
        ):
            with (
                patch.object(
                    probe.socket,
                    "getaddrinfo",
                    return_value=[addr(x) for x in addresses],
                ),
                self.assertRaisesRegex(probe.ProbeError, "unsafe_or_unavailable_dns"),
            ):
                probe.public_addresses("api.example.com")
        with patch.object(
            probe.socket, "getaddrinfo", return_value=[addr("93.184.216.34")]
        ):
            self.assertEqual(
                probe.public_addresses("api.example.com"), ["93.184.216.34"]
            )

    def test_transport_denies_redirect_and_large_response(self):
        for status, headers, expected in (
            (302, {}, "redirect_denied"),
            (200, {"Content-Length": str(probe.MAX_BODY + 1)}, "response_too_large"),
        ):
            response = SimpleNamespace(
                status=status,
                getheader=lambda k, default=None, headers=headers: headers.get(
                    k, default
                ),
            )
            conn = MagicMock()
            conn.getresponse.return_value = response
            with (
                patch.object(probe, "public_addresses", return_value=["93.184.216.34"]),
                patch.object(probe, "PinnedHTTPS", return_value=conn) as pinned,
            ):
                with self.assertRaisesRegex(probe.ProbeError, expected):
                    probe.get_json("https://api.example.com/health", self.token)
                pinned.assert_called_once_with(
                    "api.example.com", "93.184.216.34", timeout=5
                )
                conn.close.assert_called_once()

    def test_device_replay_expiry_and_environment_or_commit_mismatch(self):
        device = DeviceChallengeResponder(self.device, self.token, "sandbox")
        challenge = probe.challenge(self.config["commit_sha"], "sandbox", self.now)
        target = "/runtime-probe?" + urlencode(challenge)
        self.assertEqual(device.respond("", target, self.now)[0], 401)
        status, response = device.respond(f"Bearer {self.token}", target, self.now)
        self.assertEqual(status, 200)
        probe.verify_device_challenge(
            challenge, response, self.device.public_key(), self.now
        )
        self.assertEqual(
            device.respond(f"Bearer {self.token}", target, self.now)[0], 409
        )
        for wrong in (
            {**challenge, "commit_sha": "b" * 40},
            {**challenge, "nonce": "0" * 64},
            {**challenge, "environment": "production"},
        ):
            with self.assertRaisesRegex(probe.ProbeError, "device_challenge_mismatch"):
                probe.verify_device_challenge(
                    wrong, response, self.device.public_key(), self.now
                )
        with self.assertRaisesRegex(probe.ProbeError, "device_challenge_expired"):
            probe.verify_device_challenge(
                challenge,
                response,
                self.device.public_key(),
                self.now + timedelta(seconds=61),
            )
        with self.assertRaisesRegex(probe.ProbeError, "invalid_signature"):
            probe.verify_device_challenge(
                challenge, response, Ed25519PrivateKey.generate().public_key(), self.now
            )
        wrong_env = "/runtime-probe?" + urlencode(
            {**challenge, "environment": "production"}
        )
        self.assertEqual(
            device.respond(f"Bearer {self.token}", wrong_env, self.now)[0], 400
        )

    def test_signed_receipt_tampering_expiry_and_unknown_signer(self):
        signed = probe.sign_receipt(
            self.payload(), self.key, self.registry, "sandbox-review"
        )
        with self.assertRaisesRegex(probe.ProbeError, "invalid_signature"):
            probe.verify_receipt_signature(
                {**signed, "commit_sha": "b" * 40}, self.registry, self.now
            )
        with self.assertRaisesRegex(probe.ProbeError, "untrusted_signer"):
            probe.verify_receipt_signature(
                signed, {**self.registry, "signers": []}, self.now
            )
        with self.assertRaisesRegex(probe.ProbeError, "receipt_expired"):
            probe.verify_receipt_signature(
                signed, self.registry, self.now + timedelta(days=8)
            )

    def test_persist_local_signed_sandbox_candidate_and_replay_denied(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "config").mkdir()
            manifest = root / probe.MANIFEST
            manifest.write_text(
                json.dumps(
                    {"schema": "dreamco.runtime_connection_evidence.v1", "evidence": []}
                )
            )
            signed = probe.sign_receipt(
                self.payload(), self.key, self.registry, "sandbox-review"
            )
            path = probe.persist_receipt(root, signed, self.registry)
            self.assertTrue((root / path).is_file())
            row = json.loads(manifest.read_text())["evidence"][0]
            self.assertEqual(row["status"], "sandbox_verified")
            self.assertNotIn(self.token, (root / path).read_text())
            with self.assertRaises(FileExistsError):
                probe.persist_receipt(root, signed, self.registry)
            self.assertEqual(len(json.loads(manifest.read_text())["evidence"]), 1)


if __name__ == "__main__":
    unittest.main()
