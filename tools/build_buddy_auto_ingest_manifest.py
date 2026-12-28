#!/usr/bin/env python3
"""Create a rights-aware intake inventory; never ingest source text or train weights.

Repository drop folders are public repository content. This scanner records only
file metadata and hashes. Every new source remains pending rights review until a
separate owner-approved dataset manifest and the private-data Foundry gate accept it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DROP_FOLDERS = ("books", "videos", "transcripts", "bootcamp", "curriculum", "data")
TEXT_SUFFIXES = {".txt", ".md", ".vtt", ".srt", ".json", ".jsonl"}
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_FILES = 10000


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_sources(root: Path = ROOT) -> list[dict]:
    found: list[dict] = []
    seen_hashes: dict[str, str] = {}
    for folder_name in DROP_FOLDERS:
        folder = root / folder_name
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            resolved = path.resolve()
            if root.resolve() not in resolved.parents:
                raise ValueError(f"source escapes repository root: {path}")
            size = resolved.stat().st_size
            if size <= 0:
                continue
            if size > MAX_FILE_BYTES:
                found.append({
                    "source": path.relative_to(root).as_posix(),
                    "status": "blocked_file_too_large",
                    "size_bytes": size,
                })
                continue
            digest = sha256_file(resolved)
            duplicate_of = seen_hashes.get(digest)
            if duplicate_of is None:
                seen_hashes[digest] = path.relative_to(root).as_posix()
            found.append({
                "source": path.relative_to(root).as_posix(),
                "format": path.suffix.lower(),
                "size_bytes": size,
                "sha256": digest,
                "duplicate_of": duplicate_of,
                "status": "pending_rights_review",
                "content_copied": False,
                "training_authorized": False,
            })
            if len(found) > MAX_FILES:
                raise ValueError(f"source inventory exceeds the {MAX_FILES} file safety limit")
    return found


def discover_youtube_urls(root: Path = ROOT) -> list[dict]:
    path = root / "videos" / "youtube_urls.txt"
    if not path.is_file():
        return []
    records = []
    seen = set()
    for line_number, raw in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        value = raw.strip()
        if not value or value.startswith("#"):
            continue
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host not in YOUTUBE_HOSTS or not parsed.path.strip("/"):
            records.append({"line": line_number, "status": "rejected_invalid_or_unsupported_url"})
            continue
        if value in seen:
            continue
        seen.add(value)
        records.append({
            "line": line_number,
            "url": value,
            "status": "queued_for_rights_review_and_transcript",
            "caption_downloaded": False,
            "training_authorized": False,
        })
    return records


def build_report(root: Path = ROOT) -> tuple[dict, dict]:
    sources = discover_sources(root)
    youtube = discover_youtube_urls(root)
    unique_hashes = {item["sha256"] for item in sources if item.get("sha256")}
    report = {
        "schema": "dreamco.buddy_auto_ingest_intake.v1",
        "source_file_count": len(sources),
        "unique_content_hash_count": len(unique_hashes),
        "duplicate_file_count": sum(bool(item.get("duplicate_of")) for item in sources),
        "pending_rights_review_count": sum(item["status"] == "pending_rights_review" for item in sources),
        "blocked_large_file_count": sum(item["status"] == "blocked_file_too_large" for item in sources),
        "youtube_url_count": sum("url" in item for item in youtube),
        "youtube_rejected_count": sum(item["status"] == "rejected_invalid_or_unsupported_url" for item in youtube),
        "source_text_ingested": False,
        "model_weights_updated": False,
        "training_authorized": False,
        "truth_boundary": (
            "This is an intake inventory, not knowledge ingestion, training, mastery, "
            "or model certification. Sources remain blocked pending owner/license evidence "
            "and the private-data Model Foundry authorization gate."
        ),
    }
    manifest = {
        "schema": "dreamco.buddy_auto_ingest_manifest.v1",
        "sources": sources,
        "youtube_queue": youtube,
    }
    return report, manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary-out", type=Path, default=ROOT / "evidence/auto-ingest/summary.json")
    parser.add_argument("--manifest-out", type=Path, default=ROOT / "artifacts/buddy-auto-ingest/manifest.json")
    args = parser.parse_args()
    report, manifest = build_report()
    for path, payload in ((args.summary_out, report), (args.manifest_out, manifest)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
