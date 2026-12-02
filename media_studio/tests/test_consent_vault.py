from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch

from core.consent_vault import ConsentVault, ConsentVaultError


class ConsentVaultContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = patch.dict(os.environ, {"DREAMCO_VAULT_KEY": "local-test-key-" * 4})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.vault = ConsentVault(str(self.root / "vault.db"), str(self.root / "embeddings"))

    def test_key_is_required_and_no_fallback_is_created(self):
        with patch.dict(os.environ, {"DREAMCO_VAULT_KEY": ""}):
            with self.assertRaises(ConsentVaultError):
                ConsentVault(str(self.root / "missing-key.db"), str(self.root / "missing-key-vault"))

    def test_self_enrollment_requires_explicit_consent(self):
        with self.assertRaises(PermissionError):
            self.vault.enroll_self(
                "owner-1", "project-1", "Test identity",
                face_emb=torch.tensor([0.1, 0.2]), explicit_consent=False,
            )

    def test_self_enrollment_round_trip_and_owner_revocation(self):
        embedding = torch.tensor([0.1, 0.2, 0.3])
        identity = self.vault.enroll_self(
            "owner-1", "project-1", "Test identity",
            face_emb=embedding, explicit_consent=True,
        )
        loaded = self.vault.load_verified_embeddings(identity, "project-1")
        self.assertTrue(torch.equal(loaded["face_emb"], embedding))
        with self.assertRaises(PermissionError):
            self.vault.revoke(identity, "different-user")
        self.vault.revoke(identity, "owner-1")
        with self.assertRaises(PermissionError):
            self.vault.load_verified_embeddings(identity, "project-1")

    def test_friend_invite_is_explicit_and_single_use(self):
        token = self.vault.create_friend_invite("owner-1", "project-2", ttl_hours=1)
        embedding = torch.tensor([0.4, 0.5])
        with self.assertRaises(PermissionError):
            self.vault.redeem_friend_invite(
                token, "friend-1", "Friend", voice_emb=embedding, explicit_consent=False,
            )
        identity = self.vault.redeem_friend_invite(
            token, "friend-1", "Friend", voice_emb=embedding, explicit_consent=True,
        )
        self.assertTrue(torch.equal(
            self.vault.load_verified_embeddings(identity, "project-2")["voice_emb"],
            embedding,
        ))
        with self.assertRaises(PermissionError):
            self.vault.redeem_friend_invite(
                token, "friend-1", "Friend", voice_emb=embedding, explicit_consent=True,
            )

    def test_embedding_tampering_is_detected(self):
        identity = self.vault.enroll_self(
            "owner-1", "project-1", "Tamper test",
            face_emb=torch.tensor([0.1, 0.2]), explicit_consent=True,
        )
        with self.vault._connect() as db:
            row = db.execute("SELECT face_path FROM identities WHERE identity_id=?", (identity,)).fetchone()
        Path(row[0]).write_bytes(b"tampered")
        with self.assertRaises(ConsentVaultError):
            self.vault.load_verified_embeddings(identity, "project-1")


if __name__ == "__main__":
    unittest.main()
