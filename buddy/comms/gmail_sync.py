"""Reliable Gmail push-to-history synchronization primitives.

The webhook layer must inject a cryptographically verified Google Pub/Sub OIDC
identity. Push payloads are wake-up hints only; Gmail history.list is authoritative.
Only opaque mailbox hashes, history cursors, notification IDs, and lease receipts
are persisted. Message content remains outside this synchronization ledger.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Protocol


OWNER_ID = re.compile(r"^oauth_[a-f0-9]{48}$")
HISTORY_ID = re.compile(r"^[0-9]{1,32}$")
HEX_SHA256 = re.compile(r"^[a-f0-9]{64}$")
MAX_HISTORY_PAGES = 100
MAX_HISTORY_PAGE_SIZE = 500


class GmailSyncError(RuntimeError):
    pass


class InvalidPubSubPush(GmailSyncError):
    pass


class GmailHistoryClient(Protocol):
    def history_list(self, start_history_id: str, *, page_token: str | None = None,
                     max_results: int = 100) -> Mapping[str, Any]: ...
    def watch(self, topic_name: str, *, label_ids: list[str] | None = None) -> Mapping[str, Any]: ...


class GmailSyncStore(Protocol):
    def get_state(self, owner_id: str, mailbox_key: str) -> tuple[str | None, int | None]: ...
    def claim_notification(self, owner_id: str, mailbox_key: str, notification_id: str,
                           lease_token: str, lease_seconds: int) -> bool: ...
    def renew_notification(self, owner_id: str, mailbox_key: str, notification_id: str, lease_token: str, lease_seconds: int = 900) -> bool: ...
    def commit_cursor(self, owner_id: str, mailbox_key: str, history_id: str) -> None: ...
    def save_watch(self, owner_id: str, mailbox_key: str, history_id: str,
                   expiration_ms: int) -> None: ...
    def complete_notification(self, owner_id: str, mailbox_key: str, notification_id: str,
                              lease_token: str) -> bool: ...
    def release_notification(self, owner_id: str, mailbox_key: str, notification_id: str,
                             lease_token: str, *, error_code: str = "worker_error",
                             retryable: bool = True) -> None: ...


@dataclass(frozen=True)
class GmailPushResult:
    status: str
    mailbox_key: str
    history_id: str | None
    history_records_processed: int


@dataclass(frozen=True)
class GmailNotificationLease:
    owner_id: str
    mailbox_key: str
    notification_id: str
    lease_token: str
    attempts: int


@dataclass(frozen=True)
class GmailWatchLease:
    owner_id: str
    mailbox_key: str
    lease_token: str


def mailbox_key_for(email_address: str) -> str:
    if not isinstance(email_address, str) or len(email_address) > 320 or "@" not in email_address:
        raise ValueError("invalid mailbox identity")
    normalized = email_address.strip().casefold()
    if not normalized or any(ch.isspace() for ch in normalized):
        raise ValueError("invalid mailbox identity")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class PostgresGmailSyncStore:
    """Owner-RLS PostgreSQL store using a DB-API connection factory.

    The factory must return a transaction-aware connection (for example psycopg).
    Each operation sets app.owner_id inside its transaction before touching rows.
    """

    def __init__(self, connection_factory: Callable[[], Any]) -> None:
        self._connection_factory = connection_factory

    @staticmethod
    def _validate(owner_id: str, mailbox_key: str) -> None:
        if not OWNER_ID.fullmatch(owner_id):
            raise ValueError("invalid owner identity")
        if not HEX_SHA256.fullmatch(mailbox_key):
            raise ValueError("invalid mailbox key")

    def _execute(self, owner_id: str, operation: Callable[[Any], Any]) -> Any:
        connection = self._connection_factory()
        try:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('app.owner_id', %s, true)", (owner_id,))
                    return operation(cursor)
        finally:
            close = getattr(connection, "close", None)
            if callable(close):
                close()

    def get_state(self, owner_id: str, mailbox_key: str) -> tuple[str | None, int | None]:
        self._validate(owner_id, mailbox_key)
        def run(cursor: Any) -> tuple[str | None, int | None]:
            cursor.execute(
                "SELECT history_id, watch_expiration_ms FROM buddy_gmail_sync_state "
                "WHERE owner_id=%s AND mailbox_key=%s", (owner_id, mailbox_key),
            )
            row = cursor.fetchone()
            return (row[0], row[1]) if row else (None, None)
        return self._execute(owner_id, run)

    def claim_notification(self, owner_id: str, mailbox_key: str, notification_id: str,
                           lease_token: str, lease_seconds: int) -> bool:
        self._validate(owner_id, mailbox_key)
        if not 1 <= lease_seconds <= 900 or not 1 <= len(notification_id) <= 256:
            raise ValueError("invalid notification lease")
        def run(cursor: Any) -> bool:
            cursor.execute(
                """INSERT INTO buddy_gmail_sync_notifications
                   (owner_id, mailbox_key, notification_id, lease_token, lease_expires_at, attempts)
                   VALUES (%s, %s, %s, %s, NOW() + (%s * INTERVAL '1 second'), 1)
                   ON CONFLICT (owner_id, mailbox_key, notification_id) DO UPDATE
                   SET lease_token=EXCLUDED.lease_token,
                       lease_expires_at=EXCLUDED.lease_expires_at,
                       attempts=buddy_gmail_sync_notifications.attempts+1
                   WHERE buddy_gmail_sync_notifications.processed_at IS NULL
                     AND buddy_gmail_sync_notifications.failed_at IS NULL
                     AND buddy_gmail_sync_notifications.attempts < 12
                     AND (buddy_gmail_sync_notifications.lease_expires_at IS NULL OR buddy_gmail_sync_notifications.lease_expires_at <= NOW())
                   RETURNING notification_id""",
                (owner_id, mailbox_key, notification_id, lease_token, lease_seconds),
            )
            return cursor.fetchone() is not None
        return self._execute(owner_id, run)

    def commit_cursor(self, owner_id: str, mailbox_key: str, history_id: str) -> None:
        self._validate(owner_id, mailbox_key)
        if not HISTORY_ID.fullmatch(str(history_id)):
            raise ValueError("invalid Gmail history cursor")
        def run(cursor: Any) -> None:
            cursor.execute(
                """INSERT INTO buddy_gmail_sync_state
                   (owner_id, mailbox_key, history_id, updated_at)
                   VALUES (%s, %s, %s, NOW())
                   ON CONFLICT (owner_id, mailbox_key) DO UPDATE
                   SET history_id=CASE
                     WHEN buddy_gmail_sync_state.history_id IS NULL
                       OR buddy_gmail_sync_state.history_id::numeric < EXCLUDED.history_id::numeric
                     THEN EXCLUDED.history_id ELSE buddy_gmail_sync_state.history_id END,
                     updated_at=NOW()""",
                (owner_id, mailbox_key, str(history_id)),
            )
        self._execute(owner_id, run)

    def save_watch(self, owner_id: str, mailbox_key: str, history_id: str,
                   expiration_ms: int) -> None:
        self._validate(owner_id, mailbox_key)
        if not HISTORY_ID.fullmatch(str(history_id)) or expiration_ms <= 0:
            raise ValueError("invalid Gmail watch response")
        def run(cursor: Any) -> None:
            cursor.execute(
                """INSERT INTO buddy_gmail_sync_state
                   (owner_id, mailbox_key, history_id, watch_expiration_ms, updated_at)
                   VALUES (%s, %s, %s, %s, NOW())
                   ON CONFLICT (owner_id, mailbox_key) DO UPDATE
                   SET history_id=COALESCE(buddy_gmail_sync_state.history_id, EXCLUDED.history_id),
                       watch_expiration_ms=EXCLUDED.watch_expiration_ms,
                       watch_lease_token=NULL, watch_lease_expires_at=NULL,
                       updated_at=NOW()""",
                (owner_id, mailbox_key, str(history_id), int(expiration_ms)),
            )
        self._execute(owner_id, run)

    def complete_notification(self, owner_id: str, mailbox_key: str, notification_id: str,
                              lease_token: str) -> bool:
        self._validate(owner_id, mailbox_key)
        def run(cursor: Any) -> bool:
            cursor.execute(
                """UPDATE buddy_gmail_sync_notifications
                   SET processed_at=NOW(), lease_token=NULL, lease_expires_at=NULL, last_error_code=NULL
                   WHERE owner_id=%s AND mailbox_key=%s AND notification_id=%s
                     AND lease_token=%s AND processed_at IS NULL""",
                (owner_id, mailbox_key, notification_id, lease_token),
            )
            return cursor.rowcount == 1
        return self._execute(owner_id, run)

    def release_notification(self, owner_id: str, mailbox_key: str, notification_id: str,
                             lease_token: str, *, error_code: str = "worker_error",
                             retryable: bool = True) -> None:
        self._validate(owner_id, mailbox_key)
        def run(cursor: Any) -> None:
            cursor.execute(
                """UPDATE buddy_gmail_sync_notifications
                   SET lease_token=NULL, lease_expires_at=NOW(), last_error_code=%s,
                       failed_at=CASE WHEN NOT %s OR attempts >= 12 THEN NOW() ELSE NULL END
                   WHERE owner_id=%s AND mailbox_key=%s AND notification_id=%s
                     AND lease_token=%s AND processed_at IS NULL AND failed_at IS NULL""",
                (str(error_code)[:64], bool(retryable), owner_id, mailbox_key, notification_id, lease_token),
            )
        self._execute(owner_id, run)


    def _execute_service(self, operation: Callable[[Any], Any]) -> Any:
        connection = self._connection_factory()
        try:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('app.gmail_service_role', %s, true)", ("gmail_worker",))
                    return operation(cursor)
        finally:
            close = getattr(connection, "close", None)
            if callable(close):
                close()

    def claim_next_notifications(self, *, limit: int = 20, lease_seconds: int = 900) -> list[GmailNotificationLease]:
        if not 1 <= limit <= 100 or not 30 <= lease_seconds <= 900:
            raise ValueError("invalid Gmail notification claim bounds")

        def run(cursor: Any) -> list[GmailNotificationLease]:
            cursor.execute("DELETE FROM buddy_gmail_sync_notifications WHERE processed_at < NOW() - INTERVAL '30 days' OR failed_at < NOW() - INTERVAL '90 days'")
            cursor.execute("DELETE FROM buddy_gmail_triage_results WHERE created_at < NOW() - INTERVAL '90 days'")
            cursor.execute(
                """SELECT state.owner_id, state.mailbox_key,
                          (SELECT notification.notification_id
                           FROM buddy_gmail_sync_notifications AS notification
                           WHERE notification.owner_id=state.owner_id
                             AND notification.mailbox_key=state.mailbox_key
                             AND notification.processed_at IS NULL
                             AND notification.failed_at IS NULL
                             AND notification.attempts < 12
                             AND (notification.lease_expires_at IS NULL OR notification.lease_expires_at <= NOW())
                           ORDER BY notification.created_at
                           LIMIT 1) AS notification_id
                   FROM buddy_gmail_sync_state AS state
                   WHERE EXISTS (
                     SELECT 1 FROM buddy_gmail_sync_notifications AS pending
                     WHERE pending.owner_id=state.owner_id
                       AND pending.mailbox_key=state.mailbox_key
                       AND pending.processed_at IS NULL
                       AND pending.failed_at IS NULL
                       AND pending.attempts < 12
                       AND (pending.lease_expires_at IS NULL OR pending.lease_expires_at <= NOW())
                   )
                     AND NOT EXISTS (
                       SELECT 1 FROM buddy_gmail_sync_notifications AS active
                       WHERE active.owner_id=state.owner_id AND active.mailbox_key=state.mailbox_key
                         AND active.processed_at IS NULL AND active.failed_at IS NULL
                         AND active.lease_expires_at > NOW()
                     )
                   ORDER BY state.updated_at
                   LIMIT %s
                   FOR UPDATE OF state SKIP LOCKED""",
                (limit,),
            )
            candidates = cursor.fetchall()
            leases: list[GmailNotificationLease] = []
            for owner_id, mailbox_key, notification_id in candidates:
                if not notification_id:
                    continue
                lease_token = str(uuid.uuid4())
                cursor.execute(
                    """UPDATE buddy_gmail_sync_notifications
                       SET lease_token=%s, lease_expires_at=NOW() + (%s * INTERVAL '1 second'),
                           attempts=attempts+1
                       WHERE owner_id=%s AND mailbox_key=%s AND notification_id=%s
                         AND processed_at IS NULL AND failed_at IS NULL AND attempts < 12
                         AND (lease_expires_at IS NULL OR lease_expires_at <= NOW())
                       RETURNING attempts""",
                    (lease_token, lease_seconds, owner_id, mailbox_key, notification_id),
                )
                claimed = cursor.fetchone()
                if claimed:
                    leases.append(GmailNotificationLease(
                        owner_id=str(owner_id), mailbox_key=str(mailbox_key),
                        notification_id=str(notification_id), lease_token=lease_token,
                        attempts=int(claimed[0]),
                    ))
            return leases

        return self._execute_service(run)

    def renew_notification(self, owner_id: str, mailbox_key: str, notification_id: str,
                            lease_token: str, lease_seconds: int = 900) -> bool:
        self._validate(owner_id, mailbox_key)
        if not 30 <= lease_seconds <= 900:
            raise ValueError("invalid Gmail notification heartbeat")
        def run(cursor: Any) -> bool:
            cursor.execute(
                """UPDATE buddy_gmail_sync_notifications
                   SET lease_expires_at=NOW() + (%s * INTERVAL '1 second')
                   WHERE owner_id=%s AND mailbox_key=%s AND notification_id=%s
                     AND lease_token=%s AND processed_at IS NULL AND failed_at IS NULL""",
                (lease_seconds, owner_id, mailbox_key, notification_id, lease_token),
            )
            return cursor.rowcount == 1
        return self._execute(owner_id, run)

    def claim_watch_renewals(self, *, limit: int = 20, now_ms: int,
                             lease_seconds: int = 120) -> list[GmailWatchLease]:
        if not 1 <= limit <= 100 or not 30 <= lease_seconds <= 900:
            raise ValueError("invalid Gmail watch lease bounds")
        def run(cursor: Any) -> list[GmailWatchLease]:
            cursor.execute(
                """SELECT owner_id, mailbox_key
                   FROM buddy_gmail_sync_state
                   WHERE (watch_expiration_ms IS NULL OR watch_expiration_ms <= %s)
                     AND (watch_lease_expires_at IS NULL OR watch_lease_expires_at <= NOW())
                   ORDER BY COALESCE(watch_expiration_ms, 0), updated_at
                   LIMIT %s
                   FOR UPDATE SKIP LOCKED""",
                (now_ms + 24 * 60 * 60 * 1000, limit),
            )
            candidates = cursor.fetchall()
            leases: list[GmailWatchLease] = []
            for owner_id, mailbox_key in candidates:
                lease_token = str(uuid.uuid4())
                cursor.execute(
                    """UPDATE buddy_gmail_sync_state
                       SET watch_lease_token=%s, watch_lease_expires_at=NOW() + (%s * INTERVAL '1 second'),
                           updated_at=NOW()
                       WHERE owner_id=%s AND mailbox_key=%s
                         AND (watch_lease_expires_at IS NULL OR watch_lease_expires_at <= NOW())""",
                    (lease_token, lease_seconds, owner_id, mailbox_key),
                )
                if cursor.rowcount == 1:
                    leases.append(GmailWatchLease(str(owner_id), str(mailbox_key), lease_token))
            return leases
        return self._execute_service(run)

    def release_watch_renewal(self, owner_id: str, mailbox_key: str, lease_token: str) -> bool:
        self._validate(owner_id, mailbox_key)
        def run(cursor: Any) -> bool:
            cursor.execute(
                """UPDATE buddy_gmail_sync_state
                   SET watch_lease_token=NULL, watch_lease_expires_at=NULL, updated_at=NOW()
                   WHERE owner_id=%s AND mailbox_key=%s AND watch_lease_token=%s""",
                (owner_id, mailbox_key, lease_token),
            )
            return cursor.rowcount == 1
        return self._execute(owner_id, run)


class PostgresGmailProcessingStore:
    """Owner/mailbox-scoped atomic revision claims for the Gmail triage engine.

    A crashed or ambiguous run is never silently reclaimed: it remains processing
    until an operator reconciles it. This prevents duplicate provider drafts/labels
    after a worker dies between a provider mutation and its durable receipt.
    """

    def __init__(self, connection_factory: Callable[[], Any], owner_id: str,
                 mailbox_key: str) -> None:
        PostgresGmailSyncStore._validate(owner_id, mailbox_key)
        self._connection_factory = connection_factory
        self.owner_id = owner_id
        self.mailbox_key = mailbox_key

    def _execute(self, operation: Callable[[Any], Any]) -> Any:
        connection = self._connection_factory()
        try:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('app.owner_id', %s, true)", (self.owner_id,))
                    return operation(cursor)
        finally:
            close = getattr(connection, "close", None)
            if callable(close):
                close()

    @staticmethod
    def _validate_ids(thread_id: str, latest_message_id: str) -> None:
        if not isinstance(thread_id, str) or not 1 <= len(thread_id) <= 256:
            raise ValueError("invalid Gmail thread ID")
        if not isinstance(latest_message_id, str) or not 1 <= len(latest_message_id) <= 256:
            raise ValueError("invalid Gmail message ID")

    def already_processed(self, thread_id: str, latest_message_id: str) -> bool:
        self._validate_ids(thread_id, latest_message_id)
        def run(cursor: Any) -> bool:
            cursor.execute(
                """SELECT 1 FROM buddy_gmail_processed_threads
                   WHERE owner_id=%s AND mailbox_key=%s AND thread_id=%s
                     AND latest_message_id=%s AND status IN ('processing','completed','unknown')""",
                (self.owner_id, self.mailbox_key, thread_id, latest_message_id),
            )
            return cursor.fetchone() is not None
        return self._execute(run)

    def claim_processing(self, thread_id: str, latest_message_id: str) -> bool:
        self._validate_ids(thread_id, latest_message_id)
        def run(cursor: Any) -> bool:
            cursor.execute(
                """INSERT INTO buddy_gmail_processed_threads
                   (owner_id, mailbox_key, thread_id, latest_message_id, status, created_at, updated_at)
                   VALUES (%s, %s, %s, %s, 'processing', NOW(), NOW())
                   ON CONFLICT (owner_id, mailbox_key, thread_id, latest_message_id) DO NOTHING
                   RETURNING latest_message_id""",
                (self.owner_id, self.mailbox_key, thread_id, latest_message_id),
            )
            return cursor.fetchone() is not None
        return self._execute(run)

    def complete_processing(self, thread_id: str, latest_message_id: str,
                            result: Mapping[str, Any]) -> None:
        self._validate_ids(thread_id, latest_message_id)
        safe = json.dumps(result, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(safe.encode("utf-8")).hexdigest()
        def run(cursor: Any) -> None:
            cursor.execute(
                """UPDATE buddy_gmail_processed_threads
                   SET status='completed', outcome_sha256=%s, updated_at=NOW()
                   WHERE owner_id=%s AND mailbox_key=%s AND thread_id=%s
                     AND latest_message_id=%s AND status='processing'""",
                (digest, self.owner_id, self.mailbox_key, thread_id, latest_message_id),
            )
            if cursor.rowcount != 1:
                raise GmailSyncError("Gmail processing claim was lost before completion")
        self._execute(run)

    def mark_processing_unknown(self, thread_id: str, latest_message_id: str) -> None:
        self._validate_ids(thread_id, latest_message_id)
        def run(cursor: Any) -> None:
            cursor.execute(
                """UPDATE buddy_gmail_processed_threads
                   SET status='unknown', updated_at=NOW()
                   WHERE owner_id=%s AND mailbox_key=%s AND thread_id=%s
                     AND latest_message_id=%s AND status='processing'""",
                (self.owner_id, self.mailbox_key, thread_id, latest_message_id),
            )
        self._execute(run)


def _decode_push_data(encoded: str) -> Mapping[str, Any]:
    if not isinstance(encoded, str) or len(encoded) > 32_768:
        raise InvalidPubSubPush("missing or oversized Pub/Sub message data")
    try:
        if not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", encoded):
            raise ValueError("invalid base64url alphabet")
        padded = encoded.rstrip("=") + "=" * (-len(encoded.rstrip("=")) % 4)
        decoded = base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
        value = json.loads(decoded)
    except (ValueError, UnicodeError, binascii.Error, json.JSONDecodeError) as exc:
        raise InvalidPubSubPush("invalid Pub/Sub message data") from exc
    if not isinstance(value, Mapping):
        raise InvalidPubSubPush("invalid Pub/Sub payload shape")
    return value


def process_claimed_gmail_notification(
    owner_id: str,
    mailbox_key: str,
    notification_id: str,
    lease_token: str,
    *,
    store: GmailSyncStore,
    gmail: GmailHistoryClient,
    process_history_record: Callable[[Mapping[str, Any]], None],
    full_sync: Callable[[], str],
    lease_seconds: int = 900,
    retryable_on_error: Callable[[Exception], bool] | None = None,
) -> GmailPushResult:
    """Reconcile one already-leased notification through Gmail history.

    The lease heartbeat runs before every page and history record. The cursor is
    committed only after all callbacks complete; failures release the lease with
    a bounded retry receipt.
    """
    if not OWNER_ID.fullmatch(owner_id) or not HEX_SHA256.fullmatch(mailbox_key):
        raise ValueError("invalid Gmail notification owner or mailbox")
    if not 1 <= len(notification_id) <= 256 or not 30 <= lease_seconds <= 900:
        raise ValueError("invalid Gmail notification lease")

    def heartbeat() -> None:
        renew = getattr(store, "renew_notification", None)
        if callable(renew) and not renew(owner_id, mailbox_key, notification_id, lease_token, lease_seconds):
            raise GmailSyncError("notification lease was lost during reconciliation")

    try:
        cursor, _expiration = store.get_state(owner_id, mailbox_key)
        processed = 0
        if cursor is None:
            heartbeat()
            new_cursor = full_sync()
            if not HISTORY_ID.fullmatch(str(new_cursor)):
                raise GmailSyncError("full sync did not return a valid Gmail history cursor")
        else:
            page_token: str | None = None
            new_cursor = cursor
            page_count = 0
            while True:
                heartbeat()
                page_count += 1
                if page_count > MAX_HISTORY_PAGES:
                    raise GmailSyncError("Gmail history pagination exceeded the safety limit")
                try:
                    page = gmail.history_list(cursor, page_token=page_token, max_results=MAX_HISTORY_PAGE_SIZE)
                except Exception as exc:
                    from buddy.comms.gmail_productivity_engine import HistoryCursorExpired
                    if isinstance(exc, HistoryCursorExpired):
                        heartbeat()
                        new_cursor = full_sync()
                        if not HISTORY_ID.fullmatch(str(new_cursor)):
                            raise GmailSyncError("full sync did not return a valid Gmail history cursor")
                        break
                    raise
                records = page.get("history", [])
                if not isinstance(records, list):
                    raise GmailSyncError("Gmail history response contained an invalid history list")
                for record in records:
                    if isinstance(record, Mapping):
                        heartbeat()
                        process_history_record(record)
                        processed += 1
                response_cursor = page.get("historyId")
                if response_cursor is not None:
                    if not HISTORY_ID.fullmatch(str(response_cursor)):
                        raise GmailSyncError("Gmail returned an invalid history cursor")
                    new_cursor = str(response_cursor)
                page_token = page.get("nextPageToken")
                if not page_token:
                    break
                if not isinstance(page_token, str) or len(page_token) > 2048:
                    raise GmailSyncError("Gmail returned an invalid history page token")

        store.commit_cursor(owner_id, mailbox_key, str(new_cursor))
        if not store.complete_notification(owner_id, mailbox_key, notification_id, lease_token):
            raise GmailSyncError("notification lease was lost before completion")
        return GmailPushResult("processed", mailbox_key, str(new_cursor), processed)
    except Exception as exc:
        store.release_notification(
            owner_id, mailbox_key, notification_id, lease_token,
            error_code=str(getattr(exc, "code", type(exc).__name__)).lower()[:64],
            retryable=retryable_on_error(exc) if retryable_on_error else True,
        )
        raise


def handle_gmail_pubsub_push(
    envelope: Mapping[str, Any],
    *,
    authorization_header: str,
    expected_audience: str,
    expected_subscription: str,
    expected_push_service_email: str,
    expected_mailbox_email: str,
    owner_id: str,
    store: GmailSyncStore,
    gmail: GmailHistoryClient,
    verify_oidc_identity: Callable[[str, str], Mapping[str, Any]],
    process_history_record: Callable[[Mapping[str, Any]], None],
    full_sync: Callable[[], str],
    lease_seconds: int = 120,
) -> GmailPushResult:
    """Verify a push, reconcile authoritative Gmail history, then advance cursor.

    verify_oidc_identity must validate Google signature, issuer, audience, expiry,
    and return verified claims. The coordinator independently checks service-account
    email and verified-email claims. Return HTTP success only after this completes.
    """
    if not OWNER_ID.fullmatch(owner_id):
        raise ValueError("invalid owner identity")
    if envelope.get("subscription") != expected_subscription:
        raise InvalidPubSubPush("unexpected Pub/Sub subscription")
    message = envelope.get("message")
    if not isinstance(message, Mapping):
        raise InvalidPubSubPush("missing Pub/Sub message")
    notification_id = message.get("messageId")
    if not isinstance(notification_id, str) or not 1 <= len(notification_id) <= 256:
        raise InvalidPubSubPush("invalid Pub/Sub message ID")

    claims = verify_oidc_identity(authorization_header, expected_audience)
    audience = claims.get("aud")
    audiences = audience if isinstance(audience, list) else [audience]
    if expected_audience not in audiences:
        raise InvalidPubSubPush("Pub/Sub OIDC audience mismatch")
    if str(claims.get("email", "")).strip().casefold() != expected_push_service_email.strip().casefold() or claims.get("email_verified") is not True:
        raise InvalidPubSubPush("Pub/Sub push service identity mismatch")

    payload = _decode_push_data(message.get("data", ""))
    mailbox_email = payload.get("emailAddress")
    pushed_history_id = str(payload.get("historyId", ""))
    if not isinstance(mailbox_email, str) or mailbox_email.strip().casefold() != expected_mailbox_email.strip().casefold():
        raise InvalidPubSubPush("notification mailbox does not match the authorized connection")
    if not HISTORY_ID.fullmatch(pushed_history_id):
        raise InvalidPubSubPush("invalid pushed Gmail history ID")

    mailbox_key = mailbox_key_for(expected_mailbox_email)
    lease_token = str(uuid.uuid4())
    if not store.claim_notification(owner_id, mailbox_key, notification_id, lease_token, lease_seconds):
        return GmailPushResult("duplicate_or_in_flight", mailbox_key, None, 0)

    return process_claimed_gmail_notification(
        owner_id, mailbox_key, notification_id, lease_token,
        store=store, gmail=gmail, process_history_record=process_history_record,
        full_sync=full_sync, lease_seconds=lease_seconds,
    )


def renew_gmail_watch_if_due(
    *,
    owner_id: str,
    mailbox_key: str,
    store: GmailSyncStore,
    gmail: GmailHistoryClient,
    topic_name: str,
    now_ms: int,
    renew_before_ms: int = 24 * 60 * 60 * 1000,
    label_ids: list[str] | None = None,
) -> bool:
    """Renew a watch before expiration; preserve an existing sync cursor."""
    cursor, expiration = store.get_state(owner_id, mailbox_key)
    if expiration is not None and expiration > now_ms + renew_before_ms:
        return False
    response = gmail.watch(topic_name, label_ids=label_ids)
    history_id = str(response.get("historyId", ""))
    expires = int(response.get("expiration", 0))
    if not HISTORY_ID.fullmatch(history_id) or expires <= now_ms:
        raise GmailSyncError("Gmail watch response is missing a valid history ID or future expiration")
    store.save_watch(owner_id, mailbox_key, history_id, expires)
    return True
