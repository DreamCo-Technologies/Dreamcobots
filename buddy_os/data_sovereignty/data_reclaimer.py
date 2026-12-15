"""User-directed data-source discovery and portable export intake.

This module deliberately does not scrape providers or claim universal export access.
Provider adapters must be explicitly registered and must use documented, authorized
interfaces. Archive bytes are handed to an injected encrypted vault writer; this
module never stores plaintext exports in Dream Brain or a temporary directory.
"""
from __future__ import annotations

import hashlib
import io
import stat
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import BinaryIO, Callable, Iterable, Protocol


@dataclass(frozen=True)
class DataSource:
    source_id: str
    display_name: str
    data_categories: tuple[str, ...]
    capabilities: tuple[str, ...]
    limitations: tuple[str, ...] = ()
    export_url: str | None = None
    connected: bool = False


class SourceAdapter(Protocol):
    def describe(self) -> DataSource:
        raise NotImplementedError

    def request_export(self, categories: tuple[str, ...]) -> dict:
        raise NotImplementedError


class DataSourceRegistry:
    """Only explicitly registered adapters appear in the source directory."""

    def __init__(self) -> None:
        self._adapters: dict[str, SourceAdapter] = {}

    def register(self, adapter: SourceAdapter) -> None:
        source = adapter.describe()
        if not source.source_id or source.source_id in self._adapters:
            raise ValueError("Source ID must be non-empty and unique.")
        self._adapters[source.source_id] = adapter

    def discover(self) -> list[DataSource]:
        return sorted((a.describe() for a in self._adapters.values()),
                      key=lambda item: item.display_name.casefold())

    def request_export(self, source_id: str, categories: Iterable[str]) -> dict:
        adapter = self._adapters.get(source_id)
        if adapter is None:
            raise PermissionError("Unknown or unapproved data source.")
        source = adapter.describe()
        selected = tuple(sorted(set(categories)))
        if not selected or not set(selected).issubset(source.data_categories):
            raise ValueError("Requested categories are empty or not supported by this source.")
        if "export_request" not in source.capabilities:
            raise PermissionError("This source does not expose an export-request capability.")
        # Provider adapter is responsible for documented API/official export workflow.
        return adapter.request_export(selected)


@dataclass(frozen=True)
class ImportedArchive:
    owner_id: str
    source_id: str
    archive_sha256: str
    imported_at: str
    item_count: int
    training_allowed: bool = False


def _safe_zip_members(archive: zipfile.ZipFile, max_members: int,
                      max_uncompressed_bytes: int) -> list[zipfile.ZipInfo]:
    members = archive.infolist()
    if len(members) > max_members:
        raise ValueError("Archive contains too many entries.")
    total = 0
    safe = []
    for item in members:
        path = PurePosixPath(item.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in item.filename or item.filename.startswith("/"):
            raise ValueError("Archive contains an unsafe path.")
        mode = (item.external_attr >> 16) & 0o170000
        if mode == stat.S_IFLNK:
            raise ValueError("Archive contains a symbolic link.")
        if item.is_dir():
            continue
        total += item.file_size
        if total > max_uncompressed_bytes:
            raise ValueError("Archive exceeds the configured uncompressed size limit.")
        safe.append(item)
    return safe


def _sha256_stream(stream: BinaryIO) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def ingest_provider_archive(
    archive_bytes: bytes,
    *,
    owner_id: str,
    source_id: str,
    encrypted_vault_writer: Callable[[str, str, str, BinaryIO, dict], None],
    max_members: int = 10_000,
    max_uncompressed_bytes: int = 2_000_000_000,
) -> ImportedArchive:
    """Validate and stream an explicitly selected ZIP into an encrypted vault sink.

    The sink contract is (owner_id, source_id, relative_path, byte_stream, metadata).
    Encryption, tenant isolation, key management, and durable storage are owned by
    the canonical portable-vault implementation, not improvised here.
    """
    if not owner_id or not source_id or not archive_bytes:
        raise ValueError("Owner, source, and non-empty archive are required.")
    digest = hashlib.sha256(archive_bytes).hexdigest()
    count = 0
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            members = _safe_zip_members(archive, max_members, max_uncompressed_bytes)
            for member in members:
                # Stream each member only to the injected encrypted vault writer.
                with archive.open(member, "r") as stream:
                    metadata = {
                        "source_app": source_id,
                        "archive_sha256": digest,
                        "member_sha256": _sha256_stream(stream),
                        "training_allowed": False,
                        "imported_at": datetime.now(timezone.utc).isoformat(),
                        "rights_status": "UNREVIEWED",
                    }
                with archive.open(member, "r") as stream:
                    encrypted_vault_writer(owner_id, source_id, member.filename, stream, metadata)
                count += 1
    except zipfile.BadZipFile as exc:
        raise ValueError("Selected export is not a valid ZIP archive.") from exc
    return ImportedArchive(owner_id, source_id, digest,
                           datetime.now(timezone.utc).isoformat(), count, False)


def build_portability_request(source: DataSource, owner_contact: str,
                              categories: Iterable[str], jurisdiction: str) -> dict:
    """Prepare a human-reviewable request; does not submit legal requests automatically."""
    selected = tuple(sorted(set(categories)))
    if not owner_contact or not jurisdiction or not selected:
        raise ValueError("Contact, jurisdiction, and requested categories are required.")
    if not set(selected).issubset(source.data_categories):
        raise ValueError("Requested categories are not supported by this source.")
    return {
        "source_id": source.source_id,
        "recipient_contact": owner_contact,
        "categories": list(selected),
        "jurisdiction": jurisdiction,
        "request_type": "DATA_ACCESS_AND_PORTABILITY",
        "provider_submission": "USER_REVIEW_AND_SUBMISSION_REQUIRED",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "training_allowed": False,
    }


def export_manifest(owner_id: str, records: Iterable[dict]) -> dict:
    """Build portable metadata manifest; file bytes remain in the canonical vault."""
    if not owner_id:
        raise ValueError("Owner is required.")
    entries = list(records)
    for item in entries:
        if item.get("owner_id") != owner_id:
            raise PermissionError("Cross-owner export blocked.")
        if not item.get("sha256") or len(item["sha256"]) != 64:
            raise ValueError("Every exported item needs a SHA-256 content digest.")
    return {"schema": "buddy.portable_export.v1", "owner_id": owner_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "items": entries, "training_allowed": False}
