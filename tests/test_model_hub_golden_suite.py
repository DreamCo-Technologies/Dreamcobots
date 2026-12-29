from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlencode

from buddy.models.model_hub_service import (
    DownloadTokenSigner,
    ModelCatalog,
    ModelHubError,
    ModelHubWSGI,
)
from buddy.models.model_lifecycle import ModelInstaller, ModelLifecycleError


class FakeRuntime:
    def list_models(self):
        return {"models": [{"name": "dreamco-test:latest"}]}

    def chat(self, model, messages):
        return {
            "response": "local inference verified",
            "response_sha256": "d" * 64,
            "prompt_eval_count": 12,
            "eval_count": 4,
            "model": model,
        }


class ModelHubGoldenSuite(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "model.safetensors"
        self.source.write_bytes(b"FAKE-SAFETENSORS-FIXTURE-NOT-A-REAL-WEIGHT")
        self.digest = __import__("hashlib").sha256(self.source.read_bytes()).hexdigest()
        self.signer = DownloadTokenSigner(b"x" * 48)
        self.catalog = ModelCatalog(
            self.root / "catalog.sqlite3", self.root / "objects"
        )
        self.owner = {"subject": "owner-1", "organization_id": "org-1"}
        self.other = {"subject": "owner-2", "organization_id": "org-2"}

        def verify_signature(payload, key_id, signature):
            return key_id == "test-key" and signature == "valid"

        def verify_rights(manifest):
            return manifest.get("rights_report_id") == "rights-reviewed-001"

        self.signature_verifier = verify_signature
        self.rights_verifier = verify_rights

    def tearDown(self):
        self.temp.cleanup()

    def manifest(self, revision="a" * 40, visibility="user_private", data=None):
        content = data if data is not None else self.source.read_bytes()
        digest = __import__("hashlib").sha256(content).hexdigest()
        return {
            "schema": "dreamco.model_hub_manifest.v1",
            "model_id": "dreamco/test/chat-model",
            "revision": revision,
            "version": "1.0.0" if revision == "a" * 40 else "1.1.0",
            "model_format": "safetensors",
            "architecture": {
                "family": "decoder_only_transformer",
                "parameter_count": 45038208,
            },
            "license": "Apache-2.0",
            "license_url": "https://example.invalid/license",
            "rights_report_id": "rights-reviewed-001",
            "visibility": visibility,
            "artifacts": [
                {
                    "path": "weights/model.safetensors",
                    "format": "safetensors",
                    "sha256": digest,
                    "size_bytes": len(content),
                }
            ],
            "remote_code": False,
            "sbom_sha256": "c" * 64,
            "signature": {"key_id": "test-key", "value": "valid"},
            "runtime": {"ollama_model": "dreamco-test:latest"},
        }

    def register(self, manifest, principal=None, release_approved=False, source=None):
        return self.catalog.register(
            manifest,
            {"weights/model.safetensors": source or self.source},
            principal=principal or self.owner,
            signature_verifier=self.signature_verifier,
            rights_verifier=self.rights_verifier,
            publication_verifier=lambda _manifest: release_approved,
        )

    def call_wsgi(self, app, method, path, body=b"", query=""):
        result = {}

        def start_response(status, headers):
            result["status"] = status
            result["headers"] = dict(headers)

        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": query,
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body),
        }
        payload = b"".join(app(environ, start_response))
        return result, payload

    def test_private_catalog_and_signed_download_are_subject_bound(self):
        manifest = self.manifest()
        self.register(manifest)
        self.assertEqual(len(self.catalog.list_models(self.owner)), 1)
        self.assertEqual(self.catalog.list_models(self.other), [])
        grant = self.catalog.issue_download_grant(
            manifest["model_id"],
            manifest["revision"],
            self.digest,
            self.owner,
            self.signer,
        )
        path, metadata = self.catalog.resolve_download(
            grant, self.digest, self.owner, self.signer
        )
        self.assertEqual(path.read_bytes(), self.source.read_bytes())
        self.assertEqual(metadata["sha256"], self.digest)
        with self.assertRaisesRegex(ModelHubError, "subject_mismatch"):
            self.catalog.resolve_download(grant, self.digest, self.other, self.signer)

    def test_public_publication_requires_explicit_release_approval(self):
        manifest = self.manifest(visibility="public")
        with self.assertRaisesRegex(
            ModelHubError, "signed_publication_release_approval_required"
        ):
            self.register(manifest, release_approved=False)
        self.register(manifest, release_approved=True)
        self.assertEqual(len(self.catalog.list_models(self.other)), 1)

    def test_signed_download_token_expiry_and_tampering_fail_closed(self):
        manifest = self.manifest()
        self.register(manifest)
        grant = self.catalog.issue_download_grant(
            manifest["model_id"],
            manifest["revision"],
            self.digest,
            self.owner,
            self.signer,
        )
        with self.assertRaisesRegex(ModelHubError, "expired"):
            self.signer.verify(grant, now=2_000_000_000)
        with self.assertRaisesRegex(ModelHubError, "signature_invalid"):
            self.signer.verify(grant[:-1] + ("A" if grant[-1] != "A" else "B"))
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
        for last in alphabet.replace(grant[-1], ""):
            refused = self.assertRaisesRegex(ModelHubError, "signature_invalid")
            with self.subTest(last=last), refused:
                self.signer.verify(grant[:-1] + last)

    def test_manifest_artifact_hash_mismatch_is_rejected(self):
        manifest = self.manifest()
        manifest["artifacts"][0]["sha256"] = "e" * 64
        with self.assertRaisesRegex(
            ModelHubError, "artifact_source_integrity_mismatch"
        ):
            self.register(manifest)

    def test_openai_compatible_local_inference_and_backend_readiness(self):
        manifest = self.manifest(visibility="public")
        self.register(manifest, release_approved=True)
        app = ModelHubWSGI(
            self.catalog,
            self.signer,
            FakeRuntime(),
            lambda _env: self.owner,
            backend_probe=lambda: {"backends": {"ollama": {"status": "ready"}}},
        )
        ready, ready_body = self.call_wsgi(app, "GET", "/health/ready")
        self.assertEqual(ready["status"], "200 OK")
        self.assertEqual(json.loads(ready_body)["dependencies"]["runtime"], "ready")
        request = json.dumps(
            {
                "model": manifest["model_id"],
                "revision": manifest["revision"],
                "messages": [{"role": "user", "content": "hello"}],
            }
        ).encode()
        response, body = self.call_wsgi(app, "POST", "/v1/chat/completions", request)
        self.assertEqual(response["status"], "200 OK")
        payload = json.loads(body)
        self.assertEqual(
            payload["choices"][0]["message"]["content"], "local inference verified"
        )
        self.assertFalse(payload["remote_fallback"])

    def test_backend_probe_failure_keeps_readiness_blocked(self):
        app = ModelHubWSGI(
            self.catalog,
            self.signer,
            FakeRuntime(),
            lambda _env: self.owner,
            backend_probe=lambda: {"backends": {"ollama": {"status": "unavailable"}}},
        )
        response, body = self.call_wsgi(app, "GET", "/health/ready")
        self.assertEqual(response["status"], "503 Service Unavailable")
        self.assertEqual(json.loads(body)["status"], "not_ready")

    def test_model_registration_route_requires_admin_and_uses_injected_verifier(self):
        principal = {
            "subject": "owner-1",
            "organization_id": "org-1",
            "roles": ["model_registry_admin"],
        }
        calls = []
        app = ModelHubWSGI(
            self.catalog,
            self.signer,
            FakeRuntime(),
            lambda _environ: principal,
            register_model=lambda manifest, sources, owner: (
                calls.append((manifest["model_id"], sorted(sources), owner["subject"]))
                or {"status": "registered"}
            ),
        )
        request = {
            "manifest": self.manifest(),
            "artifact_sources": {
                "weights/model.safetensors": "staging/model.safetensors"
            },
        }
        result, payload = self.call_wsgi(
            app, "POST", "/v1/models/register", json.dumps(request).encode()
        )
        self.assertEqual(result["status"], "201 Created")
        self.assertEqual(json.loads(payload)["status"], "registered")
        self.assertEqual(calls[0][0], "dreamco/test/chat-model")

        denied = ModelHubWSGI(
            self.catalog,
            self.signer,
            FakeRuntime(),
            lambda _environ: {
                "subject": "owner-1",
                "organization_id": "org-1",
                "roles": [],
            },
            register_model=lambda *_: {"status": "must-not-run"},
        )
        result, payload = self.call_wsgi(
            denied, "POST", "/v1/models/register", json.dumps(request).encode()
        )
        self.assertEqual(result["status"], "403 Forbidden")
        self.assertIn("admin_role_required", json.loads(payload)["error"])

    def test_signed_artifact_download_endpoint_returns_verified_bytes(self):
        manifest = self.manifest(visibility="public")
        self.register(manifest, release_approved=True)
        grant = self.catalog.issue_download_grant(
            manifest["model_id"],
            manifest["revision"],
            self.digest,
            self.owner,
            self.signer,
        )
        app = ModelHubWSGI(
            self.catalog, self.signer, FakeRuntime(), lambda _env: self.owner
        )
        response, body = self.call_wsgi(
            app,
            "GET",
            "/v1/artifacts/" + self.digest,
            query=urlencode({"token": grant}),
        )
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(body, self.source.read_bytes())
        self.assertEqual(response["headers"]["X-Content-SHA256"], self.digest)

    def test_offline_install_upgrade_verify_and_rollback(self):
        installer = ModelInstaller(self.root / "installed")
        first = self.manifest(revision="a" * 40)
        first_result = installer.install(
            first,
            {"weights/model.safetensors": self.source},
            terms_accepted=True,
            signature_verifier=self.signature_verifier,
            rights_verifier=self.rights_verifier,
            offline=True,
        )
        self.assertEqual(first_result["status"], "INSTALLED")
        self.assertEqual(
            installer.active(
                first["model_id"],
                signature_verifier=self.signature_verifier,
                rights_verifier=self.rights_verifier,
            )["revision"],
            "a" * 40,
        )

        second_source = self.root / "model-v2.safetensors"
        second_source.write_bytes(b"FAKE-SAFETENSORS-UPGRADE-FIXTURE")
        second = self.manifest(revision="b" * 40, data=second_source.read_bytes())
        upgrade = installer.install(
            second,
            {"weights/model.safetensors": second_source},
            terms_accepted=True,
            signature_verifier=self.signature_verifier,
            rights_verifier=self.rights_verifier,
            offline=True,
        )
        self.assertEqual(upgrade["status"], "INSTALLED")
        self.assertEqual(
            installer.active(
                second["model_id"],
                signature_verifier=self.signature_verifier,
                rights_verifier=self.rights_verifier,
            )["revision"],
            "b" * 40,
        )
        self.assertEqual(
            installer.verify(second["model_id"], "b" * 40)["status"], "INSTALL_VERIFIED"
        )
        rolled = installer.rollback(
            second["model_id"],
            signature_verifier=self.signature_verifier,
            rights_verifier=self.rights_verifier,
        )
        self.assertEqual(rolled["active_revision"], "a" * 40)
        self.assertEqual(
            installer.active(
                second["model_id"],
                signature_verifier=self.signature_verifier,
                rights_verifier=self.rights_verifier,
            )["revision"],
            "a" * 40,
        )

    def test_install_requires_terms_and_valid_offline_artifacts(self):
        installer = ModelInstaller(self.root / "installed")
        manifest = self.manifest()
        with self.assertRaisesRegex(ModelLifecycleError, "terms_acceptance_required"):
            installer.install(
                manifest,
                {"weights/model.safetensors": self.source},
                terms_accepted=False,
                signature_verifier=self.signature_verifier,
                rights_verifier=self.rights_verifier,
            )


if __name__ == "__main__":
    unittest.main()
