"""Download owner-approved human college titles so the bot courses can study them.

Reads config/human-college-approved-titles.json. A title is fetched only when it has
owner_approved: true and a license that allows commercial training. If the entry has a
sha256, the download must match it. Text is saved to each title's `path` under data/human_college/.
Run it where the network is open, such as a GitHub runner:  python tools/starter_model/fetch_college_titles.py
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/starter_model"))
from build_corpus import SECRET  # noqa: E402
from courses import COLLEGE_TITLES, TRAINABLE  # noqa: E402

MAX_BYTES = 20_000_000


def to_text(raw: bytes, content_type: str) -> str:
    text = raw.decode("utf-8", errors="replace")
    if "html" in content_type or text.lstrip().lower().startswith(("<!doctype", "<html")):
        text = re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", text)
        text = html.unescape(re.sub(r"(?s)<[^>]+>", " ", text))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", text)).strip()


def fetch(titles_path: Path = COLLEGE_TITLES) -> list[dict]:
    results = []
    for title in json.loads(titles_path.read_text())["titles"]:
        name = title.get("id", "?")
        if not title.get("owner_approved"):
            results.append({"id": name, "result": "skipped: not approved by the owner"})
            continue
        if title.get("license") not in TRAINABLE:
            results.append({"id": name, "result": f"skipped: license {title.get('license')!r} doesn't allow commercial training"})
            continue
        path = ROOT / title["path"]
        if not path.resolve().is_relative_to((ROOT / "data/human_college").resolve()):
            results.append({"id": name, "result": "refused: path must be under data/human_college/"})
            continue
        with urllib.request.urlopen(title["url"], timeout=60) as response:
            raw = response.read(MAX_BYTES + 1)
            kind = response.headers.get("Content-Type", "") if hasattr(response, "headers") and response.headers else ""
        if len(raw) > MAX_BYTES:
            results.append({"id": name, "result": "refused: larger than 20 MB"})
            continue
        digest = hashlib.sha256(raw).hexdigest()
        if title.get("sha256") and title["sha256"] != digest:
            results.append({"id": name, "result": "refused: the download doesn't match the approved sha256"})
            continue
        text = to_text(raw, kind)
        if SECRET.search(text):
            results.append({"id": name, "result": "refused: secret-like text found"})
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"Source: {title.get('title', name)}. {title.get('attribution', '')} License: {title['license']}. {title['url']}\n\n{text}\n", encoding="utf-8")
        results.append({"id": name, "result": "saved", "sha256": digest, "bytes": len(text)})
    return results


if __name__ == "__main__":
    for row in fetch():
        print(json.dumps(row))
