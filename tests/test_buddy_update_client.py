from __future__ import annotations

import base64
import hashlib
import io
import json
import stat
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from buddy.updates import (
    TrustStore,
    UpdateClient,
    UpdateRejected,
    canonical_manifest_bytes,
    canonical_trust_bytes,
)
from buddy.updates.client import version_key

NOW = datetime(2026, 12, 31, tzinfo=timezone.utc)


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def key_record(key, key_id="release-1", *, revoked=False, days=365):
    return {
        "key_id": key_id,
        "public_key": b64(key.public_key().public_bytes_raw()),
        "not_before": (NOW - timedelta(days=30)).isoformat(),
        "expires_at": (NOW + timedelta(days=days)).isoformat(),
        "revoked": revoked,
    }


def archive(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as handle:
        for name, text in files.items():
            handle.writestr(name, text)
    return buffer.getvalue()


class World:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp, self.key = tmp_path, Ed25519PrivateKey.generate()
        self.trust = TrustStore(tmp_path / "trust.json")
        self.trust.pin_initial([key_record(self.key)])
        self.healthy = True
        self.client = UpdateClient(
            tmp_path / "home",
            self.trust,
            component="buddy_core",
            platform="linux-x64",
            baseline_version="1.0.0",
            smoke_test=lambda p: self.healthy and (p / "app.txt").is_file(),
        )

    def release(self, version="1.1.0", data: bytes | None = None, key=None, **changes):
        data = archive({"app.txt": version}) if data is None else data
        bundle = self.tmp / f"{version}.zip"
        bundle.write_bytes(data)
        manifest = {
            "schema": "dreamco.buddy_update_manifest.v1",
            "release_id": f"rel-{version}",
            "component": "buddy_core",
            "version": version,
            "channel": "stable",
            "platform": "linux-x64",
            "created_at": (NOW - timedelta(days=1)).isoformat(),
            "expires_at": (NOW + timedelta(days=7)).isoformat(),
            "minimum_supported_version": "1.0.0",
            "package": {
                "uri": "https://updates.example/p.zip",
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "media_type": "application/zip",
            },
            "signature": {"algorithm": "Ed25519", "key_id": "release-1"},
        }
        manifest.update(changes)
        signed = (key or self.key).sign(canonical_manifest_bytes(manifest))
        manifest["signature"]["value"] = b64(signed)
        return manifest, bundle

    def refused(self, manifest, bundle, **options) -> str:
        with pytest.raises(UpdateRejected) as caught:
            self.client.install(manifest, bundle=bundle, now=NOW, **options)
        return caught.value.code


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def test_signed_bundle_installs_offline_and_can_be_rolled_back(world):
    for version in ("1.1.0", "1.2.0"):
        manifest, bundle = world.release(version)
        assert world.client.install(manifest, bundle=bundle, now=NOW) == version
        assert (world.client.active_path() / "app.txt").read_text() == version
    assert world.client.rollback() == "1.1.0"
    assert (world.client.active_path() / "app.txt").read_text() == "1.1.0"


def test_unpinned_device_refuses_every_update(world, tmp_path):
    world.client.trust = TrustStore(tmp_path / "none.json")
    assert world.refused(*world.release()) == "UNKNOWN_KEY"


def test_wrong_key_and_edited_manifest_are_refused(world):
    assert (
        world.refused(*world.release(key=Ed25519PrivateKey.generate()))
        == "BAD_SIGNATURE"
    )
    manifest, bundle = world.release()
    manifest["package"]["uri"] = "https://attacker.example/p.zip"
    assert world.refused(manifest, bundle) == "BAD_SIGNATURE"


def test_unverified_manifest_is_never_downloaded(world):
    manifest, _ = world.release(key=Ed25519PrivateKey.generate())
    calls = []
    with pytest.raises(UpdateRejected):
        world.client.install(manifest, fetch=lambda *a: calls.append(a), now=NOW)
    assert calls == []


def test_tampered_package_is_refused(world):
    manifest, bundle = world.release()
    data = bytearray(bundle.read_bytes())
    data[-1] ^= 1
    bundle.write_bytes(data)
    assert world.refused(manifest, bundle) == "PACKAGE_HASH"
    assert world.client.active_path() is None


@pytest.mark.parametrize(
    ("version", "changes", "code"),
    [
        ("0.9.0", {}, "DOWNGRADE"),
        ("1.0.0", {}, "DOWNGRADE"),
        ("1.1.0", {"platform": "windows-x64"}, "WRONG_TARGET"),
        ("1.1.0", {"component": "models"}, "WRONG_TARGET"),
        ("1.1.0", {"channel": "beta"}, "WRONG_CHANNEL"),
        ("1.1.0", {"minimum_supported_version": "1.0.5"}, "INCOMPATIBLE"),
        ("1.1.0", {"expires_at": NOW.isoformat()}, "STALE_MANIFEST"),
        ("1.1.0", {"unexpected": True}, "INVALID_MANIFEST"),
        (
            "1.1.0",
            {
                "migration": {
                    "required": True,
                    "reversible": False,
                    "minimum_data_schema": "1",
                }
            },
            "UNRECOVERABLE_MIGRATION",
        ),
    ],
)
def test_signed_but_unsuitable_updates_are_refused(world, version, changes, code):
    assert world.refused(*world.release(version, **changes)) == code


def test_major_update_needs_confirmation(world):
    manifest, bundle = world.release("2.0.0")
    assert world.refused(manifest, bundle) == "CONFIRMATION_REQUIRED"
    assert (
        world.client.install(manifest, bundle=bundle, now=NOW, confirm_major=True)
        == "2.0.0"
    )


def test_failed_health_check_restores_previous_release(world):
    manifest, bundle = world.release("1.1.0")
    world.client.install(manifest, bundle=bundle, now=NOW)
    world.healthy = False
    assert world.refused(*world.release("1.2.0")) == "HEALTH_CHECK_FAILED"
    assert world.client.installed_version() == "1.1.0"


def test_interrupted_activation_is_undone_at_startup(world):
    manifest, bundle = world.release()

    def power_loss(_path):
        raise KeyboardInterrupt

    world.client.smoke_test = power_loss
    with pytest.raises(KeyboardInterrupt):
        world.client.install(manifest, bundle=bundle, now=NOW)
    assert world.refused(manifest, bundle) == "RECOVERY_REQUIRED"
    assert world.client.recover() is True
    assert world.client.installed_version() == "1.0.0"
    assert world.client.recover() is False


def test_damaged_previous_release_is_not_restored(world):
    for version in ("1.1.0", "1.2.0"):
        manifest, bundle = world.release(version)
        world.client.install(manifest, bundle=bundle, now=NOW)
    folder = world.client.state()["previous"]["folder"]
    (world.client.home / "releases" / folder / "app.txt").write_text("changed")
    with pytest.raises(UpdateRejected) as caught:
        world.client.rollback()
    assert caught.value.code == "ROLLBACK_UNHEALTHY"
    assert world.client.installed_version() == "1.2.0"


def test_second_update_cannot_run_at_the_same_time(world):
    manifest, bundle = world.release()
    with world.client._lock():
        assert world.refused(manifest, bundle) == "UPDATE_IN_PROGRESS"


@pytest.mark.parametrize("name", ["../x", "/x", "a/../../x", "C:x", "a\\b", "nul.txt"])
def test_unsafe_paths_are_refused(world, name):
    assert world.refused(*world.release(data=archive({name: "x"}))) == "UNSAFE_PACKAGE"


def test_symlinks_are_refused(world):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as handle:
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        handle.writestr(link, "/etc")
    assert world.refused(*world.release(data=buffer.getvalue())) == "UNSAFE_PACKAGE"


def rotation(signer, sequence, keys, key_id="release-1"):
    document = {
        "schema": "dreamco.buddy_update_trust.v1",
        "sequence": sequence,
        "keys": keys,
        "signature": {"algorithm": "Ed25519", "key_id": key_id},
    }
    document["signature"]["value"] = b64(signer.sign(canonical_trust_bytes(document)))
    return document


def test_rotation_revokes_the_old_key_for_good(world):
    new = Ed25519PrivateKey.generate()
    revoked = key_record(world.key, revoked=True)
    first = rotation(world.key, 2, [revoked, key_record(new, "release-2")])
    world.trust.rotate(first, now=NOW)
    assert world.refused(*world.release()) == "REVOKED_KEY"
    for document, code in (
        (first, "REVOKED_KEY"),
        (rotation(new, 2, first["keys"], "release-2"), "STALE_TRUST"),
        (
            rotation(new, 3, [key_record(new, "release-2")], "release-2"),
            "INVALID_TRUST",
        ),
    ):
        with pytest.raises(UpdateRejected) as caught:
            world.trust.rotate(document, now=NOW)
        assert caught.value.code == code


def test_rotation_by_an_outsider_or_to_no_usable_key_is_refused(world):
    outsider = Ed25519PrivateKey.generate()
    for document, code in (
        (rotation(outsider, 2, [key_record(outsider)]), "BAD_SIGNATURE"),
        (
            rotation(world.key, 2, [key_record(world.key, revoked=True)]),
            "NO_TRUSTED_KEY",
        ),
    ):
        with pytest.raises(UpdateRejected) as caught:
            world.trust.rotate(document, now=NOW)
        assert caught.value.code == code


def test_expired_key_is_refused(world, tmp_path):
    trust = TrustStore(tmp_path / "old.json")
    trust.pin_initial([key_record(world.key, days=-1)])
    world.client.trust = trust
    assert world.refused(*world.release()) == "EXPIRED_KEY"


def test_semantic_version_order():
    order = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0",
        "1.0.1",
    ]
    shuffled = [order[i] for i in (4, 1, 5, 0, 3, 2)]
    assert sorted(shuffled, key=version_key) == order


def test_history_is_readable_json(world):
    manifest, bundle = world.release()
    world.client.install(manifest, bundle=bundle, now=NOW)
    state = json.loads((world.client.home / "state.json").read_text())
    assert [e["event"] for e in state["history"]] == ["activated", "installed"]
