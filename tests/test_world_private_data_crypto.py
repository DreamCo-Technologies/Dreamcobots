import base64
import json

import pytest

from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub
from buddy.world.private_data_crypto import AeadPrivateDataCodec, PrivateDataCryptoError


OLD_KEY = b"0123456789abcdef0123456789abcdef"
NEW_KEY = b"abcdef0123456789abcdef0123456789"

LOCATION_CONTEXT = {
    "record_type": "location",
    "tenant_id": "tenant-a",
    "circle_id": "circle-a",
    "member_id": "member-a",
}
ITINERARY_CONTEXT = {
    "record_type": "itinerary",
    "tenant_id": "tenant-a",
    "user_id": "user-a",
    "trip_id": "trip-a",
}

LOCATION_CONTEXT = {
    "record_type": "location",
    "tenant_id": "tenant-1",
    "circle_id": "circle-1",
    "member_id": "member-1",
}
ITINERARY_CONTEXT = {
    "record_type": "itinerary",
    "tenant_id": "tenant-1",
    "user_id": "owner-1",
    "trip_id": "trip-1",
}


def test_aes_gcm_round_trip_hides_private_payload():
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    payload = {"lat": 42.6828, "lon": -89.0187, "city": "Janesville", "sos_active": False}
    envelope = codec.seal(payload, LOCATION_CONTEXT)
    assert envelope.startswith("enc:v1:key-2026:")
    assert "Janesville" not in envelope
    assert "42.6828" not in envelope
    assert codec.open(envelope, LOCATION_CONTEXT) == payload


def test_aes_gcm_binds_ciphertext_to_tenant_and_record_identity():
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    envelope = codec.seal({"lat": 42.0, "lon": -89.0}, LOCATION_CONTEXT)
    wrong_member = {**LOCATION_CONTEXT, "member_id": "member-2"}
    wrong_tenant = {**LOCATION_CONTEXT, "tenant_id": "tenant-2"}
    wrong_record_type = {
        "record_type": "geofence",
        "tenant_id": "tenant-1",
        "circle_id": "circle-1",
        "fence_id": "fence-1",
    }
    for context in (wrong_member, wrong_tenant, wrong_record_type):
        with pytest.raises(PrivateDataCryptoError, match="authentication or decryption failed"):
            codec.open(envelope, context)


def test_aes_gcm_rejects_missing_or_malformed_record_context():
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    with pytest.raises(PrivateDataCryptoError, match="record context is required|invalid shape"):
        codec.seal({"lat": 42.0, "lon": -89.0}, {})
    with pytest.raises(PrivateDataCryptoError, match="invalid identity"):
        codec.seal(
            {"lat": 42.0, "lon": -89.0},
            {**LOCATION_CONTEXT, "member_id": ""},
        )


def test_aes_gcm_rejects_tampering_and_unknown_key_ids():
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    envelope = codec.seal({"destination": "Madison"}, ITINERARY_CONTEXT)
    prefix, encoded = envelope.rsplit(":", 1)
    replacement = "A" if encoded[4] != "A" else "B"
    tampered = prefix + ":" + encoded[:4] + replacement + encoded[5:]
    with pytest.raises(PrivateDataCryptoError, match="authentication or decryption failed"):
        codec.open(tampered, ITINERARY_CONTEXT)

    unknown_key = envelope.replace(":key-2026:", ":key-unknown:", 1)
    with pytest.raises(PrivateDataCryptoError, match="unavailable key ID"):
        codec.open(unknown_key, ITINERARY_CONTEXT)


def test_key_rotation_keeps_old_key_for_decryption_and_uses_new_key_for_writes():
    old_codec = AeadPrivateDataCodec({"key-old": OLD_KEY}, "key-old")
    old_envelope = old_codec.seal({"trip": "legacy"}, ITINERARY_CONTEXT)
    rotated = AeadPrivateDataCodec(
        {"key-old": OLD_KEY, "key-new": NEW_KEY},
        "key-new",
    )
    assert rotated.open(old_envelope, ITINERARY_CONTEXT) == {"trip": "legacy"}
    new_envelope = rotated.seal({"trip": "current"}, ITINERARY_CONTEXT)
    assert new_envelope.startswith("enc:v1:key-new:")
    assert rotated.open(new_envelope, ITINERARY_CONTEXT) == {"trip": "current"}


def test_environment_keyring_loads_and_rejects_missing_or_invalid_keys(monkeypatch):
    monkeypatch.setenv(
        "BUDDY_WORLD_PRIVATE_DATA_KEYS",
        json.dumps({"key-2026": base64.b64encode(OLD_KEY).decode("ascii")}),
    )
    monkeypatch.setenv("BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID", "key-2026")
    codec = AeadPrivateDataCodec.from_environment()
    assert codec.open(codec.seal({"ok": True}, LOCATION_CONTEXT), LOCATION_CONTEXT) == {"ok": True}

    monkeypatch.delenv("BUDDY_WORLD_PRIVATE_DATA_KEYS")
    with pytest.raises(PrivateDataCryptoError, match="are required"):
        AeadPrivateDataCodec.from_environment()

    monkeypatch.setenv("BUDDY_WORLD_PRIVATE_DATA_KEYS", '{"key-2026":"not-base64!"}')
    with pytest.raises(PrivateDataCryptoError, match="valid base64"):
        AeadPrivateDataCodec.from_environment()


def test_aes_gcm_authenticates_tenant_and_record_context():
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    envelope = codec.seal({"lat": 42.0, "lon": -89.0}, LOCATION_CONTEXT)
    other_owner = {**LOCATION_CONTEXT, "tenant_id": "tenant-b"}
    with pytest.raises(PrivateDataCryptoError, match="authentication or decryption failed"):
        codec.open(envelope, other_owner)
    with pytest.raises(PrivateDataCryptoError, match="context has an invalid shape"):
        codec.open(envelope, {"tenant_id": "tenant-a"})


def test_aes_gcm_bounds_plaintext_and_keyring_size(monkeypatch):
    codec = AeadPrivateDataCodec({"key-2026": OLD_KEY}, "key-2026")
    with pytest.raises(PrivateDataCryptoError, match="12 KiB"):
        codec.seal({"payload": "x" * 12_100}, LOCATION_CONTEXT)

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
        codec.seal({"value": float("nan")}, LOCATION_CONTEXT)



def test_hub_from_environment_uses_aes_gcm_private_data_codec(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "BUDDY_WORLD_PRIVATE_DATA_KEYS",
        json.dumps({"key-2026": base64.b64encode(OLD_KEY).decode("ascii")}),
    )
    monkeypatch.setenv("BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID", "key-2026")
    hub = BuddyGlobalIntelligenceHub.from_environment(tmp_path / "hub.sqlite3")
    context = ITINERARY_CONTEXT
    envelope = hub._seal_private_data({"secret": "not-plaintext"}, context)
    assert envelope.startswith("enc:v1:key-2026:")
    assert hub._open_private_data(envelope, context) == {"secret": "not-plaintext"}
