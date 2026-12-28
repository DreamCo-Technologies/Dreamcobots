"""Rights-aware, bounded RSS/Atom discovery for Buddy's continuous-learning pipeline.

This module discovers source metadata and candidate text only. It never grants
training rights, writes the training vault, calls an LLM, executes source code,
or updates model weights. Promotion must use the existing rights review and
five-prerequisite training authorization systems.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "dreamco.buddy.ingestion_candidates.v1"
MAX_RESPONSE_BYTES = 2_000_000
MAX_ITEMS_PER_FEED = 50
MAX_TEXT_CHARS = 12_000
USER_AGENT = "DreamCo-Buddy-ResearchDiscovery/1.0 (+https://github.com/DreamCo-Technologies/Dreamcobots)"


class IngestionError(ValueError):
    """Raised when a feed is invalid or violates discovery policy."""


def _safe_feed_url(value: str, allowed_hosts: set[str]) -> str:
    parsed = urllib.parse.urlsplit(value)
    host = (parsed.hostname or "").lower().rstrip(".")
    if (parsed.scheme != "https" or not host or parsed.username or parsed.password
            or parsed.port not in (None, 443) or host not in allowed_hosts
            or parsed.fragment):
        raise IngestionError("feed URL must be HTTPS on an explicitly allowed host")
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise IngestionError("feed host DNS resolution failed") from exc
    for item in addresses:
        ip = item[4][0]
        import ipaddress
        parsed_ip = ipaddress.ip_address(ip)
        if not parsed_ip.is_global:
            raise IngestionError("feed host resolved to a non-public network address")
    return value


def _text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return " ".join("".join(node.itertext()).split())[:MAX_TEXT_CHARS]


def _first_text(node: ET.Element, names: tuple[str, ...]) -> str:
    for name in names:
        found = node.find(name)
        if found is not None:
            value = _text(found)
            if value:
                return value
    return ""


def parse_feed(xml_data: bytes, *, source_id: str, topic: str,
               feed_url: str, fetched_at: str | None = None) -> list[dict[str, Any]]:
    if not xml_data or len(xml_data) > MAX_RESPONSE_BYTES:
        raise IngestionError("feed is empty or exceeds the response-size limit")
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as exc:
        raise IngestionError("feed XML is malformed") from exc

    entries = root.findall("{http://www.w3.org/2005/Atom}entry")
    if not entries:
        channel = root.find("channel")
        entries = channel.findall("item") if channel is not None else []
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in entries[:MAX_ITEMS_PER_FEED]:
        title = _first_text(entry, ("{http://www.w3.org/2005/Atom}title", "title"))
        link_node = entry.find("{http://www.w3.org/2005/Atom}link")
        link = (link_node.attrib.get("href", "") if link_node is not None
                else _first_text(entry, ("link",)))
        summary = _first_text(entry, (
            "{http://www.w3.org/2005/Atom}summary",
            "{http://www.w3.org/2005/Atom}content", "description", "summary"
        ))
        if not title or not link:
            continue
        parsed_link = urllib.parse.urlsplit(link)
        if parsed_link.scheme != "https" or not parsed_link.hostname:
            continue
        digest = hashlib.sha256((source_id + "\n" + link).encode()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        records.append({
            "candidate_id": digest,
            "source_id": source_id,
            "topic": topic,
            "title": title[:500],
            "summary_candidate": summary,
            "source_url": link,
            "feed_url": feed_url,
            "fetched_at": fetched_at or datetime.now(timezone.utc).isoformat(),
            "content_sha256": hashlib.sha256(summary.encode()).hexdigest(),
            "rights_status": "REVIEW_REQUIRED",
            "training_eligible": False,
            "privacy_review": "PENDING",
            "human_review_required": True,
            "execution_allowed": False,
            "promotion_blockers": [
                "ITEM_LEVEL_LICENSE_AND_TRAINING_PERMISSION_UNVERIFIED",
                "PRIVACY_AND_PROVENANCE_REVIEW_PENDING",
                "INDEPENDENT_QUALITY_AND_CONTAMINATION_CHECK_REQUIRED"
            ]
        })
    return records


def fetch_feed(*, source_id: str, topic: str, url: str,
               allowed_hosts: set[str], timeout_seconds: int = 15) -> list[dict[str, Any]]:
    if not 1 <= timeout_seconds <= 30:
        raise IngestionError("timeout_seconds must be between 1 and 30")
    safe_url = _safe_feed_url(url, allowed_hosts)
    request = urllib.request.Request(safe_url, headers={
        "User-Agent": USER_AGENT, "Accept": "application/atom+xml, application/rss+xml, application/xml"
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            if response.status != 200:
                raise IngestionError(f"feed returned HTTP {response.status}")
            final_url = response.geturl()
            if _safe_feed_url(final_url, allowed_hosts) != safe_url:
                raise IngestionError("feed redirects are not accepted")
            data = response.read(MAX_RESPONSE_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise IngestionError("feed retrieval failed") from exc
    return parse_feed(data, source_id=source_id, topic=topic, feed_url=safe_url)


def write_candidates(records: list[dict[str, Any]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feed-config", type=Path, required=True)
    parser.add_argument("--out-jsonl", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.feed_config.read_text(encoding="utf-8"))
    if config.get("schema") != "dreamco.buddy.feed_sources.v1":
        raise IngestionError("unsupported feed source registry schema")
    allowed = set(config.get("allowed_hosts", []))
    sources = config.get("sources", [])
    if not allowed or not isinstance(sources, list):
        raise IngestionError("feed registry must declare allowed_hosts and sources")
    candidates: list[dict[str, Any]] = []
    for source in sources:
        if source.get("enabled") is not True:
            continue
        candidates.extend(fetch_feed(
            source_id=source["source_id"], topic=source["topic"],
            url=source["url"], allowed_hosts=allowed
        ))
        time.sleep(0.2)
    write_candidates(candidates, args.out_jsonl)
    print(json.dumps({"discovered_candidates": len(candidates),
                      "training_eligible": 0, "schema": SCHEMA}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
