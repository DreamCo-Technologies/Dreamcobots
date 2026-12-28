"""Optional metadata/content adapters for user-selected Bootcamp sources.

All adapters use the Python standard library. They are invoked only when a user
selects a provider. Discovery does not imply permission to train.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from buddy.bootcamp.source_registry import SourceKind, SourceRecord


class SourceAdapterError(RuntimeError):
    """Raised when a selected source cannot be inspected safely."""


@dataclass(frozen=True)
class StagedSource:
    record: SourceRecord
    content: bytes


def _get_json(url: str, *, headers: dict[str, str] | None = None,
              timeout: int = 20) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "User-Agent": "DreamCo-Bootcamp-SourceInspector/1.0",
        "Accept": "application/json",
        **(headers or {}),
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise SourceAdapterError(f"Source returned HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SourceAdapterError("Could not retrieve or parse source metadata") from exc
    if not isinstance(payload, dict):
        raise SourceAdapterError("Source metadata must be a JSON object")
    return payload


def google_search_discovery(query: str, *, api_key: str | None = None,
                            search_engine_id: str | None = None) -> list[dict[str, str]]:
    """Return discovery metadata only; never return search snippets as training data."""
    key = api_key or os.environ.get("GOOGLE_CUSTOM_SEARCH_API_KEY")
    cx = search_engine_id or os.environ.get("GOOGLE_CUSTOM_SEARCH_ENGINE_ID")
    if not key or not cx:
        raise SourceAdapterError("Google Custom Search credentials are not configured")
    if not query.strip():
        raise ValueError("query must not be empty")
    params = urllib.parse.urlencode({"key": key, "cx": cx, "q": query, "num": 10})
    payload = _get_json("https://www.googleapis.com/customsearch/v1?" + params)
    output = []
    for item in payload.get("items", []):
        output.append({
            "kind": SourceKind.GOOGLE.value,
            "title": str(item.get("title", "")),
            "uri": str(item.get("link", "")),
            "publisher": str(item.get("displayLink", "")),
            "use": "discovery_only",
            "notice": "Review the original publisher's rights; search snippets are not training data.",
        })
    return output


def huggingface_dataset_metadata(repo_id: str, *, token: str | None = None) -> dict[str, Any]:
    """Inspect one exact Hub dataset repository; does not download dataset files."""
    if not repo_id.strip() or "/" not in repo_id:
        raise ValueError("repo_id must be an owner/dataset identifier")
    headers = {"Authorization": f"Bearer {token}"} if token else None
    encoded = urllib.parse.quote(repo_id, safe="/")
    payload = _get_json(f"https://huggingface.co/api/datasets/{encoded}", headers=headers)
    card = payload.get("cardData") or {}
    return {
        "kind": SourceKind.HUGGING_FACE.value,
        "repo_id": repo_id,
        "revision": payload.get("sha"),
        "license": card.get("license"),
        "gated": payload.get("gated", False),
        "private": payload.get("private", False),
        "tags": payload.get("tags", []),
        "use": "training_candidate",
        "notice": "Review this dataset revision, card, asset rights, and gated terms before staging.",
    }


def wikipedia_article(title: str) -> StagedSource:
    """Fetch a Wikipedia article revision with attribution metadata for local review."""
    if not title.strip():
        raise ValueError("title must not be empty")
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "prop": "extracts|revisions",
        "explaintext": "1", "exsectionformat": "plain", "rvprop": "ids|timestamp|user",
        "rvslots": "main", "titles": title,
    })
    payload = _get_json("https://en.wikipedia.org/w/api.php?" + params)
    pages = payload.get("query", {}).get("pages", {})
    page = next(iter(pages.values()), None)
    if not page or "missing" in page:
        raise SourceAdapterError(f"Wikipedia page not found: {title}")
    revisions = page.get("revisions") or []
    revision = revisions[0] if revisions else {}
    content = str(page.get("extract", "")).encode("utf-8")
    if not content:
        raise SourceAdapterError("Wikipedia article has no extractable text")
    page_title = str(page.get("title", title))
    revision_id = str(revision.get("revid", ""))
    author = str(revision.get("user", ""))
    uri = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page_title.replace(" ", "_"))
    now = datetime.now(timezone.utc).isoformat()
    record = SourceRecord(
        source_id="wikipedia-" + hashlib.sha256((page_title + revision_id).encode()).hexdigest()[:16],
        kind=SourceKind.WIKIPEDIA, title=page_title, uri=uri,
        license_id="CC BY-SA 4.0", rights_basis="Wikipedia article text; verify revision and applicable terms",
        commercial_use=True, redistribution_allowed=True,
        attribution_text=f"{page_title}; contributor: {author}; revision: {revision_id}; {uri}",
        share_alike_required=True, permission_evidence=f"Wikimedia API revision {revision_id}",
        content_sha256=hashlib.sha256(content).hexdigest(),
        retrieved_at=now, owner_or_author=author, revision_id=revision_id,
        terms_reviewed_at="", share_alike_review_evidence="",
    )
    return StagedSource(record=record, content=content)


def import_local_source(path: str, *, source_id: str, title: str, uri: str,
                        license_id: str, rights_basis: str,
                        commercial_use: bool, redistribution_allowed: bool,
                        permission_evidence: str, terms_reviewed_at: str,
                        attribution_text: str = "", owner_or_author: str = "",
                        revision_id: str = "", access_gated: bool = False,
                        gated_access_approved: bool = False,
                        share_alike_required: bool = False,
                        share_alike_review_evidence: str = "") -> StagedSource:
    """Stage a user-supplied local file; rights are still reviewed independently."""
    candidate = Path(path).expanduser().resolve()
    if not candidate.is_file():
        raise SourceAdapterError("Local source file does not exist")
    content = candidate.read_bytes()
    if not content:
        raise SourceAdapterError("Local source file is empty")
    record = SourceRecord(
        source_id=source_id, kind=SourceKind.OTHER, title=title, uri=uri,
        license_id=license_id, rights_basis=rights_basis,
        commercial_use=commercial_use, redistribution_allowed=redistribution_allowed,
        attribution_text=attribution_text, permission_evidence=permission_evidence,
        content_sha256=hashlib.sha256(content).hexdigest(),
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        terms_reviewed_at=terms_reviewed_at, owner_or_author=owner_or_author,
        revision_id=revision_id, access_gated=access_gated,
        gated_access_approved=gated_access_approved,
        share_alike_required=share_alike_required,
        share_alike_review_evidence=share_alike_review_evidence,
    )
    return StagedSource(record=record, content=content)
