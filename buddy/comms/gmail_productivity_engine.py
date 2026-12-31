#!/usr/bin/env python3
"""Governed Gmail productivity worker for Buddy.

This module is a library/worker component, not a second HTTP server. It uses
Gmail REST through an injected OAuth token provider, never sends or deletes
mail, and requires explicit capability grants for every mailbox mutation.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import logging
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import parseaddr
from enum import Enum
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Protocol

_LOGGER = logging.getLogger(__name__)


class HistoryCursorExpired(RuntimeError):
    """Gmail no longer retains the requested history cursor."""


GMAIL_READONLY = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL_COMPOSE = "https://www.googleapis.com/auth/gmail.compose"
GMAIL_MODIFY = "https://www.googleapis.com/auth/gmail.modify"
MAX_THREAD_CHARS = 48_000
MAX_MESSAGES_PER_THREAD = 30
MAX_PAGE_SIZE = 100


class GmailIntent(str, Enum):
    ACTION_REQUIRED = "Action-Required"
    SCHEDULING = "Scheduling"
    INVOICES_RECEIPTS = "Invoices-Receipts"
    LEADS = "Leads"
    WAITING_ON = "Waiting-On"
    NEWSLETTER = "Newsletter"
    PERSONAL = "Personal"
    SPAM_RISK = "Spam-Risk"
    NEEDS_REVIEW = "Needs-Review"


@dataclass(frozen=True)
class GmailCapabilities:
    """Capabilities are explicit owner grants, not inferred from OAuth tokens."""

    read_content: bool = False
    create_drafts: bool = False
    manage_labels: bool = False
    archive: bool = False
    mark_read: bool = False
    source_purpose: str = "productivity"

    def __post_init__(self) -> None:
        if self.source_purpose not in {"productivity", "github_alert_index"}:
            raise ValueError("unsupported Gmail source purpose")
        if self.source_purpose == "github_alert_index" and any(
            (
                self.read_content,
                self.create_drafts,
                self.manage_labels,
                self.archive,
                self.mark_read,
            )
        ):
            raise ValueError(
                "GitHub alert-index Gmail access is metadata-only and read-only"
            )


@dataclass(frozen=True)
class GmailActionItem:
    summary: str
    due_date: str | None = None
    amount: str | None = None
    currency: str | None = None


@dataclass(frozen=True)
class GmailAnalysis:
    intent: GmailIntent
    executive_summary: str
    action_items: tuple[GmailActionItem, ...] = ()
    suggested_reply: str | None = None
    confidence: float = 0.0
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class GmailTriageResult:
    thread_id: str
    latest_message_id: str
    intent: GmailIntent
    executive_summary: str
    action_items: tuple[GmailActionItem, ...]
    draft_id: str | None
    labels_applied: tuple[str, ...]
    archive_proposed: bool
    requires_owner_approval: bool
    audit_sha256: str


class GmailAPIError(RuntimeError):
    pass


class GmailTransport(Protocol):
    def list_threads(
        self, *, query: str, page_token: str | None = None, page_size: int = 100
    ) -> Mapping[str, Any]: ...
    def get_thread(
        self, thread_id: str, *, metadata_only: bool = False
    ) -> Mapping[str, Any]: ...
    def ensure_label(self, name: str) -> str: ...
    def modify_thread(
        self, thread_id: str, *, add_labels: list[str], remove_labels: list[str]
    ) -> None: ...
    def create_draft(
        self,
        *,
        thread_id: str,
        to_addr: str,
        subject: str,
        body: str,
        in_reply_to: str | None,
    ) -> str: ...


class Analyzer(Protocol):
    def analyze(
        self, *, subject: str, sender: str, thread_text: str, persona: str
    ) -> Mapping[str, Any]: ...


class StateStore(Protocol):
    def already_processed(self, thread_id: str, latest_message_id: str) -> bool: ...
    def claim_processing(self, thread_id: str, latest_message_id: str) -> bool: ...
    def complete_processing(
        self, thread_id: str, latest_message_id: str, result: Mapping[str, Any]
    ) -> None: ...
    def mark_processing_unknown(
        self, thread_id: str, latest_message_id: str
    ) -> None: ...


class GmailRESTClient:
    """Small Gmail v1 REST client. There is intentionally no send/delete method."""

    def __init__(
        self,
        token_provider: Callable[[], str],
        granted_scopes: set[str],
        *,
        timeout_seconds: float = 20.0,
        opener: Callable[..., Any] = urllib.request.urlopen,
    ) -> None:
        self._token_provider = token_provider
        self._scopes = frozenset(granted_scopes)
        self._timeout = timeout_seconds
        self._opener = opener

    def _require(self, *scopes: str) -> None:
        if not any(scope in self._scopes for scope in scopes):
            raise PermissionError(
                "required Gmail OAuth capability has not been granted"
            )

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = "https://gmail.googleapis.com/gmail/v1/users/me/" + path.lstrip("/")
        if query:
            url += "?" + urllib.parse.urlencode(
                {k: v for k, v in query.items() if v is not None}
            )
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=payload,
            method=method,
            headers={
                "Authorization": "Bearer " + self._token_provider(),
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        try:
            with self._opener(request, timeout=self._timeout) as response:
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise GmailAPIError("Gmail API response exceeded size limit")
                return json.loads(raw.decode("utf-8")) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read(4096).decode("utf-8", "replace")
            raise GmailAPIError(f"Gmail API HTTP {exc.code}: {detail[:1000]}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise GmailAPIError("Gmail API request failed") from exc

    def list_threads(
        self, *, query: str, page_token: str | None = None, page_size: int = 100
    ) -> Mapping[str, Any]:
        self._require(GMAIL_READONLY, GMAIL_MODIFY)
        return self._request(
            "GET",
            "threads",
            query={
                "q": query,
                "pageToken": page_token,
                "maxResults": min(max(page_size, 1), MAX_PAGE_SIZE),
            },
        )

    def get_thread(
        self, thread_id: str, *, metadata_only: bool = False
    ) -> Mapping[str, Any]:
        self._require(GMAIL_READONLY, GMAIL_MODIFY)
        fmt = "metadata" if metadata_only else "full"
        return self._request(
            "GET",
            "threads/" + urllib.parse.quote(thread_id, safe=""),
            query={"format": fmt},
        )

    def ensure_label(self, name: str) -> str:
        self._require(GMAIL_MODIFY)
        safe = _validate_label(name)
        labels = self._request("GET", "labels").get("labels", [])
        for label in labels:
            if label.get("name") == safe:
                return str(label["id"])
        created = self._request(
            "POST",
            "labels",
            body={
                "name": safe,
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        )
        return str(created["id"])

    def modify_thread(
        self, thread_id: str, *, add_labels: list[str], remove_labels: list[str]
    ) -> None:
        self._require(GMAIL_MODIFY)
        if any(x not in {"INBOX", "UNREAD"} for x in remove_labels):
            raise PermissionError(
                "only INBOX and UNREAD may be removed; trash/delete is unsupported"
            )
        self._request(
            "POST",
            "threads/" + urllib.parse.quote(thread_id, safe="") + "/modify",
            body={"addLabelIds": add_labels, "removeLabelIds": remove_labels},
        )

    def create_draft(
        self,
        *,
        thread_id: str,
        to_addr: str,
        subject: str,
        body: str,
        in_reply_to: str | None,
    ) -> str:
        self._require(GMAIL_COMPOSE, GMAIL_MODIFY)
        raw = build_rfc2822_raw(to_addr, subject, body, in_reply_to)
        created = self._request(
            "POST", "drafts", body={"message": {"threadId": thread_id, "raw": raw}}
        )
        return str(created["id"])

    def watch(
        self, topic_name: str, *, label_ids: list[str] | None = None
    ) -> Mapping[str, Any]:
        self._require(GMAIL_READONLY, GMAIL_MODIFY)
        if not re.fullmatch(
            r"projects/[A-Za-z0-9._:-]+/topics/[A-Za-z0-9._:-]+", topic_name
        ):
            raise ValueError("topic_name must be a fully qualified Pub/Sub topic")
        body: dict[str, Any] = {"topicName": topic_name}
        if label_ids:
            body.update({"labelIds": label_ids, "labelFilterBehavior": "include"})
        return self._request("POST", "watch", body=body)

    def history_list(
        self,
        start_history_id: str,
        *,
        page_token: str | None = None,
        max_results: int = 100,
    ) -> Mapping[str, Any]:
        """Return one bounded Gmail history page; callers must paginate before advancing cursors."""
        self._require(GMAIL_READONLY, GMAIL_MODIFY)
        if not re.fullmatch(r"[0-9]{1,32}", str(start_history_id)):
            raise ValueError("start_history_id must be a Gmail history ID")
        try:
            return self._request(
                "GET",
                "history",
                query={
                    "startHistoryId": str(start_history_id),
                    "pageToken": page_token,
                    "maxResults": min(max(int(max_results), 1), 500),
                },
            )
        except GmailAPIError as exc:
            if "Gmail API HTTP 404" in str(exc):
                raise HistoryCursorExpired(
                    "Gmail history cursor expired; perform a bounded full sync."
                ) from exc
            raise


class _TextOnlyHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._hidden_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self._hidden_depth:
            self._hidden_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth and data.strip():
            self.parts.append(data.strip())


def _decode_part(data: str) -> str:
    try:
        padded = data + "=" * (-len(data) % 4)
        return base64.urlsafe_b64decode(padded.encode("ascii")).decode(
            "utf-8", "replace"
        )
    except (ValueError, UnicodeError):
        return ""


def _extract_body(payload: Mapping[str, Any], budget: int) -> str:
    """Extract text/plain first; never fetch attachments or execute embedded content."""
    plain: list[str] = []
    html_parts: list[str] = []
    stack = [payload]
    while stack and budget > 0:
        part = stack.pop()
        mime = str(part.get("mimeType", "")).lower()
        filename = str(part.get("filename", "") or "")
        if filename:
            continue
        body = part.get("body") or {}
        data = body.get("data") if isinstance(body, Mapping) else None
        if isinstance(data, str) and mime in {"text/plain", "text/html"}:
            decoded = _decode_part(data)[:budget]
            if mime == "text/plain":
                plain.append(decoded)
            else:
                parser = _TextOnlyHTML()
                try:
                    parser.feed(decoded)
                    html_parts.append(" ".join(parser.parts))
                except (AssertionError, ValueError) as error:
                    _LOGGER.debug(
                        "Skipped malformed HTML part: %s", type(error).__name__
                    )
            budget -= len(decoded)
        children = part.get("parts", [])
        if isinstance(children, list):
            stack.extend(x for x in children if isinstance(x, Mapping))
    text = "\n".join(plain if plain else html_parts)
    return html.unescape(text)[:MAX_THREAD_CHARS]


def _headers(message: Mapping[str, Any]) -> dict[str, str]:
    payload = message.get("payload") or {}
    headers = payload.get("headers", []) if isinstance(payload, Mapping) else []
    return {
        str(h.get("name", "")).lower(): str(h.get("value", ""))[:2000]
        for h in headers
        if isinstance(h, Mapping)
    }


def _validate_label(name: str) -> str:
    if not isinstance(name, str) or not re.fullmatch(
        r"Buddy/[A-Za-z0-9][A-Za-z0-9 _-]{0,70}", name
    ):
        raise ValueError("invalid Buddy label name")
    return name


def build_rfc2822_raw(
    to_addr: str, subject: str, body: str, in_reply_to: str | None = None
) -> str:
    address = parseaddr(to_addr)[1]
    if (
        not address
        or address != to_addr.strip()
        or any(c in to_addr for c in "\r\n")
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address)
    ):
        raise ValueError("reply recipient must be one validated email address")
    try:
        parsed = Address(addr_spec=address)
    except (ValueError, HeaderParseError, IndexError) as exc:
        raise ValueError("reply recipient must be one validated email address") from exc
    if not parsed.username or not parsed.domain:
        raise ValueError("reply recipient must be one validated email address")
    if any(c in subject for c in "\r\n") or not subject.strip():
        raise ValueError("invalid email subject")
    if not body.strip() or len(body) > 20000:
        raise ValueError("draft body must contain 1-20000 characters")
    msg = EmailMessage()
    msg["To"] = address
    msg["Subject"] = subject if subject.lower().startswith("re:") else "Re: " + subject
    if in_reply_to:
        if "\r" in in_reply_to or "\n" in in_reply_to or len(in_reply_to) > 998:
            raise ValueError("invalid In-Reply-To header")
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii").rstrip("=")


class SQLiteGmailStateStore:
    """Durable idempotency ledger; stores only IDs and content-free outcomes."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(Path(path).expanduser())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS gmail_processed (
                thread_id TEXT NOT NULL, latest_message_id TEXT NOT NULL,
                outcome_sha256 TEXT NOT NULL, processed_at TEXT NOT NULL,
                PRIMARY KEY(thread_id, latest_message_id))"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS gmail_processing (
                thread_id TEXT NOT NULL, latest_message_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('processing','completed','unknown')),
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                PRIMARY KEY(thread_id, latest_message_id))"""
            )

    def already_processed(self, thread_id: str, latest_message_id: str) -> bool:
        with sqlite3.connect(self.path) as db:
            return (
                db.execute(
                    "SELECT 1 FROM gmail_processed WHERE thread_id=? AND latest_message_id=?",
                    (thread_id, latest_message_id),
                ).fetchone()
                is not None
            )

    def record_processed(
        self, thread_id: str, latest_message_id: str, result: Mapping[str, Any]
    ) -> None:
        safe = json.dumps(result, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(safe.encode()).hexdigest()
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT OR IGNORE INTO gmail_processed VALUES(?,?,?,?)",
                (
                    thread_id,
                    latest_message_id,
                    digest,
                    datetime.now(UTC).isoformat(),
                ),
            )

    def claim_processing(self, thread_id: str, latest_message_id: str) -> bool:
        now = datetime.now(UTC).isoformat()
        try:
            with sqlite3.connect(self.path, timeout=30) as db:
                db.execute("PRAGMA busy_timeout=30000")
                db.execute(
                    "INSERT INTO gmail_processing VALUES(?,?, 'processing', ?, ?)",
                    (thread_id, latest_message_id, now, now),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def complete_processing(
        self, thread_id: str, latest_message_id: str, result: Mapping[str, Any]
    ) -> None:
        safe = json.dumps(result, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(safe.encode()).hexdigest()
        now = datetime.now(UTC).isoformat()
        with sqlite3.connect(self.path, timeout=30) as db:
            cursor = db.execute(
                "UPDATE gmail_processing SET status='completed', updated_at=? "
                "WHERE thread_id=? AND latest_message_id=? AND status='processing'",
                (now, thread_id, latest_message_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Gmail processing claim was lost before completion")
            db.execute(
                "INSERT OR IGNORE INTO gmail_processed VALUES(?,?,?,?)",
                (thread_id, latest_message_id, digest, now),
            )

    def mark_processing_unknown(self, thread_id: str, latest_message_id: str) -> None:
        with sqlite3.connect(self.path, timeout=30) as db:
            db.execute(
                "UPDATE gmail_processing SET status='unknown', updated_at=? "
                "WHERE thread_id=? AND latest_message_id=? AND status='processing'",
                (datetime.now(UTC).isoformat(), thread_id, latest_message_id),
            )


@dataclass
class GmailProductivityEngine:
    gmail: GmailTransport
    analyzer: Analyzer
    state: StateStore
    capabilities: GmailCapabilities
    authorize: Callable[[str, str, str], bool]
    persona_resolver: Callable[[str, str], str]
    auto_label: bool = False
    max_thread_messages: int = MAX_MESSAGES_PER_THREAD

    def process_thread(
        self, thread_id: str, *, context: str = "personal"
    ) -> GmailTriageResult:
        if (
            not self.capabilities.read_content
            or self.capabilities.source_purpose != "productivity"
        ):
            raise PermissionError(
                "owner-authorized productivity content access is required"
            )
        thread = self.gmail.get_thread(thread_id)
        messages = thread.get("messages", [])
        if not isinstance(messages, list) or not messages:
            raise ValueError("Gmail thread is empty")
        messages = messages[
            -min(max(self.max_thread_messages, 1), MAX_MESSAGES_PER_THREAD) :
        ]
        latest = messages[-1]
        latest_id = str(latest.get("id", ""))
        if not latest_id:
            raise ValueError("latest Gmail message has no stable ID")
        if not self.state.claim_processing(thread_id, latest_id):
            raise ValueError(
                "thread revision is already processed, in progress, or requires manual recovery"
            )
        try:
            return self._process_claimed_thread(
                thread_id, context, messages, latest, latest_id
            )
        except Exception:
            # A provider side effect may have succeeded before an exception. Keep
            # the revision blocked for manual reconciliation rather than retrying
            # and creating duplicate drafts or label mutations.
            self.state.mark_processing_unknown(thread_id, latest_id)
            raise

    def _process_claimed_thread(
        self,
        thread_id: str,
        context: str,
        messages: list[Any],
        latest: Mapping[str, Any],
        latest_id: str,
    ) -> GmailTriageResult:
        latest_headers = _headers(latest)
        subject = latest_headers.get("subject", "(No Subject)")[:500]
        sender = parseaddr(latest_headers.get("from", ""))[1]
        if not sender:
            raise ValueError("latest sender address could not be validated")
        transcript: list[str] = []
        remaining = MAX_THREAD_CHARS
        for message in messages:
            headers = _headers(message)
            body = _extract_body(message.get("payload") or {}, remaining)
            remaining -= len(body)
            transcript.append(
                "From: "
                + parseaddr(headers.get("from", ""))[1]
                + "\nDate: "
                + headers.get("date", "")[:100]
                + "\nBody:\n"
                + body
            )
        persona = self.persona_resolver(context, thread_id)
        analysis_raw = self.analyzer.analyze(
            subject=subject,
            sender=sender,
            thread_text="\n---\n".join(transcript),
            persona=persona,
        )
        analysis = _validate_analysis(analysis_raw)
        labels: list[str] = []
        if self.auto_label and self.capabilities.manage_labels:
            label_name = _validate_label("Buddy/" + analysis.intent.value)
            if self.authorize("label", thread_id, label_name):
                label_id = self.gmail.ensure_label(label_name)
                self.gmail.modify_thread(
                    thread_id, add_labels=[label_id], remove_labels=[]
                )
                labels.append(label_name)
        draft_id = None
        reply = analysis.suggested_reply
        if (
            reply
            and self.capabilities.create_drafts
            and self.authorize(
                "draft", thread_id, hashlib.sha256(reply.encode()).hexdigest()
            )
        ):
            draft_id = self.gmail.create_draft(
                thread_id=thread_id,
                to_addr=sender,
                subject=subject,
                body=reply,
                in_reply_to=latest_headers.get("message-id"),
            )
        archive_proposed = analysis.intent == GmailIntent.NEWSLETTER
        result = GmailTriageResult(
            thread_id=thread_id,
            latest_message_id=latest_id,
            intent=analysis.intent,
            executive_summary=analysis.executive_summary,
            action_items=analysis.action_items,
            draft_id=draft_id,
            labels_applied=tuple(labels),
            archive_proposed=archive_proposed,
            requires_owner_approval=True,
            audit_sha256=hashlib.sha256(
                f"{thread_id}:{latest_id}:{analysis.intent.value}:{draft_id or ''}".encode()
            ).hexdigest(),
        )
        self.state.complete_processing(
            thread_id,
            latest_id,
            {
                "intent": result.intent.value,
                "draft_created": bool(draft_id),
                "labels": list(labels),
                "archive_proposed": archive_proposed,
                "audit_sha256": result.audit_sha256,
            },
        )
        return result

    def stage_followup(
        self,
        *,
        thread_id: str,
        recipient: str,
        subject: str,
        original_message_id: str,
        body: str,
        approval_reference: str,
    ) -> str:
        if not self.capabilities.create_drafts:
            raise PermissionError("Gmail draft capability has not been granted")
        if not self.authorize("followup_draft", thread_id, approval_reference):
            raise PermissionError("follow-up draft was not authorized")
        return self.gmail.create_draft(
            thread_id=thread_id,
            to_addr=recipient,
            subject=subject,
            body=body,
            in_reply_to=original_message_id,
        )


def _validate_analysis(raw: Mapping[str, Any]) -> GmailAnalysis:
    if not isinstance(raw, Mapping):
        raise ValueError("analyzer must return a mapping")  # noqa: TRY004
    try:
        intent = GmailIntent(str(raw.get("intent", GmailIntent.NEEDS_REVIEW.value)))
    except ValueError:
        intent = GmailIntent.NEEDS_REVIEW
    summary = str(raw.get("executive_summary", "")).strip()[:2000]
    if not summary:
        summary = "Message requires review; no reliable summary was produced."
    confidence = raw.get("confidence", 0.0)
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 <= confidence <= 1
    ):
        confidence = 0.0
    items: list[GmailActionItem] = []
    for item in (
        raw.get("action_items", [])[:50]
        if isinstance(raw.get("action_items", []), list)
        else []
    ):
        if not isinstance(item, Mapping):
            continue
        summary_text = str(item.get("summary", "")).strip()[:500]
        if not summary_text:
            continue
        due = item.get("due_date")
        if due is not None:
            try:
                datetime.fromisoformat(str(due))
                due = str(due)[:40]
            except ValueError:
                due = None
        amount = str(item.get("amount", ""))[:40] or None
        currency = str(item.get("currency", ""))[:8] or None
        items.append(GmailActionItem(summary_text, due, amount, currency))
    reply = raw.get("suggested_reply")
    if reply is not None:
        reply = str(reply).strip()
        if not reply or len(reply) > 20000:
            reply = None
    reasons = raw.get("reasons", [])
    safe_reasons = (
        tuple(str(x)[:160] for x in reasons[:10]) if isinstance(reasons, list) else ()
    )
    return GmailAnalysis(
        intent, summary, tuple(items), reply, float(confidence), safe_reasons
    )
