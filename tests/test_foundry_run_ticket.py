"""Security tests for fail-closed Foundry run tickets."""
import base64
import json
import tempfile
import time
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption, PublicFormat

import importlib\nRUN_TICKET = importlib.import_module("stages.05_model_foundry.run_ticket")\ncanonical_json = RUN_TICKET.canonical_json\nverify_run_ticket = RUN_TICKET.verify_run_ticket


class RunTicketTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text('{"datasets": []}', encoding="utf-8")
        self.policy = self.root / "teacher-policy.json"
        self.policy.write_text(json.dumps({
            "schema": "dreamco.buddy_teacher_permissions.v1",
            "default": "DENY",
            "approved_teachers": [],
            "blocked_teachers": ["*"],
        }), encoding="utf-8")
        self.private = Ed25519PrivateKey.generate()
        self.public = self.root / "public.pem"
        self.public.write_bytes(self.private.public_key().public_bytes(
            Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
        ))
        self.ticket = self.root / "ticket.json"
        self.signature = self.root / "ticket.sig"
        now = int(time.time())
        self.payload = {
            "schema": "dreamco.foundry.run_ticket.v1",
            "issued_at": now,
            "expires_at": now + 3600,
            "git_commit_sha": "a" * 40,
            "manifest_sha256": __import__("hashlib").sha256(self.manifest.read_bytes()).hexdigest(),
            "teacher_policy_sha256": __import__("hashlib").sha256(self.policy.read_bytes()).hexdigest(),
            "target_model_id": "buddy-test-model",
            "division_id": "buddy-core",
            "backbone_id": "dreamco-test-backbone",
            "backbone_revision": "b" * 40,
            "run_mode": "tokenizer_build",
            "max_token_budget": 10000,
            "approved_teacher_ids": [],
            "approval_reference": "owner-approved-test-run",
        }
        self.write_ticket()

    def tearDown(self):
        self.temp.cleanup()

    def write_ticket(self):
        self.ticket.write_text(json.dumps(self.payload), encoding="utf-8")
        self.signature.write_text(
            base64.b64encode(self.private.sign(canonical_json(self.payload))).decode("ascii"),
            encoding="ascii",
        )

    def verify(self, **kwargs):
        return verify_run_ticket(
            self.ticket, self.signature, self.public, self.manifest, self.policy,
            expected_run_mode="tokenizer_build", now=self.payload["issued_at"] + 1,
            **kwargs,
        )

    def test_valid_ticket_is_verified(self):
        result = self.verify(
            expected_model_id="buddy-test-model",
            expected_division_id="buddy-core",
            expected_backbone_id="dreamco-test-backbone",
            expected_backbone_revision="b" * 40,
            expected_commit_sha="a" * 40,
            max_token_budget=10000,
        )
        self.assertTrue(result["verified"])

    def test_wrong_mode_fails_closed(self):
        with self.assertRaises(PermissionError):
            verify_run_ticket(
                self.ticket, self.signature, self.public, self.manifest, self.policy,
                expected_run_mode="weight_training", now=self.payload["issued_at"] + 1,
            )

    def test_expired_ticket_fails_closed(self):
        with self.assertRaises(PermissionError):
            verify_run_ticket(
                self.ticket, self.signature, self.public, self.manifest, self.policy,
                expected_run_mode="tokenizer_build", now=self.payload["expires_at"],
            )

    def test_manifest_tampering_fails_closed(self):
        self.manifest.write_text('{"datasets": ["changed"]}', encoding="utf-8")
        with self.assertRaises(PermissionError):
            self.verify()

    def test_unapproved_teacher_fails_closed(self):
        self.payload["approved_teacher_ids"] = ["unapproved-model"]
        self.write_ticket()
        with self.assertRaises(PermissionError):
            self.verify()

    def test_ticket_signature_tampering_fails_closed(self):
        self.signature.write_text(base64.b64encode(b"x" * 64).decode("ascii"), encoding="ascii")
        with self.assertRaises(Exception):
            self.verify()

    def test_budget_cannot_exceed_caller_limit(self):
        with self.assertRaises(PermissionError):
            self.verify(max_token_budget=9999)


if __name__ == "__main__":
    unittest.main()
