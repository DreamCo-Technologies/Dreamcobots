import base64
import json

import pytest

from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub
from buddy.world.private_data_crypto import AeadPrivateDataCodec, PrivateDataCryptoError


OLD_KEY = b"0123456789abcdef0123456789abcdef"
NEW_KEY = b"abcdef0123456789abcdef0123456789"


def test_aes_gcm_round_trip_hides_private_payload():
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    payload = {"lat": 42.6828, "lon": -89.0187, "city": "Janesville", "sos_active": False}
    envelope = codec.seal(payload)
    assert envelope.startswith("enc:v1:key-2026:")
    assert "Janesville" not in envelope
    assert "42.6828" not in envelope
    assert codec.open(envelope) == payload


def test_aes_gcm_rejects_tampering_and_unknown_key_ids():
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    envelope = codec.seal({"destination": "Madison"})
    prefix, encoded = envelope.rsplit(":", 1)
    replacement = "A" if encoded[4] != "A" else "B"
    tampered = prefix + ":" + encoded[:4] + replacement + encoded[5:]
    with pytest.raises(PrivateDataCryptoError, match="authentication or decryption failed"):
        codec.open(tampered)

    unknown_key = envelope.replace(":key-2026:", ":key-unknown:", 1)
    with pytest.raises(PrivateDataCryptoError, match="unavailable key ID"):
        codec.open(unknown_key)


def test_key_rotation_keeps_old_key_for_decryption_and_uses_new_key_for_writes():
    old_codec = AeadPrivateDataCodec({"key-old": OLD_KEY}, "key-old")
    old_envelope = old_codec.seal({"trip": "legacy"})
    rotated = AeadPrivateDataCodec(
        {"key-old": OLD_KEY, "key-new": NEW_KEY},
        "key-new",
    )
    assert rotated.open(old_envelope) == {"trip": "legacy"}
    new_envelope = rotated.seal({"trip": "current"})
    assert new_envelope.startswith("enc:v1:key-new:")
    assert rotated.open(new_envelope) == {"trip": "current"}


def test_environment_keyring_loads_and_rejects_missing_or_invalid_keys(monkeypatch):
    monkeypatch.setenv(
        "BUDDY_WORLD_PRIVATE_DATA_KEYS",
        json.dumps({"key-2026": base64.b64encode(OLD_KEY).decode("ascii")}),
    )
    monkeypatch.setenv("BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID", "key-2026")
    codec = AeadPrivateDataCodec.from_environment()
    assert codec.open(codec.seal({"ok": True})) == {"ok": True}

    monkeypatch.delenv("BUDDY_WORLD_PRIVATE_DATA_KEYS")
    with pytest.raises(PrivateDataCryptoError, match="are required"):
        AeadPrivateDataCodec.from_environment()

    monkeypatch.setenv("BUDDY_WORLD_PRIVATE_DATA_KEYS", '{"key-2026":"not-base64!"}')
    with pytest.raises(PrivateDataCryptoError, match="valid base64"):
        AeadPrivateDataCodec.from_environment()


def test_aes_gcm_bounds_plaintext_and_keyring_size(monkeypatch):
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    with pytest.raises(PrivateDataCryptoError, match="12 KiB"):
        codec.seal({"payload": "x" * 12_100})

    encoded_key = base64.b64encode(OLD_KEY).decode("ascii")
    monkeypatch.setenv(
        "BUDDY_WORLD_PRIVATE_DATA_KEYS",
        json.dumps({f"key-{index}": encoded_key for index in range(9)}),
    )
    monkeypatch.setenv("BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID", "key-0")
    with pytest.raises(PrivateDataCryptoError, match="between one and eight"):
        AeadPrivateDataCodec.from_environment()


def test_aes_gcm_rejects_non_json_and_wrong_key_lengths():
    with pytest.raises(PrivateDataCryptoError, match="exactly 32 bytes"):
        AeadPrivateDataCodec({"short": b"short"}, "short")
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    with pytest.raises(PrivateDataCryptoError, match="finite JSON-compatible"):
        codec.seal({"value": float("nan")})



def test_hub_from_environment_uses_aes_gcm_private_data_codec(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "BUDDY_WORLD_PRIVATE_DATA_KEYS",
        json.dumps({"key-2026": base64.b64encode(OLD_KEY).decode("ascii")}),
    )
    monkeypatch.setenv("BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID", "key-2026")
    hub = BuddyGlobalIntelligenceHub.from_environment(tmp_path / "hub.sqlite3")
    envelope = hub._seal_private_data({"secret": "not-plaintext"})
    assert envelope.startswith("enc:v1:key-2026:")
    assert hub._open_private_data(envelope) == {"secret": "not-plaintext"}
