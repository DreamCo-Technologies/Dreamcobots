"""Optional metadata/content adapters for user-selected Bootcamp sources.

All adapters use the Python standard library. Discovery does not imply permission
to train. Google Custom Search is an optional, sunset-sensitive discovery provider.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import ParseResult, urlparse

from buddy.bootcamp.source_registry import SourceKind, SourceRecord

MAX_METADATA_BYTES = 2 * 1024 * 1024
MAX_QUERY_CHARS = 512
DEFAULT_TIMEOUT_SECONDS = 15


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevent authenticated metadata requests from forwarding credentials on redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _parse_https_url(value: str, *, max_length: int = 2048) -> ParseResult | None:
    """Validate a discovery URL without resolving or requesting it."""
    if not isinstance(value, str) or not value or len(value) > max_length:
        return None
    if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value):
        return None
    try:
        parsed = urlparse(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            return None
        # Accessing port validates otherwise accepted malformed/out-of-range ports.
        if parsed.port is not None and parsed.port < 1:
            return None
    except ValueError:
        return None
    return parsed


def _provider_error_code(error: Any) -> int | str:
    """Expose only HTTP-like status codes, never provider-controlled error text."""
    code = error.get("code") if isinstance(error, dict) else None
    return code if type(code) is int and 100 <= code <= 599 else "unknown"


class SourceAdapterError(RuntimeError):
    """Raised when a selected source cannot be inspected safely."""


@dataclass(frozen=True)
class StagedSource:
    record: SourceRecord
    content: bytes


def _get_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    if _parse_https_url(url, max_length=16384) is None:
        raise SourceAdapterError("Only HTTPS metadata endpoints are allowed")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not 1 <= timeout <= 60
    ):
        raise ValueError("timeout must be between 1 and 60 seconds")
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "DreamCo-Bootcamp-SourceInspector/1.1",
            "Accept": "application/json",
            **(headers or {}),
        },
    )
    try:
        with urllib.request.build_opener(_NoRedirectHandler()).open(
            request, timeout=timeout
        ) as response:
            if response.status != 200:
                raise SourceAdapterError(f"Source returned HTTP {response.status}")
            content_type = response.headers.get("Content-Type", "").lower()
            if content_type and "json" not in content_type:
                raise SourceAdapterError("Source did not return JSON")
            body = response.read(MAX_METADATA_BYTES + 1)
            if len(body) > MAX_METADATA_BYTES:
                raise SourceAdapterError(
                    "Source metadata exceeds the 2 MiB response limit"
                )
            payload = json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SourceAdapterError(f"Source returned HTTP {exc.code}") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise SourceAdapterError(
            "Could not retrieve or parse source metadata"
        ) from None
    if not isinstance(payload, dict):
        raise SourceAdapterError("Source metadata must be a JSON object")
    return payload


def google_search_discovery(
    query: str,
    *,
    api_key: str | None = None,
    search_engine_id: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> list[dict[str, str]]:
    """Return validated discovery metadata only; never expose snippets as training data."""
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_CHARS:
        raise ValueError(f"query must contain 1 to {MAX_QUERY_CHARS} characters")
    key = api_key or os.environ.get("GOOGLE_CUSTOM_SEARCH_API_KEY")
    cx = search_engine_id or os.environ.get("GOOGLE_CUSTOM_SEARCH_ENGINE_ID")
    if not key or not cx:
        raise SourceAdapterError("Google Custom Search credentials are not configured")
    params = urllib.parse.urlencode(
        {"key": key, "cx": cx, "q": query.strip(), "num": 10}
    )
    payload = _get_json(
        "https://www.googleapis.com/customsearch/v1?" + params, timeout=timeout
    )
    if "error" in payload:
        code = _provider_error_code(payload.get("error"))
        raise SourceAdapterError(f"Google Custom Search provider error: {code}")
    items = payload.get("items", [])
    if not isinstance(items, list):
        raise SourceAdapterError("Google Custom Search items must be a list")
    output = []
    for item in items:
        if not isinstance(item, dict):
            continue
        link = str(item.get("link", "")).strip()
        if _parse_https_url(link) is None:
            continue
        output.append(
            {
                "kind": SourceKind.GOOGLE.value,
                "title": str(item.get("title", ""))[:500],
                "uri": link,
                "publisher": str(item.get("displayLink", ""))[:200],
                "use": "discovery_only",
                "notice": "Review the original publisher's rights; search snippets are not training data.",
            }
        )
    return output


def _post_json(
    url: str,
    *,
    headers: dict[str, str],
    body: dict[str, Any],
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    if _parse_https_url(url, max_length=16384) is None:
        raise SourceAdapterError("Only HTTPS metadata endpoints are allowed")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not 1 <= timeout <= 60
    ):
        raise ValueError("timeout must be between 1 and 60 seconds")
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "User-Agent": "DreamCo-Bootcamp-SourceInspector/1.1",
            "Accept": "application/json",
            "Content-Type": "application/json",
            **headers,
        },
    )
    try:
        with urllib.request.build_opener(_NoRedirectHandler()).open(
            request, timeout=timeout
        ) as response:
            if response.status != 200:
                raise SourceAdapterError(f"Source returned HTTP {response.status}")
            raw = response.read(MAX_METADATA_BYTES + 1)
            if len(raw) > MAX_METADATA_BYTES:
                raise SourceAdapterError(
                    "Source metadata exceeds the 2 MiB response limit"
                )
            payload = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SourceAdapterError(f"Source returned HTTP {exc.code}") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise SourceAdapterError(
            "Could not retrieve or parse source metadata"
        ) from None
    if not isinstance(payload, dict):
        raise SourceAdapterError("Source metadata must be a JSON object")
    return payload


def google_vertex_ai_search_discovery(
    query: str,
    *,
    project_id: str,
    location: str,
    data_store_id: str,
    access_token: str,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> list[dict[str, str]]:
    """Search an owner-configured Vertex AI Search corpus; this is not general web search."""
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_CHARS:
        raise ValueError(f"query must contain 1 to {MAX_QUERY_CHARS} characters")
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project_id or ""):
        raise ValueError("invalid Google Cloud project ID")
    if location not in {"global", "us", "eu"}:
        raise ValueError("Vertex AI Search location must be global, us, or eu")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{2,62}", data_store_id or ""):
        raise ValueError("invalid Vertex AI Search data store ID")
    if (
        not isinstance(access_token, str)
        or not access_token.strip()
        or len(access_token) > 8192
    ):
        raise SourceAdapterError("Google Cloud access token is not configured")
    host = (
        "discoveryengine.googleapis.com"
        if location == "global"
        else f"{location}-discoveryengine.googleapis.com"
    )
    endpoint = (
        f"https://{host}/v1/projects/{project_id}/locations/{location}"
        f"/collections/default_collection/dataStores/{data_store_id}/servingConfigs/default_search:search"
    )
    payload = _post_json(
        endpoint,
        headers={"Authorization": f"Bearer {access_token}"},
        body={"query": query.strip(), "pageSize": 10},
        timeout=timeout,
    )
    if "error" in payload:
        code = _provider_error_code(payload.get("error"))
        raise SourceAdapterError(f"Vertex AI Search provider error: {code}")
    results = payload.get("results", [])
    if not isinstance(results, list):
        raise SourceAdapterError("Vertex AI Search results must be a list")
    output = []
    for result in results:
        if not isinstance(result, dict):
            continue
        document = result.get("document") or {}
        if not isinstance(document, dict):
            continue
        derived = document.get("derivedStructData") or {}
        structured = document.get("structData") or {}
        if not isinstance(derived, dict) or not isinstance(structured, dict):
            continue
        uri = str(derived.get("link") or structured.get("url") or "").strip()
        parsed = _parse_https_url(uri)
        if parsed is None:
            continue
        title = str(
            derived.get("title") or structured.get("title") or document.get("id") or ""
        )[:500]
        output.append(
            {
                "kind": "google_vertex_ai_search",
                "title": title,
                "uri": uri,
                "publisher": parsed.netloc[:200],
                "use": "discovery_only",
                "notice": "Search is limited to the owner's configured Vertex AI Search corpus; review original-source rights.",
            }
        )
    return output


def huggingface_dataset_metadata(
    repo_id: str, *, token: str | None = None
) -> dict[str, Any]:
    """Inspect one exact Hub dataset repository; does not download dataset files."""
    if not isinstance(repo_id, str) or not repo_id.strip() or "/" not in repo_id:
        raise ValueError("repo_id must be an owner/dataset identifier")
    headers = {"Authorization": f"Bearer {token}"} if token else None
    encoded = urllib.parse.quote(repo_id, safe="/")
    payload = _get_json(
        f"https://huggingface.co/api/datasets/{encoded}", headers=headers
    )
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
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must not be empty")
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "prop": "extracts|revisions",
            "explaintext": "1",
            "exsectionformat": "plain",
            "rvprop": "ids|timestamp|user",
            "rvslots": "main",
            "titles": title,
        }
    )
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
    uri = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(
        page_title.replace(" ", "_")
    )
    now = datetime.now(UTC).isoformat()
    record = SourceRecord(
        source_id="wikipedia-"
        + hashlib.sha256((page_title + revision_id).encode()).hexdigest()[:16],
        kind=SourceKind.WIKIPEDIA,
        title=page_title,
        uri=uri,
        license_id="CC BY-SA 4.0",
        rights_basis="Wikipedia article text; verify revision and applicable terms",
        commercial_use=True,
        redistribution_allowed=True,
        attribution_text=f"{page_title}; contributor: {author}; revision: {revision_id}; {uri}",
        share_alike_required=True,
        permission_evidence=f"Wikimedia API revision {revision_id}",
        content_sha256=hashlib.sha256(content).hexdigest(),
        retrieved_at=now,
        owner_or_author=author,
        revision_id=revision_id,
        terms_reviewed_at="",
        share_alike_review_evidence="",
    )
    return StagedSource(record=record, content=content)


def import_local_source(
    path: str,
    *,
    source_id: str,
    title: str,
    uri: str,
    license_id: str,
    rights_basis: str,
    commercial_use: bool,
    redistribution_allowed: bool,
    permission_evidence: str,
    terms_reviewed_at: str,
    attribution_text: str = "",
    owner_or_author: str = "",
    revision_id: str = "",
    access_gated: bool = False,
    gated_access_approved: bool = False,
    share_alike_required: bool = False,
    share_alike_review_evidence: str = "",
) -> StagedSource:
    """Stage a user-supplied local file; rights are reviewed independently."""
    candidate = Path(path).expanduser().resolve()
    if not candidate.is_file():
        raise SourceAdapterError("Local source file does not exist")
    content = candidate.read_bytes()
    if not content:
        raise SourceAdapterError("Local source file is empty")
    record = SourceRecord(
        source_id=source_id,
        kind=SourceKind.OTHER,
        title=title,
        uri=uri,
        license_id=license_id,
        rights_basis=rights_basis,
        commercial_use=commercial_use,
        redistribution_allowed=redistribution_allowed,
        attribution_text=attribution_text,
        permission_evidence=permission_evidence,
        content_sha256=hashlib.sha256(content).hexdigest(),
        retrieved_at=datetime.now(UTC).isoformat(),
        terms_reviewed_at=terms_reviewed_at,
        owner_or_author=owner_or_author,
        revision_id=revision_id,
        access_gated=access_gated,
        gated_access_approved=gated_access_approved,
        share_alike_required=share_alike_required,
        share_alike_review_evidence=share_alike_review_evidence,
    )
    return StagedSource(record=record, content=content)
