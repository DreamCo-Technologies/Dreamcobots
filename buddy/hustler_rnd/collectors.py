"""Read-only, rate-limited research collectors. No scraping or write APIs."""
from __future__ import annotations

import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from threading import Lock
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any, Callable
from xml.etree import ElementTree
import re


class CollectorError(RuntimeError):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CollectorError("source_redirect_rejected")


class RateLimiter:
    def __init__(self, minimum_interval_seconds: float):
        self.minimum_interval_seconds = minimum_interval_seconds
        self._last = 0.0
        self._lock = Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            delay = self.minimum_interval_seconds - (now - self._last)
            if delay > 0:
                time.sleep(delay)
            self._last = time.monotonic()


class DailyQuotaBudget:
    """Atomic UTC-day request budget; failed API requests still consume quota."""

    def __init__(self, path: str | Path, daily_limit: int):
        if isinstance(daily_limit, bool) or not isinstance(daily_limit, int) or not 1 <= daily_limit <= 100:
            raise ValueError("YouTube search daily limit must be between 1 and 100")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.daily_limit = daily_limit
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS quota_usage (
                utc_day TEXT PRIMARY KEY, requests INTEGER NOT NULL CHECK(requests >= 0)
            )""")

    def reserve(self) -> int:
        day = datetime.now(timezone.utc).date().isoformat()
        with sqlite3.connect(self.path, timeout=10) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT requests FROM quota_usage WHERE utc_day=?", (day,)).fetchone()
            used = int(row[0]) if row else 0
            if used >= self.daily_limit:
                raise CollectorError("youtube_daily_search_budget_exhausted")
            used += 1
            db.execute("INSERT INTO quota_usage(utc_day,requests) VALUES(?,?) "
                       "ON CONFLICT(utc_day) DO UPDATE SET requests=excluded.requests", (day, used))
            return used


class ResearchCollectors:
    """Explicit-call collectors for approved read-only APIs only."""

    def __init__(self, opener: Callable[..., Any] | None = None,
                 source_authorizer: Callable[[str, Any], bool] | None = None):
        self._opener = opener or build_opener(_NoRedirect()).open
        self._source_authorizer = source_authorizer or (lambda source_id, authorization: False)
        self._ncbi_rate = RateLimiter(0.34 if os.environ.get("NCBI_API_KEY") else 0.35)
        self._chembl_rate = RateLimiter(1.0)
        self._youtube_rate = RateLimiter(1.0)
        daily_limit = int(os.environ.get("YOUTUBE_SEARCH_DAILY_BUDGET", "50"))
        quota_path = os.environ.get("YOUTUBE_QUOTA_DB", ".dreamco/hustler-rnd/youtube_quota.sqlite3")
        self._youtube_budget = DailyQuotaBudget(quota_path, daily_limit)

    def _require_source_authorization(self, source_id: str, authorization: Any) -> None:
        try:
            approved = self._source_authorizer(source_id, authorization) is True
        except Exception:
            approved = False
        if not approved:
            raise CollectorError("source_not_authorized_by_trusted_host:" + source_id)

    def _get_json(self, url: str, *, timeout: int = 15) -> dict[str, Any]:
        request = Request(url, headers={"Accept": "application/json", "User-Agent": "DreamCo-BuddyResearch/1.0"})
        try:
            with self._opener(request, timeout=timeout) as response:
                if int(response.status) != 200:
                    raise CollectorError("source_http_status_" + str(response.status))
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise CollectorError("source_response_exceeds_2mb_limit")
                payload = json.loads(raw.decode("utf-8"))
        except CollectorError:
            raise
        except Exception as exc:
            raise CollectorError("source_request_failed:" + type(exc).__name__) from None
        if not isinstance(payload, dict):
            raise CollectorError("source_response_not_object")
        return payload

    def pubmed_search(self, query: str, *, limit: int = 10, authorization: Any = None) -> dict[str, Any]:
        self._require_source_authorization("pubmed", authorization)
        if not os.environ.get("NCBI_EMAIL", "").strip():
            raise CollectorError("NCBI_EMAIL_required_by_policy")
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise ValueError("query must contain 1 to 500 characters")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("limit must be between 1 and 20")
        self._ncbi_rate.wait()
        params = {"db": "pubmed", "term": query, "retmode": "json", "retmax": limit,
                  "tool": "dreamco_buddy_hustler_rnd", "email": os.environ["NCBI_EMAIL"].strip()}
        if os.environ.get("NCBI_API_KEY"):
            params["api_key"] = os.environ["NCBI_API_KEY"].strip()
        payload = self._get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urlencode(params))
        result = payload.get("esearchresult", {})
        ids = result.get("idlist", [])
        if not isinstance(ids, list):
            raise CollectorError("pubmed_response_missing_idlist")
        return {"source_id": "pubmed", "query": query, "count": result.get("count"),
                "record_ids": ids, "retrieved_via": "NCBI E-utilities ESearch",
                "rights_status": "REVIEW_REQUIRED", "training_eligible": False}

    def ncbi_gene_search(self, query: str, *, limit: int = 10, authorization: Any = None) -> dict[str, Any]:
        self._require_source_authorization("ncbi_gene", authorization)
        if not os.environ.get("NCBI_EMAIL", "").strip():
            raise CollectorError("NCBI_EMAIL_required_by_policy")
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise ValueError("query must contain 1 to 500 characters")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("limit must be between 1 and 20")
        self._ncbi_rate.wait()
        params = {"db": "gene", "term": query, "retmode": "json", "retmax": limit,
                  "tool": "dreamco_buddy_hustler_rnd", "email": os.environ["NCBI_EMAIL"].strip()}
        if os.environ.get("NCBI_API_KEY"):
            params["api_key"] = os.environ["NCBI_API_KEY"].strip()
        payload = self._get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urlencode(params))
        result = payload.get("esearchresult", {})
        ids = result.get("idlist", [])
        if not isinstance(ids, list):
            raise CollectorError("ncbi_gene_response_missing_idlist")
        return {"source_id": "ncbi_gene", "query": query, "count": result.get("count"),
                "record_ids": ids, "retrieved_via": "NCBI E-utilities ESearch",
                "rights_status": "REVIEW_REQUIRED", "training_eligible": False}

    def pubmed_abstracts(self, record_ids: list[str], *, authorization: Any = None) -> dict[str, Any]:
        self._require_source_authorization("pubmed", authorization)
        if not os.environ.get("NCBI_EMAIL", "").strip():
            raise CollectorError("NCBI_EMAIL_required_by_policy")
        if not isinstance(record_ids, list) or not 1 <= len(record_ids) <= 20:
            raise ValueError("record_ids must contain 1 to 20 PubMed IDs")
        if any(not isinstance(value, str) or not value.isdigit() for value in record_ids):
            raise ValueError("PubMed record IDs must be numeric strings")
        self._ncbi_rate.wait()
        params = {"db": "pubmed", "id": ",".join(record_ids), "retmode": "xml",
                  "tool": "dreamco_buddy_hustler_rnd", "email": os.environ["NCBI_EMAIL"].strip()}
        if os.environ.get("NCBI_API_KEY"):
            params["api_key"] = os.environ["NCBI_API_KEY"].strip()
        request = Request("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urlencode(params),
                          headers={"Accept": "application/xml", "User-Agent": "DreamCo-BuddyResearch/1.0"})
        try:
            with self._opener(request, timeout=15) as response:
                if int(response.status) != 200:
                    raise CollectorError("pubmed_fetch_http_status_" + str(response.status))
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise CollectorError("pubmed_response_exceeds_2mb_limit")
            root = ElementTree.fromstring(raw)
        except CollectorError:
            raise
        except Exception as exc:
            raise CollectorError("pubmed_fetch_failed:" + type(exc).__name__) from None
        records = []
        for article in root.findall(".//PubmedArticle"):
            pmid = article.findtext(".//PMID") or ""
            title = "".join(article.find(".//ArticleTitle").itertext()) if article.find(".//ArticleTitle") is not None else ""
            abstract_parts = []
            for node in article.findall(".//Abstract/AbstractText"):
                label = node.attrib.get("Label", "")
                value = "".join(node.itertext()).strip()
                if value:
                    abstract_parts.append((label + ": " if label else "") + value)
            abstract = "\\n".join(abstract_parts)[:12000]
            records.append({"source_id": "pubmed", "record_id": pmid, "title": title[:1000],
                            "abstract": abstract, "finding": (title + "\\n" + abstract)[:3000],
                            "data_classification": "public", "rights_status": "REVIEW_REQUIRED",
                            "training_eligible": False})
        return {"source_id": "pubmed", "records": records,
                "rights_status": "REVIEW_REQUIRED", "training_eligible": False}

    def ncbi_gene_summaries(self, record_ids: list[str], *, authorization: Any = None) -> dict[str, Any]:
        self._require_source_authorization("ncbi_gene", authorization)
        if not os.environ.get("NCBI_EMAIL", "").strip():
            raise CollectorError("NCBI_EMAIL_required_by_policy")
        if not isinstance(record_ids, list) or not 1 <= len(record_ids) <= 20:
            raise ValueError("record_ids must contain 1 to 20 NCBI Gene IDs")
        if any(not isinstance(value, str) or not value.isdigit() for value in record_ids):
            raise ValueError("NCBI Gene record IDs must be numeric strings")
        self._ncbi_rate.wait()
        params = {"db": "gene", "id": ",".join(record_ids), "retmode": "json",
                  "tool": "dreamco_buddy_hustler_rnd", "email": os.environ["NCBI_EMAIL"].strip()}
        if os.environ.get("NCBI_API_KEY"):
            params["api_key"] = os.environ["NCBI_API_KEY"].strip()
        payload = self._get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urlencode(params))
        result = payload.get("result", {})
        uids = result.get("uids", [])
        if not isinstance(uids, list):
            raise CollectorError("ncbi_gene_summary_missing_uids")
        records = []
        for uid in uids:
            row = result.get(str(uid), {})
            if not isinstance(row, dict):
                continue
            symbol = str(row.get("name") or "")
            description = str(row.get("description") or "")
            organism_data = row.get("organism")
            organism = str(organism_data.get("scientificname") or "") if isinstance(organism_data, dict) else str(organism_data or "")
            finding = f"Gene record {uid}: {symbol}; {description}; organism: {organism}".strip()
            records.append({"source_id": "ncbi_gene", "record_id": str(uid),
                            "data_classification": "public", "rights_status": "REVIEW_REQUIRED",
                            "finding": finding[:3000], "gene_symbol": symbol,
                            "description": description[:1000], "organism": organism[:500]})
        return {"source_id": "ncbi_gene", "records": records,
                "rights_status": "REVIEW_REQUIRED", "training_eligible": False}

    def chembl_molecule_search(self, query: str, *, limit: int = 10, authorization: Any = None) -> dict[str, Any]:
        self._require_source_authorization("chembl", authorization)
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError("query must contain 1 to 200 characters")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("limit must be between 1 and 20")
        self._chembl_rate.wait()
        params = {"q": query, "limit": limit}
        payload = self._get_json("https://www.ebi.ac.uk/chembl/api/data/molecule/search.json?" + urlencode(params))
        molecules = payload.get("molecules", [])
        if not isinstance(molecules, list):
            raise CollectorError("chembl_response_missing_molecules")
        return {"source_id": "chembl", "query": query,
                "records": [{"source_id": "chembl",
                             "record_id": str(m.get("molecule_chembl_id") or ""),
                             "data_classification": "public", "rights_status": "REVIEW_REQUIRED",
                             "finding": f"ChEMBL molecule {m.get('molecule_chembl_id')}: {m.get('pref_name') or 'preferred name not supplied'}",
                             "molecule_chembl_id": m.get("molecule_chembl_id"),
                             "pref_name": m.get("pref_name")}
                            for m in molecules if isinstance(m, dict) and m.get("molecule_chembl_id")],
                "rights_status": "REVIEW_REQUIRED", "training_eligible": False}

    def chembl_activity_search(self, target_chembl_id: str, *, limit: int = 10,
                               authorization: Any = None) -> dict[str, Any]:
        self._require_source_authorization("chembl", authorization)
        if not isinstance(target_chembl_id, str) or not re.fullmatch(r"CHEMBL[0-9]+", target_chembl_id):
            raise ValueError("target_chembl_id must be a ChEMBL target identifier")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("limit must be between 1 and 20")
        self._chembl_rate.wait()
        params = {"target_chembl_id": target_chembl_id, "limit": limit}
        payload = self._get_json("https://www.ebi.ac.uk/chembl/api/data/activity.json?" + urlencode(params))
        activities = payload.get("activities", [])
        if not isinstance(activities, list):
            raise CollectorError("chembl_response_missing_activities")
        return {"source_id": "chembl", "target_chembl_id": target_chembl_id,
                "records": [{"source_id": "chembl", "record_id": str(row.get("activity_id") or ""),
                             "data_classification": "public", "rights_status": "REVIEW_REQUIRED",
                             "finding": f"Assay activity {row.get('activity_id')} for molecule {row.get('molecule_chembl_id')} against target {target_chembl_id}: {row.get('standard_type')} {row.get('standard_value')} {row.get('standard_units')}; pChEMBL {row.get('pchembl_value')}.",
                             "molecule_chembl_id": row.get("molecule_chembl_id"),
                             "assay_chembl_id": row.get("assay_chembl_id"),
                             "standard_type": row.get("standard_type"),
                             "standard_value": row.get("standard_value"),
                             "standard_units": row.get("standard_units"),
                             "pchembl_value": row.get("pchembl_value")}
                            for row in activities if isinstance(row, dict) and row.get("activity_id")],
                "interpretation": "assay records are context-specific observations, not clinical efficacy or validated binding claims",
                "rights_status": "REVIEW_REQUIRED", "training_eligible": False}

    def youtube_search(self, query: str, *, limit: int = 10, authorization: Any = None) -> dict[str, Any]:
        self._require_source_authorization("youtube_data_api", authorization)
        key = os.environ.get("YOUTUBE_API_KEY", "").strip()
        if not key:
            raise CollectorError("YOUTUBE_API_KEY_not_configured")
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError("query must contain 1 to 200 characters")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 25:
            raise ValueError("limit must be between 1 and 25")
        self._youtube_rate.wait()
        quota_used = self._youtube_budget.reserve()
        params = {"part": "snippet", "type": "video", "order": "viewCount",
                  "maxResults": limit, "q": query, "key": key}
        payload = self._get_json("https://www.googleapis.com/youtube/v3/search?" + urlencode(params))
        items = payload.get("items", [])
        if not isinstance(items, list):
            raise CollectorError("youtube_response_missing_items")
        return {"source_id": "youtube_data_api", "query": query,
                "records": [{"video_id": (x.get("id") or {}).get("videoId"),
                             "title": (x.get("snippet") or {}).get("title"),
                             "published_at": (x.get("snippet") or {}).get("publishedAt")}
                            for x in items if isinstance(x, dict)],
                "quota_used_today": quota_used, "quota_daily_budget": self._youtube_budget.daily_limit,
                "rights_status": "REVIEW_REQUIRED", "training_eligible": False}
