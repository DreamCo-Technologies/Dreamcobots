"""Read-only, offline file inspection against an explicitly pinned IOC manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_HEX = re.compile(r"[0-9a-f]{64}")
_MANIFEST_LIMIT = 4 * 1024 * 1024
_BLOCK = 64 * 1024
_DOCUMENT_SUFFIXES = {
    ".txt",
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
}
_EXECUTABLE_SUFFIXES = {
    ".exe",
    ".dll",
    ".com",
    ".scr",
    ".bat",
    ".cmd",
    ".ps1",
    ".sh",
    ".app",
    ".jar",
    ".msi",
}


@dataclass(frozen=True)
class Limits:
    entries: int = 10_000
    file_bytes: int = 64 * 1024 * 1024
    total_bytes: int = 512 * 1024 * 1024
    depth: int = 20
    seconds: int = 120

    def __post_init__(self) -> None:
        for name, ceiling in (
            ("entries", 100_000),
            ("file_bytes", 1024**3),
            ("total_bytes", 10 * 1024**3),
            ("depth", 64),
            ("seconds", 3600),
        ):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= ceiling:
                raise ValueError(f"invalid {name}; expected 1..{ceiling}")


def _supported() -> bool:
    return (
        os.name == "posix"
        and all(
            hasattr(os, flag) for flag in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK")
        )
        and os.open in os.supports_dir_fd
        and os.stat in os.supports_dir_fd
        and os.stat in os.supports_follow_symlinks
        and os.scandir in os.supports_fd
    )


def _directory_flags() -> int:
    return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK


def _open_directory(path: os.PathLike[str] | str) -> int:
    """Open each component without following links, including ancestor links."""
    if not _supported():
        raise RuntimeError(
            "descriptor-relative no-follow inspection unsupported on this OS"
        )
    absolute = Path(os.path.abspath(path))
    if ".." in Path(path).parts:
        raise ValueError("parent traversal is not accepted in an authorized path")
    fd = os.open("/", _directory_flags())
    try:
        for component in absolute.parts[1:]:
            child = os.open(component, _directory_flags(), dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def _identity(info: os.stat_result) -> tuple[int, ...]:
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_nlink,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def _open_regular(
    parent: int, name: str, expected: os.stat_result
) -> tuple[int, os.stat_result]:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    try:
        actual = os.fstat(fd)
        if (
            not stat.S_ISREG(actual.st_mode)
            or actual.st_nlink != 1
            or _identity(actual) != _identity(expected)
        ):
            raise ValueError("file changed or is not an isolated regular file")
        return fd, actual
    except BaseException:
        os.close(fd)
        raise


def load_manifest(path: os.PathLike[str] | str, expected_sha256: str) -> frozenset[str]:
    """Load an explicit local allow-to-trust decision; the pin must come from a trusted source."""
    if not isinstance(expected_sha256, str) or not _HEX.fullmatch(expected_sha256):
        raise ValueError("manifest requires a trusted lowercase SHA-256 pin")
    filename = Path(path)
    parent = _open_directory(filename.parent)
    try:
        expected = os.stat(filename.name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(expected.st_mode) or expected.st_size > _MANIFEST_LIMIT:
            raise ValueError("manifest is not a bounded regular file")
        fd, actual = _open_regular(parent, filename.name, expected)
        try:
            with os.fdopen(fd, "rb", closefd=False) as stream:
                data = stream.read(_MANIFEST_LIMIT + 1)
            if len(data) != actual.st_size or _identity(os.fstat(fd)) != _identity(
                actual
            ):
                raise ValueError("manifest changed during reading")
        finally:
            os.close(fd)
    finally:
        os.close(parent)
    if (
        len(data) > _MANIFEST_LIMIT
        or hashlib.sha256(data).hexdigest() != expected_sha256
    ):
        raise ValueError("manifest digest mismatch")
    payload = json.loads(data)
    if (
        not isinstance(payload, dict)
        or set(payload) != {"version", "sha256"}
        or type(payload["version"]) is not int
        or payload["version"] != 1
        or not isinstance(payload["sha256"], list)
        or len(payload["sha256"]) > 50_000
        or any(
            not isinstance(value, str) or not _HEX.fullmatch(value)
            for value in payload["sha256"]
        )
        or len(set(payload["sha256"])) != len(payload["sha256"])
    ):
        raise ValueError("invalid version-1 IOC manifest")
    return frozenset(payload["sha256"])


def _indicators(name: str, header: bytes) -> list[str]:
    suffixes = [suffix.lower() for suffix in Path(name).suffixes]
    suffix = suffixes[-1] if suffixes else ""
    clues = []
    if suffix in _EXECUTABLE_SUFFIXES and any(
        value in _DOCUMENT_SUFFIXES for value in suffixes[:-1]
    ):
        clues.append("document_double_extension")
    if header.startswith(b"MZ") and suffix in _DOCUMENT_SUFFIXES:
        clues.append("pe_header_under_document_extension")
    if header.startswith(b"\x7fELF") and suffix in _DOCUMENT_SUFFIXES:
        clues.append("elf_header_under_document_extension")
    if (
        header[:4]
        in {
            b"\xfe\xed\xfa\xce",
            b"\xce\xfa\xed\xfe",
            b"\xfe\xed\xfa\xcf",
            b"\xcf\xfa\xed\xfe",
        }
        and suffix in _DOCUMENT_SUFFIXES
    ):
        clues.append("mach_o_header_under_document_extension")
    if header.startswith(b"#!") and suffix in _DOCUMENT_SUFFIXES:
        clues.append("script_header_under_document_extension")
    return clues


def inspect_directory(
    root: os.PathLike[str] | str,
    *,
    authorized: bool,
    manifest: os.PathLike[str] | str | None = None,
    manifest_sha256: str | None = None,
    limits: Limits = Limits(),
) -> dict[str, Any]:
    """Inspect only the explicit root; return private metadata, never file contents."""
    if authorized is not True:
        raise PermissionError(
            "inspect only directories you own or have permission to inspect"
        )
    if not _supported():
        raise RuntimeError(
            "descriptor-relative no-follow inspection unsupported on this OS"
        )
    if Path(os.path.abspath(root)) == Path("/"):
        raise ValueError(
            "select a specific authorized directory, not the entire root filesystem"
        )
    if (manifest is None) != (manifest_sha256 is None):
        raise ValueError(
            "manifest and its trusted SHA-256 pin must be supplied together"
        )
    hashes = (
        load_manifest(manifest, manifest_sha256)
        if manifest is not None and manifest_sha256 is not None
        else frozenset()
    )
    started = time.monotonic()
    entries_seen = 0
    bytes_read = 0
    records: list[dict[str, Any]] = []
    stop_reasons: set[str] = set()

    def record(
        relative: str, status: str, reason: str | None = None, **data: Any
    ) -> None:
        records.append({"path": relative, "status": status, "reason": reason, **data})

    def exhausted() -> bool:
        if time.monotonic() - started >= limits.seconds:
            stop_reasons.add("time_budget")
        return bool(stop_reasons)

    root_fd = _open_directory(root)
    root_info = os.fstat(root_fd)
    seen_directories = {(root_info.st_dev, root_info.st_ino)}

    def file_entry(parent: int, name: str, relative: str, info: os.stat_result) -> None:
        nonlocal bytes_read
        if info.st_nlink != 1:
            record(relative, "unscanned", "hardlink")
            return
        if info.st_size > limits.file_bytes:
            record(relative, "unscanned", "file_size_limit")
            return
        if info.st_size > limits.total_bytes - bytes_read:
            record(relative, "unscanned", "total_bytes_limit")
            return
        fd, actual = _open_regular(parent, name, info)
        try:
            digest = hashlib.sha256()
            remaining = actual.st_size
            header = b""
            while remaining > 0:
                if exhausted():
                    record(relative, "unscanned", "time_budget")
                    return
                block = os.read(fd, min(_BLOCK, remaining))
                if not block:
                    record(relative, "unscanned", "file_changed")
                    return
                bytes_read += len(block)
                remaining -= len(block)
                digest.update(block)
                if not header:
                    header = block[:16]
            if _identity(os.fstat(fd)) != _identity(actual):
                record(relative, "unscanned", "file_changed")
                return
            if exhausted():
                record(relative, "unscanned", "time_budget")
                return
            value = digest.hexdigest()
            indicators = _indicators(name, header)
            if value in hashes:
                status = "known_bad_hash_match"
            elif indicators:
                status = "suspicious"
            else:
                status = "no_known_match"
            record(
                relative,
                status,
                sha256=value,
                size_bytes=actual.st_size,
                indicators=indicators,
            )
        finally:
            os.close(fd)

    def walk(parent: int, prefix: str, depth: int) -> None:
        nonlocal entries_seen
        if exhausted():
            return
        try:
            before = os.fstat(parent)
            with os.scandir(parent) as stream:
                for entry in stream:
                    if exhausted():
                        return
                    if entries_seen >= limits.entries:
                        stop_reasons.add("entry_budget")
                        return
                    entries_seen += 1
                    name = entry.name
                    relative = f"{prefix}/{name}" if prefix else name
                    try:
                        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
                        if stat.S_ISLNK(info.st_mode):
                            record(relative, "unscanned", "symlink")
                        elif info.st_dev != root_info.st_dev:
                            record(relative, "unscanned", "different_filesystem")
                        elif stat.S_ISDIR(info.st_mode):
                            if depth >= limits.depth:
                                record(relative, "unscanned", "depth_limit")
                                continue
                            fd = os.open(name, _directory_flags(), dir_fd=parent)
                            try:
                                actual = os.fstat(fd)
                                identity = (actual.st_dev, actual.st_ino)
                                if (
                                    identity != (info.st_dev, info.st_ino)
                                    or identity in seen_directories
                                ):
                                    record(
                                        relative,
                                        "unscanned",
                                        "changed_or_repeated_directory",
                                    )
                                    continue
                                seen_directories.add(identity)
                                walk(fd, relative, depth + 1)
                            finally:
                                os.close(fd)
                        elif stat.S_ISREG(info.st_mode):
                            file_entry(parent, name, relative, info)
                        else:
                            record(relative, "unscanned", "non_regular")
                    except (OSError, ValueError):
                        record(relative, "unscanned", "unreadable_or_changed")
            if _identity(os.fstat(parent)) != _identity(before):
                record(prefix or ".", "unscanned", "directory_changed")
        except OSError:
            record(prefix or ".", "unscanned", "directory_unreadable_or_changed")

    try:
        walk(root_fd, "", 0)
    finally:
        os.close(root_fd)
    counts = {
        label: sum(row["status"] == label for row in records)
        for label in (
            "known_bad_hash_match",
            "suspicious",
            "no_known_match",
            "unscanned",
        )
    }
    return {
        "schema": "buddy.local_file_inspection.v1",
        "coverage": (
            "partial"
            if stop_reasons or counts["unscanned"]
            else "complete_within_selected_scope"
        ),
        "stop_reasons": sorted(stop_reasons),
        "entries_seen": entries_seen,
        "bytes_read": bytes_read,
        "counts": counts,
        "manifest_sha256": manifest_sha256,
        "manifest_indicators": len(hashes),
        "records": records,
        "private_local_evidence": True,
        "network_used": False,
        "remediation_performed": False,
        "malware_free_certified": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--confirm-authorized", action="store_true")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--max-entries", type=int, default=Limits.entries)
    parser.add_argument("--max-file-bytes", type=int, default=Limits.file_bytes)
    parser.add_argument("--max-total-bytes", type=int, default=Limits.total_bytes)
    parser.add_argument("--max-depth", type=int, default=Limits.depth)
    parser.add_argument("--max-seconds", type=int, default=Limits.seconds)
    args = parser.parse_args(argv)
    try:
        report = inspect_directory(
            args.root,
            authorized=args.confirm_authorized,
            manifest=args.manifest,
            manifest_sha256=args.manifest_sha256,
            limits=Limits(
                args.max_entries,
                args.max_file_bytes,
                args.max_total_bytes,
                args.max_depth,
                args.max_seconds,
            ),
        )
    except (OSError, ValueError, RuntimeError):
        print(
            "Inspection refused: verify authorized root, platform, bounds and trusted manifest pin.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(report, sort_keys=True))
    if report["coverage"] == "partial":
        return 2
    return (
        1
        if report["counts"]["known_bad_hash_match"] or report["counts"]["suspicious"]
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
