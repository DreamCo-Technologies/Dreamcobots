from __future__ import annotations

import pytest
import torch

from media_studio.core.consent_vault import ConsentVault, ConsentVaultError


@pytest.fixture
def vault(tmp_path, monkeypatch):
    monkeypatch.setenv("DREAMCO_VAULT_KEY", "vault-test-key-" + "v" * 64)
    return ConsentVault(
        db_path=str(tmp_path / "consent.db"),
        vault_dir=str(tmp_path / "embeddings"),
    )


def _identity(vault, owner="owner-1", project="tenant-a:project-1"):
    return vault.enroll_self(
        owner_id=owner,
        project_id=project,
        display_name="Consent Owner",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )


def test_consent_vault_revocation_updates_record_signature_and_chain(vault):
    identity = _identity(vault)
    vault.revoke(identity, actor_user_id="owner-1", project_id="tenant-a:project-1")
    assert vault.verify_audit_chain() is True
    with pytest.raises(PermissionError):
        vault.load_verified_embeddings(identity, "tenant-a:project-1")


def test_consent_vault_rejects_cross_project_revocation(vault):
    identity = _identity(vault)
    with pytest.raises(PermissionError):
        vault.revoke(identity, actor_user_id="owner-1", project_id="tenant-b:project-1")
    assert vault.load_verified_embeddings(identity, "tenant-a:project-1")[
        "voice_emb"
    ].shape == (1, 8)
    assert vault.verify_audit_chain() is True


def test_consent_vault_detects_identity_record_tampering(vault):
    identity = _identity(vault)
    with vault._connect() as db:
        db.execute(
            "UPDATE identities SET owner_id='attacker' WHERE identity_id=?", (identity,)
        )
    assert vault.verify_audit_chain() is False
    with pytest.raises(ConsentVaultError, match="signature mismatch"):
        vault.revoke(
            identity, actor_user_id="attacker", project_id="tenant-a:project-1"
        )


def test_consent_vault_audit_events_are_append_only_and_tamper_evident(vault):
    vault.create_friend_invite("owner-1", "tenant-a:project-1")
    assert vault.verify_audit_chain() is True
    with vault._connect() as db:
        with pytest.raises(Exception, match="audit_events_are_append_only"):
            db.execute("UPDATE audit_events SET event_type='forged' WHERE sequence=1")
        db.execute("DROP TRIGGER audit_events_no_update")
        db.execute("UPDATE audit_events SET event_type='forged' WHERE sequence=1")
    assert vault.verify_audit_chain() is False


def test_consent_vault_invite_signature_covers_expiration(vault):
    vault.create_friend_invite("owner-1", "tenant-a:project-1")
    with vault._connect() as db:
        db.execute("UPDATE invites SET expires_at=expires_at+86400")
    assert vault.verify_audit_chain() is False


def test_consent_vault_rolls_back_failed_friend_enrollment(vault):
    invite = vault.create_friend_invite("owner-1", "tenant-a:project-1")
    with pytest.raises(ValueError, match="at least one embedding"):
        vault.redeem_friend_invite(invite, "friend-1", "Friend", explicit_consent=True)
    assert vault.verify_audit_chain() is True
    identity = vault.redeem_friend_invite(
        invite,
        "friend-1",
        "Friend",
        voice_emb=torch.ones(1, 8),
        explicit_consent=True,
    )
    assert identity.startswith("id_")
    assert vault.verify_audit_chain() is True


def _rewrite_with_previous_signature(vault, identity):
    columns = (
        "identity_id,owner_id,project_id,display_name,identity_type,status,"
        "face_path,voice_path,face_sha256,voice_sha256,created_at"
    )
    with vault._connect() as db:
        row = db.execute(
            f"SELECT {columns} FROM identities WHERE identity_id=?", (identity,)
        ).fetchone()
        db.execute(
            "UPDATE identities SET signature=? WHERE identity_id=?",
            (vault._signature_fields(row), identity),
        )


def test_consent_vault_still_loads_and_revokes_records_signed_before_the_upgrade(vault):
    identity = _identity(vault)
    _rewrite_with_previous_signature(vault, identity)
    assert vault.load_verified_embeddings(identity, "tenant-a:project-1")[
        "voice_emb"
    ].shape == (1, 8)
    vault.revoke(identity, actor_user_id="owner-1")
    assert vault.verify_audit_chain() is True


def test_consent_vault_rejects_ambiguous_previous_signature(vault):
    identity = _identity(vault, owner="owner|1")
    _rewrite_with_previous_signature(vault, identity)
    with pytest.raises(ConsentVaultError, match="signature mismatch"):
        vault.load_verified_embeddings(identity, "tenant-a:project-1")


def test_consent_vault_keeps_embeddings_encrypted_at_rest(vault):
    _identity(vault)
    files = list(vault.vault_dir.iterdir())
    assert [path.suffixes for path in files] == [[".pt", ".enc"]]
    assert files[0].read_bytes().startswith(b"DCV1")
