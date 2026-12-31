"""Verify, stage, activate and roll back signed Buddy update bundles.

Implements ``config/buddy-update-policy.v1.json``. The host supplies the pinned
public keys, the package transport and the smoke test. Nothing is trusted by
default: without a pinned key every update is refused.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_SCHEMA = ROOT / "schemas" / "buddy-update-manifest.schema.json"
TRUST_SCHEMA = "dreamco.buddy_update_trust.v1"
MAX_FILES = 20_000
MAX_UNPACKED_BYTES = 4 * 1024**3
_KEY_ID = re.compile(r"[a-zA-Z0-9._-]{3,80}")
_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?")
_WINDOWS_RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?")


class UpdateRejected(RuntimeError):
    """An update was refused. ``code`` is stable and safe to show or log."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def canonical_manifest_bytes(manifest: dict[str, Any]) -> bytes:
    """Bytes a release signer signs: everything except the signature value."""
    signature = {k: v for k, v in manifest["signature"].items() if k != "value"}
    return _canonical({**manifest, "signature": signature})


def canonical_trust_bytes(document: dict[str, Any]) -> bytes:
    """Bytes a currently trusted key signs to rotate or revoke keys."""
    signature = {k: v for k, v in document["signature"].items() if k != "value"}
    return _canonical({**document, "signature": signature})


def _time(value: Any) -> datetime:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise UpdateRejected(
            "INVALID_TIME", "A timestamp is not valid ISO 8601."
        ) from exc
    if parsed.tzinfo is None:
        raise UpdateRejected("INVALID_TIME", "Timestamps must include a time zone.")
    return parsed.astimezone(timezone.utc)


