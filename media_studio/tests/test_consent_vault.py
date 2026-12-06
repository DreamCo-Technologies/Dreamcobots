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



    def test_embedding_bytes_are_authenticated_encrypted_at_rest(self):
        embedding = torch.tensor([0.15, 0.25, 0.35])
        identity = self.vault.enroll_self(
            "owner-1", "project-1", "Encrypted identity",
            voice_emb=embedding, explicit_consent=True,
        )
        with self.vault._connect() as db:
            row = db.execute("SELECT voice_path FROM identities WHERE identity_id=?", (identity,)).fetchone()
        stored = Path(row[0])
        self.assertTrue(stored.name.endswith(".pt.enc"))
        encrypted = stored.read_bytes()
        self.assertTrue(encrypted.startswith(self.vault._ENVELOPE_MAGIC))
        self.assertFalse(encrypted.startswith(b"PK"))
        self.assertEqual(stored.stat().st_mode & 0o777, 0o600)
        self.assertTrue(torch.equal(
            self.vault.load_verified_embeddings(identity, "project-1")["voice_emb"],
            embedding,
        ))

    def test_authenticated_encryption_rejects_ciphertext_tampering(self):
        identity = "id_test"
        encrypted = bytearray(self.vault._encrypt_tensor(
            identity, "voice", torch.tensor([0.1, 0.2]),
        ))
        encrypted[-1] ^= 0x01
        with self.assertRaises(ConsentVaultError, msg="tampered ciphertext must fail authentication"):
            self.vault._decrypt_tensor(identity, "voice", bytes(encrypted), "cpu")

    def test_legacy_plaintext_migration_is_explicit_and_idempotent(self):
        embedding = torch.tensor([0.4, 0.5, 0.6])
        identity = self.vault.enroll_self(
            "owner-1", "project-1", "Legacy identity",
            face_emb=embedding, explicit_consent=True,
        )
        with self.vault._connect() as db:
            row = db.execute("""SELECT owner_id,project_id,display_name,identity_type,status,
                face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                FROM identities WHERE identity_id=?""", (identity,)).fetchone()
        encrypted_path = Path(row[5])
        legacy_path = self.root / "embeddings" / f"{identity}_face.pt"
        torch.save(embedding, legacy_path)
        os.chmod(legacy_path, 0o600)
        fields = list(row)
        fields[5] = str(legacy_path)
        fields[7] = self.vault._file_hash(legacy_path)
        signature = self.vault._signature_fields([identity, *fields[:10]])
        with self.vault._connect() as db:
            db.execute("""UPDATE identities SET face_path=?,face_sha256=?,signature=?
                WHERE identity_id=?""", (str(legacy_path), fields[7], signature, identity))
        encrypted_path.unlink()
        with self.assertRaises(ConsentVaultError):
            self.vault.load_verified_embeddings(identity, "project-1")

        report = self.vault.migrate_legacy_plaintext_embeddings()
        self.assertEqual(report["identities_migrated"], 1)
        self.assertEqual(report["legacy_plaintext_files_remaining"], 0)
        self.assertFalse(legacy_path.exists())
        self.assertTrue(torch.equal(
            self.vault.load_verified_embeddings(identity, "project-1")["face_emb"],
            embedding,
        ))
        second = self.vault.migrate_legacy_plaintext_embeddings()
        self.assertEqual(second["identities_migrated"], 0)

    def test_database_permissions_are_restricted(self):
        self.assertEqual(self.vault.db_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.vault.vault_dir.stat().st_mode & 0o777, 0o700)


    def test_legacy_revoked_plaintext_is_migrated_without_reactivating_consent(self):
        embedding = torch.tensor([0.7, 0.8, 0.9])
        identity = self.vault.enroll_self(
            "owner-1", "project-1", "Revoked legacy identity",
            face_emb=embedding, explicit_consent=True,
        )
        with self.vault._connect() as db:
            row = db.execute("""SELECT owner_id,project_id,display_name,identity_type,status,
                face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                FROM identities WHERE identity_id=?""", (identity,)).fetchone()
        encrypted_path = Path(row[5])
        legacy_path = self.root / "embeddings" / f"{identity}_face.pt"
        torch.save(embedding, legacy_path)
        os.chmod(legacy_path, 0o600)
        fields = list(row)
        fields[5] = str(legacy_path)
        fields[7] = self.vault._file_hash(legacy_path)
        legacy_verified_signature = self.vault._signature_fields([identity, *fields[:10]])
        with self.vault._connect() as db:
            # Reproduce the old implementation: revoke status without updating HMAC.
            db.execute("""UPDATE identities SET status='revoked',face_path=?,face_sha256=?,signature=?
                WHERE identity_id=?""", (str(legacy_path), fields[7], legacy_verified_signature, identity))
        encrypted_path.unlink()

        report = self.vault.migrate_legacy_plaintext_embeddings()
        self.assertEqual(report["identities_migrated"], 1)
        self.assertEqual(report["legacy_plaintext_files_remaining"], 0)
        with self.assertRaises(PermissionError):
            self.vault.load_verified_embeddings(identity, "project-1")


if __name__ == "__main__":
    unittest.main()
