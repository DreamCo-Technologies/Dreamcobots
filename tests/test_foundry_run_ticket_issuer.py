"""Tests for the explicit-key Foundry run-ticket issuer."""
import importlib
import json
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption, PublicFormat

ISSUER = importlib.import_module("stages.05_model_foundry.issue_run_ticket")
VERIFIER = importlib.import_module("stages.05_model_foundry.run_ticket")


class RunTicketIssuerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text('{"datasets":[]}', encoding="utf-8")
        self.policy = self.root / "teacher-policy.json"
        self.policy.write_text(json.dumps({
            "schema": "dreamco.buddy_teacher_permissions.v1",
            "default": "DENY",
            "approved_teachers": [],
        }), encoding="utf-8")
        self.private = Ed25519PrivateKey.generate()
        self.private_path = self.root / "private.pem"
        self.private_path.write_bytes(self.private.private_bytes(
            Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()
        ))
        self.public_path = self.root / "public.pem"
        self.public_path.write_bytes(self.private.public_key().public_bytes(
            Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
        ))
        self.ticket = self.root / "ticket.json"
        self.signature = self.root / "ticket.sig"

    def tearDown(self):
        self.temp.cleanup()

    def issue(self, **overrides):
        values = {
            "commit_sha": "a" * 40,
            "model_id": "buddy-test",
            "division_id": "buddy-core",
            "backbone_id": "dreamco-test",
            "backbone_revision": "b" * 40,
            "run_mode": "tokenizer_build",
            "max_token_budget": 10000,
            "approval_reference": "approved-test-run",
            "approved_teacher_ids": [],
            "now": 1000,
        }
        values.update(overrides)
        return ISSUER.issue_ticket(
            self.manifest, self.policy, self.private_path,
            self.ticket, self.signature, **values
        )

    def test_issued_ticket_verifies_against_exact_bindings(self):
        payload = self.issue()
        result = VERIFIER.verify_run_ticket(
            self.ticket, self.signature, self.public_path,
            self.manifest, self.policy,
            expected_run_mode="tokenizer_build",
            expected_model_id="buddy-test",
            expected_division_id="buddy-core",
            expected_backbone_id="dreamco-test",
            expected_backbone_revision="b" * 40,
            expected_commit_sha="a" * 40,
            max_token_budget=10000,
            now=1001,
        )
        self.assertTrue(result["verified"])
        self.assertEqual(payload["expires_at"] - payload["issued_at"], 43200)

    def test_unapproved_teacher_cannot_be_signed(self):
        with self.assertRaises(PermissionError):
            self.issue(approved_teacher_ids=["unreviewed-teacher"])

    def test_unknown_run_mode_cannot_be_signed(self):
        with self.assertRaises(ValueError):
            self.issue(run_mode="arbitrary_mode")


if __name__ == "__main__":
    unittest.main()