def _decode(value: Any, length: int, code: str) -> bytes:
    try:
        raw = base64.b64decode(str(value), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise UpdateRejected(code, "A key or signature is not valid base64.") from exc
    if len(raw) != length:
        raise UpdateRejected(code, "A key or signature has the wrong length.")
    return raw


def version_key(value: str) -> tuple[Any, ...]:
    """Semantic-version ordering; build metadata is ignored."""
    match = _VERSION.fullmatch(value)
    if not match:
        raise UpdateRejected("INVALID_VERSION", "A version is not a semantic version.")
    core = tuple(int(match.group(i)) for i in (1, 2, 3))
    if match.group(4) is None:
        return (*core, 1, ())
    parts = tuple(
        (0, int(p), "") if p.isdigit() else (1, 0, p) for p in match.group(4).split(".")
    )
    return (*core, 0, parts)


def _write_json(path: Path, value: Any) -> None:
    """Replace a file atomically so an interrupted write never corrupts it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


class TrustStore:
    """Pinned Ed25519 keys, changed only by a document a current key signed."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> dict[str, Any]:
        if not self.path.is_file():
            return {"schema": TRUST_SCHEMA, "sequence": 0, "keys": []}
        document = json.loads(self.path.read_text(encoding="utf-8"))
        self._validate(document)
        return document

    def pin_initial(self, keys: list[dict[str, Any]]) -> None:
        """Install the keys shipped with the client. Refuses to replace existing trust."""
        if self.path.exists():
            raise UpdateRejected(
                "TRUST_ALREADY_PINNED", "Use a signed rotation to change keys."
            )
        document = {"schema": TRUST_SCHEMA, "sequence": 1, "keys": keys}
        self._validate(document)
        if not keys:
            raise UpdateRejected("NO_TRUSTED_KEY", "At least one key must be pinned.")
        _write_json(self.path, document)

    @staticmethod
    def _validate(document: dict[str, Any]) -> None:
        keys = document.get("keys") if isinstance(document, dict) else None
        sequence = document.get("sequence") if isinstance(document, dict) else None
        if (
            not isinstance(keys, list)
            or document.get("schema") != TRUST_SCHEMA
            or type(sequence) is not int
        ):
            raise UpdateRejected("INVALID_TRUST", "The trust document is malformed.")
        seen = set()
        for key in keys:
            if not isinstance(key, dict) or set(key) != {
                "key_id",
                "public_key",
                "not_before",
                "expires_at",
                "revoked",
            }:
                raise UpdateRejected(
                    "INVALID_TRUST", "A trusted key record is malformed."
                )
            if not _KEY_ID.fullmatch(str(key["key_id"])) or key["key_id"] in seen:
                raise UpdateRejected(
                    "INVALID_TRUST", "A key ID is invalid or repeated."
                )
            if type(key["revoked"]) is not bool:
                raise UpdateRejected(
                    "INVALID_TRUST", "Key revocation must be true or false."
                )
            _decode(key["public_key"], 32, "INVALID_TRUST")
            if _time(key["not_before"]) >= _time(key["expires_at"]):
                raise UpdateRejected("INVALID_TRUST", "A key expires before it starts.")
            seen.add(key["key_id"])

    def verify(self, signature: dict[str, Any], message: bytes, now: datetime) -> None:
        if signature.get("algorithm") != "Ed25519":
            raise UpdateRejected(
                "BAD_ALGORITHM", "Only Ed25519 signatures are accepted."
            )
        key = next(
            (k for k in self.load()["keys"] if k["key_id"] == signature.get("key_id")),
            None,
        )
        if key is None:
            raise UpdateRejected(
                "UNKNOWN_KEY", "The signing key is not pinned on this device."
            )
        if key["revoked"]:
            raise UpdateRejected("REVOKED_KEY", "The signing key was revoked.")
        if not _time(key["not_before"]) <= now < _time(key["expires_at"]):
            raise UpdateRejected(
                "EXPIRED_KEY", "The signing key is outside its valid dates."
            )
        value = _decode(signature.get("value"), 64, "BAD_SIGNATURE")
        try:
            Ed25519PublicKey.from_public_bytes(
                _decode(key["public_key"], 32, "INVALID_TRUST")
            ).verify(value, message)
        except InvalidSignature as exc:
            raise UpdateRejected(
                "BAD_SIGNATURE", "The signature does not match."
            ) from exc

    def rotate(self, document: dict[str, Any], *, now: datetime | None = None) -> None:
        """Apply a signed key set. Old sets cannot be replayed and revocation is permanent."""
        now = now or datetime.now(timezone.utc)
        if not isinstance(document, dict) or not isinstance(
            document.get("signature"), dict
        ):
            raise UpdateRejected("INVALID_TRUST", "The rotation is not signed.")
        self._validate(document)
        self.verify(document["signature"], canonical_trust_bytes(document), now)
        current = self.load()
        if document["sequence"] != current["sequence"] + 1:
            raise UpdateRejected(
                "STALE_TRUST", "The rotation is not the next one in order."
            )
        proposed = {k["key_id"]: k for k in document["keys"]}
        for old in current["keys"]:
            new = proposed.get(old["key_id"])
            if new and new["public_key"] != old["public_key"]:
                raise UpdateRejected(
                    "INVALID_TRUST", "A key ID cannot be reused for a new key."
                )
            if old["revoked"] and (new is None or not new["revoked"]):
                raise UpdateRejected(
                    "INVALID_TRUST", "A revoked key must stay listed as revoked."
                )
        if not any(
            not k["revoked"] and _time(k["not_before"]) <= now < _time(k["expires_at"])
            for k in document["keys"]
        ):
            raise UpdateRejected(
                "NO_TRUSTED_KEY", "The rotation would leave no usable key."
            )
        _write_json(self.path, {k: document[k] for k in ("schema", "sequence", "keys")})


def verify_manifest(
    manifest: dict[str, Any],
    trust: TrustStore,
    *,
    component: str,
    platform: str,
    channel: str,
    installed_version: str,
    now: datetime | None = None,
) -> None:
    """Refuse a manifest unless it is signed, fresh, compatible and newer."""
    now = now or datetime.now(timezone.utc)
    schema = json.loads(MANIFEST_SCHEMA.read_text(encoding="utf-8"))
    if next(Draft202012Validator(schema).iter_errors(manifest), None) is not None:
        raise UpdateRejected(
            "INVALID_MANIFEST", "The manifest does not match its schema."
        )
    trust.verify(manifest["signature"], canonical_manifest_bytes(manifest), now)
    created, expires = _time(manifest["created_at"]), _time(manifest["expires_at"])
    if created > now or now >= expires or created >= expires:
        raise UpdateRejected(
            "STALE_MANIFEST", "The manifest is expired or not yet valid."
        )
    if manifest["component"] != component or manifest["platform"] != platform:
        raise UpdateRejected(
            "WRONG_TARGET", "This update is for another component or platform."
        )
    if manifest["channel"] not in {channel, "security"}:
        raise UpdateRejected("WRONG_CHANNEL", "This update is for another channel.")
    installed = version_key(installed_version)
    if installed < version_key(manifest["minimum_supported_version"]):
        raise UpdateRejected(
            "INCOMPATIBLE", "The installed version is too old for this update."
        )
    if version_key(manifest["version"]) <= installed:
        raise UpdateRejected(
            "DOWNGRADE", "This update is not newer than the installed version."
        )
    migration = manifest.get("migration")
    if migration and migration["required"] and not migration["reversible"]:
        raise UpdateRejected(
            "UNRECOVERABLE_MIGRATION", "The data migration cannot be undone."
        )


def verify_package(package: Path, expected: dict[str, Any]) -> None:
    if not package.is_file() or package.stat().st_size != expected["size_bytes"]:
        raise UpdateRejected(
            "PACKAGE_SIZE", "The package is missing or the wrong size."
        )
    with package.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if digest != expected["sha256"]:
        raise UpdateRejected(
            "PACKAGE_HASH", "The package does not match the signed manifest."
        )


def _extract(package: Path, target: Path) -> None:
    """Unpack plain files only; links, escapes and oversized archives are refused."""
    try:
        with zipfile.ZipFile(package) as archive:
            entries = archive.infolist()
            if (
                len(entries) > MAX_FILES
                or sum(e.file_size for e in entries) > MAX_UNPACKED_BYTES
            ):
                raise UpdateRejected(
                    "PACKAGE_TOO_LARGE", "The unpacked update is too large."
                )
            seen: set[str] = set()
            for entry in entries:
                name = entry.filename
                parts = PurePosixPath(name).parts
                kind = stat.S_IFMT(entry.external_attr >> 16)
                if (
                    not parts
                    or name.startswith("/")
                    or "\\" in name
                    or ":" in name
                    or any(
                        p == ".."
                        or p.endswith((".", " "))
                        or _WINDOWS_RESERVED.fullmatch(p)
                        for p in parts
                    )
                    or kind not in {0, stat.S_IFREG, stat.S_IFDIR}
                    or "/".join(parts).casefold() in seen
                ):
                    raise UpdateRejected(
                        "UNSAFE_PACKAGE", "The package has an unsafe entry."
                    )
                seen.add("/".join(parts).casefold())
                destination = target.joinpath(*parts)
                if entry.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, destination.open("xb") as sink:
                    shutil.copyfileobj(source, sink)
                destination.chmod(
                    0o755 if (entry.external_attr >> 16) & 0o111 else 0o644
                )
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        if isinstance(exc, UpdateRejected):
            raise
        raise UpdateRejected(
            "UNSAFE_PACKAGE", "The package could not be unpacked."
        ) from exc


def _tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        with path.open("rb") as handle:
            content = hashlib.file_digest(handle, "sha256").digest()
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + content)
    return digest.hexdigest()


