#!/usr/bin/env python3
"""Validate a manual YouTube URL queue without downloading captions or media.

Public availability is not a training license. This watcher emits a metadata-only
queue so rights review and an owner-approved transcript can happen separately.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}


def video_id_from_url(value: str) -> str | None:
    try:
        parsed = urlparse(value)
    except ValueError:
        return None
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in HOSTS:
        return None
    if host == "youtu.be":
        candidate = parsed.path.strip("/").split("/", 1)[0]
    elif parsed.path == "/watch":
        candidate = parse_qs(parsed.query).get("v", [""])[0]
    else:
        parts = [part for part in parsed.path.split("/") if part]
        candidate = parts[1] if len(parts) == 2 and parts[0] in {"shorts", "embed", "live"} else ""
    return candidate if VIDEO_ID.fullmatch(candidate) else None


def build_queue(urls_path: Path) -> dict:
    records, seen = [], set()
    for line_no, raw in enumerate(urls_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        value = raw.strip()
        if not value or value.startswith("#"):
            continue
        video_id = video_id_from_url(value)
        if video_id is None:
            records.append({"line": line_no, "status": "REJECTED_INVALID_YOUTUBE_URL"})
            continue
        if video_id in seen:
            continue
        seen.add(video_id)
        records.append({
            "line": line_no,
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "status": "QUEUED_FOR_RIGHTS_REVIEW_AND_TRANSCRIPT",
            "caption_downloaded": False,
            "source_text_persisted": False,
            "training_authorized": False,
        })
    return {
        "schema": "dreamco.youtube_manual_queue.v1",
        "source_file": urls_path.as_posix(),
        "unique_video_count": sum(row.get("video_id") is not None for row in records),
        "rejected_count": sum(row["status"] == "REJECTED_INVALID_YOUTUBE_URL" for row in records),
        "records": records,
        "truth_boundary": "URL discovery only. No captions/media downloaded; public availability does not grant training rights.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=Path("evidence/youtube/manual_queue.json"))
    args = parser.parse_args()
    root = args.root.resolve()
    source = root / "videos/youtube_urls.txt"
    if not source.exists():
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("# Add one HTTPS YouTube watch, shorts, live, embed, or youtu.be URL per line.\n", encoding="utf-8")
    report = build_queue(source)
    output = args.output if args.output.is_absolute() else root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("unique_video_count", "rejected_count", "truth_boundary")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
