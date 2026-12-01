#!/usr/bin/env python3
"""Poll configured YouTube Atom feeds and record metadata only.

The official feed can discover video metadata. This script deliberately does not
fetch captions, media, transcripts, or infer permission to train on public content.
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ATOM = "{http://www.w3.org/2005/Atom}"
YT = "{http://www.youtube.com/xml/schemas/2015}"
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
PLAYLIST_ID = re.compile(r"^PL[A-Za-z0-9_-]+$")
FEED_HOST = "www.youtube.com"
FEED_PATH = "/feeds/videos.xml"
MAX_FEED_BYTES = 2 * 1024 * 1024


def feed_url_for(item: dict, kind: str) -> str | None:
    explicit = item.get("feed_url")
    if isinstance(explicit, str) and explicit:
        parsed = urlparse(explicit)
        query = parse_qs(parsed.query)
        valid_key = "channel_id" if kind == "channel" else "playlist_id"
        if parsed.scheme == "https" and parsed.hostname == FEED_HOST and parsed.path == FEED_PATH and valid_key in query:
            return explicit
        return None
    key = "channel_id" if kind == "channel" else "playlist_id"
    value = item.get(key, "")
    valid = CHANNEL_ID.fullmatch(value) if kind == "channel" else PLAYLIST_ID.fullmatch(value)
    if not valid:
        return None
    return f"https://{FEED_HOST}{FEED_PATH}?{key}={value}"


def fetch_feed_video_urls(url: str, limit: int = 3) -> list[dict]:
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    if parsed.scheme != "https" or parsed.hostname != FEED_HOST or parsed.path != FEED_PATH:
        raise ValueError("feed URL must use the official YouTube videos.xml endpoint")
    if not ({"channel_id", "playlist_id"} & set(query)):
        raise ValueError("feed URL must identify a channel_id or playlist_id")
    request = urllib.request.Request(url, headers={"User-Agent": "DreamCo-Buddy-RSS-Discovery/1.0"})
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = response.read(MAX_FEED_BYTES + 1)
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError("feed response exceeds the 2 MiB safety limit")
    root = ET.fromstring(payload)
    discovered = []
    for entry in root.findall(f"{ATOM}entry")[:limit]:
        video = entry.find(f"{YT}videoId")
        title = entry.find(f"{ATOM}title")
        published = entry.find(f"{ATOM}published")
        if video is None or not video.text:
            continue
        video_id = video.text.strip()
        if not VIDEO_ID.fullmatch(video_id):
            continue
        discovered.append({
            "video_id": video_id,
            "title": title.text.strip() if title is not None and title.text else video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "published_at": published.text.strip() if published is not None and published.text else None,
        })
    return discovered


def load_config(path: Path) -> dict:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        starter = {"max_new_videos_per_feed": 3, "channels": [], "playlists": []}
        path.write_text(json.dumps(starter, indent=2) + "\n", encoding="utf-8")
        return starter
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("YouTube feed config must be a JSON object")
    return value


def build_discovery(config: dict, fetcher=fetch_feed_video_urls) -> dict:
    limit = config.get("max_new_videos_per_feed", 3)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 20:
        raise ValueError("max_new_videos_per_feed must be an integer from 1 to 20")
    feeds, errors, videos, seen = [], [], [], set()
    for kind, key in (("channel", "channels"), ("playlist", "playlists")):
        items = config.get(key, [])
        if not isinstance(items, list):
            raise ValueError(f"{key} must be a list")
        for item in items:
            if not isinstance(item, dict):
                errors.append({"feed": str(item)[:120], "error": "feed entry must be an object"})
                continue
            url = feed_url_for(item, kind)
            name = str(item.get("name") or item.get("channel_id") or item.get("playlist_id") or "unnamed")[:120]
            if not url:
                errors.append({"feed": name, "error": "invalid or unsupported official YouTube feed configuration"})
                continue
            try:
                entries = fetcher(url, limit)
                feeds.append({"name": name, "kind": kind, "feed_url": url, "discovered_count": len(entries)})
                for row in entries:
                    if row["video_id"] in seen:
                        continue
                    seen.add(row["video_id"])
                    videos.append({**row, "feed_name": name, "status": "DISCOVERED_METADATA_ONLY",
                                   "caption_downloaded": False, "training_authorized": False})
            except (OSError, TimeoutError, urllib.error.URLError, ET.ParseError, ValueError) as exc:
                errors.append({"feed": name, "error": str(exc)[:300]})
    return {
        "schema": "dreamco.youtube_rss_discovery.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "feed_count": len(feeds),
        "video_count": len(videos),
        "error_count": len(errors),
        "feeds": feeds,
        "videos": videos,
        "errors": errors,
        "truth_boundary": "Metadata discovery only. No caption/media downloads, no source-text ingestion, and no training-rights inference.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--config", type=Path, default=Path("videos/youtube_feeds.json"))
    parser.add_argument("--output", type=Path, default=Path("evidence/youtube/rss_discovery.json"))
    args = parser.parse_args()
    root = args.root.resolve()
    config_path = args.config if args.config.is_absolute() else root / args.config
    output = args.output if args.output.is_absolute() else root / args.output
    result = build_discovery(load_config(config_path))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("feed_count", "video_count", "error_count", "truth_boundary")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
