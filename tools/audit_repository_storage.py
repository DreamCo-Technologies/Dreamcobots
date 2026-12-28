"""Bounded exact Git storage audit and owner-authorized local copy packing.

No tracked source/content is changed. Exact Git blobs are already deduplicated
by Git; a logical duplicate is not permission to remove a mirror. The optional
copy packer accepts only explicitly selected generated artifact copies in a
standalone non-repository folder and never removes or overwrites originals.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import hmac
import json
import os
import re
import stat
import subprocess
import tempfile
import zlib
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MAX_TREE_BYTES = 32 * 1024 * 1024
MAX_PATHS = 100_000
MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
COPY_NAME = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\.(?:report|receipt|artifact)\.(?:json|jsonl)\Z"
)
REVISION = re.compile(r"[a-f0-9]{40}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
INTERNAL = {".agents", "attached_assets", "private", "secrets", "memory", "logs"}
GENERATED_PREFIXES = (
    "website/data/",
    "command-center/data/",
    "config/generated/",
    "reports/",
)
MODEL_SUFFIXES = {".pt", ".pth", ".bin", ".safetensors", ".gguf", ".onnx", ".ckpt"}


def _git(root: Path, *args: str) -> bytes:
    env = {
        **os.environ,
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }
    with subprocess.Popen(
        ["git", "-c", "core.hooksPath=/dev/null", *args],
        cwd=root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        assert proc.stdout is not None
        data = proc.stdout.read(MAX_TREE_BYTES + 1)
        if len(data) > MAX_TREE_BYTES:
            proc.kill()
            raise ValueError("Git tree output exceeded audit budget")
        if proc.wait(timeout=30):
            raise ValueError("Git audit command failed")
        return data


def _category(path: str) -> str:
    name = PurePosixPath(path)
    parts = {part.casefold() for part in name.parts}
    if parts.intersection(INTERNAL):
        return "owner_internal_excluded_from_compression"
    if name.suffix.casefold() in MODEL_SUFFIXES or parts.intersection(
        {"weights", "checkpoints", "model_weights"}
    ):
        return "model_artifacts_excluded_from_compression"
    if path.startswith(("artifacts/", "cache/", ".cache/")):
        return "artifact_cache_candidates_no_deletion"
    if path.startswith(GENERATED_PREFIXES):
        return "generated_report_candidates_no_deletion"
    if name.suffix.casefold() in {".md", ".mdx"}:
        return "markdown_source"
    return "other_source_config_data"


def _tree_rows(root: Path, revision: str):
    if (
        not REVISION.fullmatch(revision)
        or _git(root, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
        != revision
    ):
        raise ValueError("exact commit SHA required")
    tree = _git(root, "ls-tree", "-r", "-l", "-z", revision)
    rows = []
    for raw in tree.split(b"\0"):
        if not raw:
            continue
        meta, path = raw.split(b"\t", 1)
        mode, typ, sha, size = meta.decode("ascii").split()
        if typ == "blob":
            name = path.decode("utf-8", errors="strict")
            rows.append((name, mode, sha, int(size), _category(name)))
            if len(rows) > MAX_PATHS:
                raise ValueError("tracked path count exceeded audit budget")
    return rows


def _measure(root: Path, selected: list[tuple[str, int]], budget: int) -> dict:
    measured, original, packed, omitted = 0, 0, 0, 0
    for sha, size in selected:
        if size > budget - original:
            omitted += 1
            continue
        # Stream one exact Git blob in bounded chunks. No temporary
        # compressed file, parsed JSON object or raw content output.
        env = {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1"}
        compressor = zlib.compressobj(level=6, wbits=31)
        digest = hashlib.sha1(
            b"blob " + str(size).encode() + b"\0", usedforsecurity=False
        )
        count = total = 0
        with subprocess.Popen(
            ["git", "cat-file", "blob", sha],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as proc:
            assert proc.stdout is not None
            for chunk in iter(lambda: proc.stdout.read(1024 * 1024), b""):
                total += len(chunk)
                if total > size:
                    proc.kill()
                    raise ValueError("Git blob exceeded its reported size")
                digest.update(chunk)
                count += len(compressor.compress(chunk))
            if proc.wait(timeout=30) or total != size or digest.hexdigest() != sha:
                raise ValueError("Git object integrity mismatch")
        count += len(compressor.flush())
        original += size
        packed += count
        measured += 1
    return {
        "unique_blobs_measured": measured,
        "unique_blobs_not_measured_budget": omitted,
        "measured_uncompressed_bytes": original,
        "measured_gzip_bytes": packed,
        "copy_only_potential_bytes": max(0, original - packed),
        "realized_storage_savings_bytes": 0,
    }


def audit(root: Path, revision: str, *, measure_budget: int = 0) -> dict:
    if type(measure_budget) is not int or not 0 <= measure_budget <= MAX_ARTIFACT_BYTES:
        raise ValueError("compression budget out of range")
    rows = _tree_rows(root, revision)
    blobs = {}
    category_bytes = Counter()
    category_paths = Counter()
    category_unique = defaultdict(set)
    groups = defaultdict(list)
    eligible = {}
    for path, mode, sha, size, category in rows:
        if sha in blobs and blobs[sha] != size:
            raise ValueError("Git object size mismatch")
        blobs[sha] = size
        category_bytes[category] += size
        category_paths[category] += 1
        category_unique[category].add(sha)
        groups[sha].append(category)
        if (
            category == "generated_report_candidates_no_deletion"
            and mode in {"100644", "100755"}
            and path.endswith((".json", ".jsonl"))
        ):
            eligible[sha] = size
    # Do not measure any blob also present in an internal/model bucket.
    eligible = {
        sha: size
        for sha, size in eligible.items()
        if all(c == "generated_report_candidates_no_deletion" for c in groups[sha])
    }
    logical = sum(category_bytes.values())
    unique = sum(blobs.values())
    duplicates = [group for group in groups.values() if len(group) > 1]
    selected = sorted(eligible.items(), key=lambda pair: (-pair[1], pair[0]))
    measurement = _measure(root, selected, measure_budget) if measure_budget else None
    return {
        "schema": "dreamco.repository_storage_dry_run.v1",
        "revision": revision,
        "tracked_blob_paths": len(rows),
        "logical_tracked_bytes": logical,
        "unique_uncompressed_blob_bytes": unique,
        "repeated_logical_bytes": logical - unique,
        "duplicate_blob_groups": len(duplicates),
        "paths_in_duplicate_groups": sum(map(len, duplicates)),
        "categories": {
            c: {
                "paths": category_paths[c],
                "logical_bytes": category_bytes[c],
                "unique_bytes_within_category": sum(
                    blobs[sha] for sha in category_unique[c]
                ),
            }
            for c in sorted(category_paths)
        },
        "generated_json_unique_candidates": len(selected),
        "generated_json_candidate_bytes": sum(eligible.values()),
        "compression_measurement": measurement,
        "git_pack_bytes_measured": False,
        "working_tree_disk_bytes_measured": False,
        "device_ram_measured": False,
        "realized_storage_savings_bytes": 0,
        "source_or_mirror_removed": False,
    }


def _copy_root(root: Path) -> Path:
    if root.resolve() != root.absolute() or not root.is_dir():
        raise ValueError(
            "copy root must be a real directory without symlink components"
        )
    # Reject any Git working tree rather than risking compression of tracked
    # source or immutable evidence stored in the repository.
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        timeout=5,
        check=False,
    )
    if result.returncode == 0:
        raise ValueError("copy root must be outside any Git worktree")
    return root


def _names(source: str, target: str, *, restore: bool) -> None:
    if source == target:
        raise ValueError("source and destination must differ")
    plain, packed = (target, source) if restore else (source, target)
    if (
        not COPY_NAME.fullmatch(plain)
        or not COPY_NAME.fullmatch(packed.removesuffix(".gz"))
        or not packed.endswith(".gz")
    ):
        raise ValueError(
            "only named generated .report/.receipt/.artifact JSON/JSONL copy files supported"
        )


def _read_copy(path: Path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    handle = os.fdopen(fd, "rb")
    info = os.fstat(handle.fileno())
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_ARTIFACT_BYTES:
        handle.close()
        raise ValueError("bounded regular artifact copy required")
    return handle, info


def _same_file(handle, before) -> None:
    after = os.fstat(handle.fileno())
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_ino) != (
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
        after.st_ino,
    ):
        raise ValueError("artifact copy changed during processing")


def _checksum_file(path: Path) -> tuple[str, int]:
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    return digest, path.stat().st_size


def pack_copy(
    root: Path, source: str, target: str, expected_sha256: str, *, authorized_copy: bool
) -> dict:
    if authorized_copy is not True or not DIGEST.fullmatch(expected_sha256):
        raise PermissionError(
            "explicit disposable-copy authorization and exact SHA-256 required"
        )
    root = _copy_root(root)
    _names(source, target, restore=False)
    temp = None
    try:
        handle, before = _read_copy(root / source)
        digest = hashlib.sha256()
        total = 0
        with handle, tempfile.NamedTemporaryFile(dir=root, delete=False) as output:
            temp = Path(output.name)
            with gzip.GzipFile(
                fileobj=output, mode="wb", filename="", mtime=0, compresslevel=6
            ) as compressed:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    total += len(chunk)
                    if total > before.st_size or total > MAX_ARTIFACT_BYTES:
                        raise ValueError("artifact copy exceeded its reported size")
                    digest.update(chunk)
                    compressed.write(chunk)
            _same_file(handle, before)
            if total != before.st_size or not hmac.compare_digest(
                digest.hexdigest(), expected_sha256
            ):
                raise ValueError("artifact copy SHA-256 mismatch")
            output.flush()
            os.fsync(output.fileno())
        archive_sha, compressed_size = _checksum_file(temp)
        if compressed_size > MAX_ARTIFACT_BYTES:
            raise ValueError("compressed copy exceeds safe restore bound")
        os.link(temp, root / target)  # atomic new-file only; no overwrite
        return {
            "source_sha256": expected_sha256,
            "archive_sha256": archive_sha,
            "original_copy_bytes": before.st_size,
            "archive_copy_bytes": compressed_size,
            "copy_only_potential_bytes": max(0, before.st_size - compressed_size),
            "realized_storage_savings_bytes": 0,
            "source_removed": False,
        }
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def restore_copy(
    root: Path,
    source: str,
    target: str,
    expected_archive_sha256: str,
    expected_original_sha256: str,
    *,
    authorized_copy: bool,
) -> dict:
    if (
        authorized_copy is not True
        or not DIGEST.fullmatch(expected_archive_sha256)
        or not DIGEST.fullmatch(expected_original_sha256)
    ):
        raise PermissionError(
            "explicit copy authorization and both exact SHA-256 hashes required"
        )
    root = _copy_root(root)
    _names(source, target, restore=True)
    temp = None
    try:
        handle, before = _read_copy(root / source)
        with handle, tempfile.NamedTemporaryFile(dir=root, delete=False) as output:
            temp = Path(output.name)
            archive_digest = hashlib.file_digest(handle, "sha256").hexdigest()
            if not hmac.compare_digest(archive_digest, expected_archive_sha256):
                raise ValueError("archive digest mismatch")
            handle.seek(0)
            digest, total = hashlib.sha256(), 0
            with gzip.GzipFile(fileobj=handle, mode="rb") as decompressed:
                for chunk in iter(lambda: decompressed.read(1024 * 1024), b""):
                    total += len(chunk)
                    if total > MAX_ARTIFACT_BYTES:
                        raise ValueError("restore output exceeds byte budget")
                    digest.update(chunk)
                    output.write(chunk)
            _same_file(handle, before)
            if total == 0 or not hmac.compare_digest(
                digest.hexdigest(), expected_original_sha256
            ):
                raise ValueError("restored copy SHA-256 mismatch")
            output.flush()
            os.fsync(output.fileno())
        os.link(temp, root / target)
        return {
            "restored_bytes": total,
            "restored_sha256": digest.hexdigest(),
            "archive_removed": False,
            "realized_storage_savings_bytes": 0,
        }
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("audit")
    scan.add_argument("--revision", required=True)
    scan.add_argument("--measure-budget", type=int, default=0)
    for action in ("pack-copy", "restore-copy"):
        operation = sub.add_parser(action)
        operation.add_argument("--copy-root", type=Path, required=True)
        operation.add_argument("--source", required=True)
        operation.add_argument("--target", required=True)
        operation.add_argument("--original-sha256", required=True)
        operation.add_argument("--authorized-copy", action="store_true", required=True)
        if action == "restore-copy":
            operation.add_argument("--archive-sha256", required=True)
    args = parser.parse_args()
    if args.command == "audit":
        result = audit(ROOT, args.revision, measure_budget=args.measure_budget)
    elif args.command == "pack-copy":
        result = pack_copy(
            args.copy_root,
            args.source,
            args.target,
            args.original_sha256,
            authorized_copy=args.authorized_copy,
        )
    else:
        result = restore_copy(
            args.copy_root,
            args.source,
            args.target,
            args.archive_sha256,
            args.original_sha256,
            authorized_copy=args.authorized_copy,
        )
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
