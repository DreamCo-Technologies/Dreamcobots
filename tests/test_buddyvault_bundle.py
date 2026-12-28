import io
import zipfile

import pytest

from buddy_os.data_sovereignty.buddyvault_bundle import BuddyVaultArchiveWriter, BuddyVaultBundleCodec, BuddyVaultIntegrityError


def test_buddyvault_export_verify_restore_round_trip():
    codec = BuddyVaultBundleCodec(lambda owner: b"k" * 32)
    bundle = codec.export_bundle("alice", [
        {"object_id": "photo_1", "data": b"private photo bytes",
         "metadata": {"source_app": "camera", "training_allowed": False}},
        {"object_id": "doc_2", "data": b"private document",
         "metadata": {"source_app": "drive", "training_allowed": False}},
    ])
    verified = codec.verify_bundle(bundle, expected_owner_id="alice")
    assert verified["verified"] is True
    class AtomicWriter:
        def __init__(self):
            self.items = []
            self.committed = False
        def begin(self, owner):
            self.owner = owner
        def write(self, owner, object_id, data, metadata):
            self.items.append((owner, object_id, data, metadata))
        def commit(self):
            self.committed = True
        def rollback(self):
            self.items.clear()
            self.committed = False

    writer = AtomicWriter()
    result = codec.restore_bundle(bundle, target_owner_id="alice", atomic_restore_writer=writer)
    assert result["restored"] == 2
    assert writer.committed is True
    assert writer.items[0][2] == b"private photo bytes"
    assert writer.items[1][3]["training_allowed"] is False


def test_buddyvault_rejects_cross_owner_and_tampering():
    codec = BuddyVaultBundleCodec(lambda owner: b"k" * 32)
    bundle = codec.export_bundle("alice", [
        {"object_id": "object1", "data": b"secret", "metadata": {}}
    ])
    with pytest.raises(BuddyVaultIntegrityError):
        codec.verify_bundle(bundle, expected_owner_id="bob")

    source = io.BytesIO(bundle)
    output = io.BytesIO()
    with zipfile.ZipFile(source) as incoming, zipfile.ZipFile(output, "w") as outgoing:
        for name in incoming.namelist():
            value = incoming.read(name)
            if name.startswith("objects/"):
                value = value[:-1] + bytes([value[-1] ^ 1])
            outgoing.writestr(name, value)
    with pytest.raises(BuddyVaultIntegrityError):
        codec.verify_bundle(output.getvalue(), expected_owner_id="alice")


def test_buddyvault_requires_256_bit_owner_key_and_atomic_writer():
    with pytest.raises(RuntimeError):
        BuddyVaultBundleCodec(lambda owner: b"short").export_bundle("alice", [])
    codec = BuddyVaultBundleCodec(lambda owner: b"k" * 32)
    bundle = codec.export_bundle("alice", [])
    with pytest.raises(RuntimeError):
        codec.restore_bundle(bundle, target_owner_id="alice", atomic_restore_writer=None)
    with pytest.raises(RuntimeError):
        codec.restore_bundle(bundle, target_owner_id="alice", atomic_restore_writer=lambda *args: None)


def test_provider_archive_writer_encrypts_before_canonical_vault_storage():
    stored = {}
    def canonical_writer(owner_id, source_id, relative_path, encrypted_stream, metadata):
        stored["owner_id"] = owner_id
        stored["source_id"] = source_id
        stored["relative_path"] = relative_path
        stored["ciphertext"] = encrypted_stream.read()
        stored["metadata"] = metadata

    writer = BuddyVaultArchiveWriter(
        key_provider=lambda owner: b"v" * 32,
        encrypted_vault_writer=canonical_writer,
        key_id_provider=lambda owner: "kms/data-key-version-7",
    )
    plaintext = b"provider export private content"
    import io
    writer("alice", "google_takeout", "drive/report.json", io.BytesIO(plaintext),
           {"training_allowed": True, "rights_status": "UNREVIEWED"})
    assert stored["ciphertext"] != plaintext
    assert stored["metadata"]["training_allowed"] is False
    assert stored["metadata"]["encryption"]["key_id"] == "kms/data-key-version-7"
    assert writer.decrypt_object(
        "alice", "google_takeout", "drive/report.json",
        stored["ciphertext"], stored["metadata"],
    ) == plaintext
    with pytest.raises(BuddyVaultIntegrityError):
        writer.decrypt_object(
            "bob", "google_takeout", "drive/report.json",
            stored["ciphertext"], stored["metadata"],
        )