SmokeTest = Callable[[Path], bool]
Fetcher = Callable[[str, Path], None]


class UpdateClient:
    """Install updates for one component under ``home``. User data is never stored there."""

    def __init__(
        self,
        home: str | Path,
        trust: TrustStore,
        *,
        component: str,
        platform: str,
        baseline_version: str,
        smoke_test: SmokeTest,
        channel: str = "stable",
    ) -> None:
        if channel not in {"stable", "security", "beta"}:
            raise ValueError("Unknown update channel")
        version_key(baseline_version)
        self.home, self.trust, self.channel = Path(home), trust, channel
        self.component, self.platform = component, platform
        self.baseline_version, self.smoke_test = baseline_version, smoke_test
        self.home.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _lock(self) -> Iterator[None]:
        # SQLite's lock works on every platform and is released if the process dies.
        connection = sqlite3.connect(
            self.home / "update.lock", timeout=0, isolation_level=None
        )
        try:
            try:
                connection.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as exc:
                raise UpdateRejected(
                    "UPDATE_IN_PROGRESS", "Another update is running."
                ) from exc
            yield
        finally:
            connection.close()

    @property
    def _state_path(self) -> Path:
        return self.home / "state.json"

    def state(self) -> dict[str, Any]:
        if self._state_path.is_file():
            return json.loads(self._state_path.read_text(encoding="utf-8"))
        return {"active": None, "previous": None, "pending": False, "history": []}

    def installed_version(self) -> str:
        active = self.state()["active"]
        return active["version"] if active else self.baseline_version

    def active_path(self) -> Path | None:
        """Folder to run, or None while the version shipped with the app is in use."""
        active = self.state()["active"]
        return self.home / "releases" / active["folder"] if active else None

    def _save(self, state: dict[str, Any], event: str, version: str) -> None:
        state["history"].append(
            {
                "at": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "version": version,
            }
        )
        state["history"] = state["history"][-200:]
        _write_json(self._state_path, state)

    def _healthy(self, release: dict[str, Any] | None) -> bool:
        if release is None:
            return True
        folder = self.home / "releases" / release["folder"]
        if not folder.is_dir() or _tree_digest(folder) != release["tree_sha256"]:
            return False
        try:
            return self.smoke_test(folder) is True
        except Exception:  # noqa: BLE001 - a crashing host check is a failed check
            return False

    def recover(self) -> bool:
        """Call at startup. Undo an activation that was interrupted before it was proven."""
        with self._lock():
            state = self.state()
            if not state["pending"]:
                return False
            failed = state["active"]["version"]
            state.update(active=state["previous"], previous=None, pending=False)
            self._save(state, "recovered_from_interrupted_update", failed)
            return True

    def install(
        self,
        manifest: dict[str, Any],
        *,
        bundle: str | Path | None = None,
        fetch: Fetcher | None = None,
        confirm_major: bool = False,
        now: datetime | None = None,
    ) -> str:
        """Install from an offline ``bundle`` or a host-supplied ``fetch`` transport."""
        if (bundle is None) == (fetch is None):
            raise ValueError("Supply exactly one of bundle or fetch")
        with self._lock():
            state = self.state()
            if state["pending"]:
                raise UpdateRejected(
                    "RECOVERY_REQUIRED", "Run recover() before updating."
                )
            current = self.installed_version()
            verify_manifest(
                manifest,
                self.trust,
                component=self.component,
                platform=self.platform,
                channel=self.channel,
                installed_version=current,
                now=now,
            )
            version = manifest["version"]
            if version_key(version)[0] != version_key(current)[0] and not confirm_major:
                raise UpdateRejected(
                    "CONFIRMATION_REQUIRED", "Major updates need approval."
                )

            releases = self.home / "releases"
            releases.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.home, prefix=".staging-") as work:
                # Copy first, then verify the copy, so the source cannot change in between.
                package = Path(work) / "package.zip"
                if fetch is not None:
                    fetch(manifest["package"]["uri"], package)
                else:
                    source = Path(bundle)  # type: ignore[arg-type]
                    if (
                        not source.is_file()
                        or source.stat().st_size != manifest["package"]["size_bytes"]
                    ):
                        raise UpdateRejected(
                            "PACKAGE_SIZE", "The bundle is the wrong size."
                        )
                    shutil.copyfile(source, package)
                verify_package(package, manifest["package"])
                staged = Path(work) / "release"
                staged.mkdir()
                _extract(package, staged)
                folder = f"{version}-{manifest['package']['sha256'][:12]}"
                release = {
                    "version": version,
                    "folder": folder,
                    "release_id": manifest["release_id"],
                    "tree_sha256": _tree_digest(staged),
                }
                final = releases / folder
                if final.exists():
                    shutil.rmtree(final)
                os.replace(staged, final)

            previous = state["active"]
            state.update(active=release, previous=previous, pending=True)
            self._save(state, "activated", version)
            if not self._healthy(release):
                state.update(active=previous, previous=None, pending=False)
                self._save(state, "rolled_back_failed_health_check", version)
                shutil.rmtree(final, ignore_errors=True)
                raise UpdateRejected(
                    "HEALTH_CHECK_FAILED", "The update failed and was undone."
                )
            state["pending"] = False
            self._save(state, "installed", version)
            keep = {r["folder"] for r in (release, previous) if r}
            for old in releases.iterdir():
                if old.name not in keep:
                    shutil.rmtree(old, ignore_errors=True)
            return version

    def rollback(self) -> str:
        """Return to the last known-good release after re-checking its files and health."""
        with self._lock():
            state = self.state()
            if state["active"] is None or state["pending"]:
                raise UpdateRejected(
                    "NOTHING_TO_ROLL_BACK", "There is no earlier version."
                )
            target = state["previous"]
            if not self._healthy(target):
                raise UpdateRejected(
                    "ROLLBACK_UNHEALTHY", "The earlier version was damaged."
                )
            state.update(active=target, previous=None)
            version = target["version"] if target else self.baseline_version
            self._save(state, "rolled_back_by_user", version)
            return version
