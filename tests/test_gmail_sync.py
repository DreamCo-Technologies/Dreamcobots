import base64
import json
import unittest
import urllib.error
from pathlib import Path

from buddy.comms.gmail_productivity_engine import GMAIL_READONLY, GmailRESTClient, HistoryCursorExpired
from buddy.comms.gmail_sync import (
    InvalidPubSubPush,
    _decode_push_data,
    handle_gmail_pubsub_push,
    mailbox_key_for,
    renew_gmail_watch_if_due,
)


OWNER = "oauth_" + "a" * 48
MAILBOX = "owner@example.test"
AUDIENCE = "https://buddy.example.test/api/gmail/pubsub"
SUBSCRIPTION = "projects/dreamco/subscriptions/buddy-gmail"
PUSHER = "gmail-push@dreamco.example.test"


def envelope(message_id="pubsub-1", email=MAILBOX, history_id="101"):
    data = base64.urlsafe_b64encode(json.dumps({
        "emailAddress": email, "historyId": history_id,
    }).encode()).decode().rstrip("=")
    return {"subscription": SUBSCRIPTION, "message": {"messageId": message_id, "data": data}}


def verified_identity(_authorization, audience):
    return {"aud": audience, "email": PUSHER, "email_verified": True}


class FakeStore:
    def __init__(self, cursor=None, expiration=None):
        self.cursor = cursor
        self.expiration = expiration
        self.claims = set()
        self.processed = set()
        self.released = []
        self.committed = []

    def get_state(self, owner_id, mailbox_key):
        return self.cursor, self.expiration

    def claim_notification(self, owner_id, mailbox_key, notification_id, lease_token, lease_seconds):
        key = (owner_id, mailbox_key, notification_id)
        if key in self.claims or key in self.processed:
            return False
        self.claims.add(key)
        return True

    def commit_cursor(self, owner_id, mailbox_key, history_id):
        self.cursor = str(history_id)
        self.committed.append(str(history_id))

    def save_watch(self, owner_id, mailbox_key, history_id, expiration_ms):
        if self.cursor is None:
            self.cursor = str(history_id)
        self.expiration = expiration_ms

    def complete_notification(self, owner_id, mailbox_key, notification_id, lease_token):
        key = (owner_id, mailbox_key, notification_id)
        self.claims.discard(key)
        self.processed.add(key)
        return True

    def release_notification(self, owner_id, mailbox_key, notification_id, lease_token):
        key = (owner_id, mailbox_key, notification_id)
        self.claims.discard(key)
        self.released.append(key)


class FakeGmail:
    def __init__(self, pages=None):
        self.pages = pages or []
        self.calls = []
        self.watch_calls = []

    def history_list(self, start_history_id, *, page_token=None, max_results=100):
        self.calls.append((start_history_id, page_token, max_results))
        if not self.pages:
            return {"history": [], "historyId": start_history_id}
        return self.pages.pop(0)

    def watch(self, topic_name, *, label_ids=None):
        self.watch_calls.append((topic_name, label_ids))
        return {"historyId": "500", "expiration": "9000000000000"}


class GmailSyncTests(unittest.TestCase):
    def call(self, store, gmail, *, payload=None, processor=None, full_sync=None, identity=verified_identity):
        return handle_gmail_pubsub_push(
            payload or envelope(), authorization_header="Bearer signed-test-token",
            expected_audience=AUDIENCE, expected_subscription=SUBSCRIPTION,
            expected_push_service_email=PUSHER, expected_mailbox_email=MAILBOX,
            owner_id=OWNER, store=store, gmail=gmail,
            verify_oidc_identity=identity,
            process_history_record=processor or (lambda record: None),
            full_sync=full_sync or (lambda: "100"),
        )

    def test_gmail_rest_history_list_caps_page_size_and_passes_cursor(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self, _limit): return b'{"historyId":"102","history":[]}'
        captured = []
        client = GmailRESTClient(
            lambda: "token", {GMAIL_READONLY},
            opener=lambda request, timeout: (captured.append((request, timeout)) or Response()),
        )
        result = client.history_list("101", max_results=900)
        self.assertEqual(result["historyId"], "102")
        self.assertIn("startHistoryId=101", captured[0][0].full_url)
        self.assertIn("maxResults=500", captured[0][0].full_url)

    def test_gmail_rest_history_404_is_explicitly_expired(self):
        class ErrorResponse:
            def read(self, _limit): return b'{"error":"historyId expired"}'
            def close(self): pass
        def fail(_request, timeout):
            raise urllib.error.HTTPError("https://gmail.googleapis.com", 404, "Not Found", {}, ErrorResponse())
        client = GmailRESTClient(lambda: "token", {GMAIL_READONLY}, opener=fail)
        with self.assertRaises(HistoryCursorExpired):
            client.history_list("101")

    def test_postgres_processing_store_has_content_free_unknown_run_contract(self):
        migration = Path("migrations/0007_buddy_gmail_processed_threads.sql").read_text()
        source = Path("buddy/comms/gmail_sync.py").read_text()
        self.assertIn("FORCE ROW LEVEL SECURITY", migration)
        self.assertIn("status IN ('processing','completed','unknown')", migration)
        self.assertIn("class PostgresGmailProcessingStore", source)
        self.assertIn("ON CONFLICT (owner_id, mailbox_key, thread_id, latest_message_id) DO NOTHING", source)
        self.assertIn("status='unknown'", source)

    def test_postgres_processing_store_uses_atomic_owner_scoped_claims(self):
        migration = Path("migrations/0007_buddy_gmail_processed_threads.sql").read_text()
        source = Path("buddy/comms/gmail_sync.py").read_text()
        self.assertIn("FORCE ROW LEVEL SECURITY", migration)
        self.assertIn("buddy_gmail_processed_threads_owner_isolation", migration)
        self.assertIn("ON CONFLICT (owner_id, mailbox_key, thread_id, latest_message_id) DO NOTHING", source)
        self.assertIn("status='unknown'", source)
        self.assertNotRegex(migration, r"(?im)^\s*(message_body|subject|recipient|raw_email)\s+(TEXT|VARCHAR)")

    def test_postgres_sync_migration_has_forced_owner_rls_and_no_content_columns(self):
        migration = Path("migrations/0006_buddy_gmail_sync.sql").read_text()
        self.assertIn("FORCE ROW LEVEL SECURITY", migration)
        self.assertIn("current_setting('app.owner_id', true)", migration)
        self.assertIn("mailbox_key CHAR(64)", migration)
        self.assertNotRegex(migration, r"(?im)^\s*(message_body|subject|recipient|raw_email)\s+(TEXT|VARCHAR)")

    def test_pubsub_payload_rejects_non_base64url_data(self):
        with self.assertRaises(InvalidPubSubPush):
            _decode_push_data("!!not-base64!!")

    def test_mailbox_identity_is_hashed_and_normalized(self):
        self.assertEqual(mailbox_key_for("OWNER@example.test"), mailbox_key_for("owner@example.test"))
        self.assertEqual(len(mailbox_key_for(MAILBOX)), 64)

    def test_initial_push_runs_full_sync_then_commits_cursor(self):
        store, gmail = FakeStore(), FakeGmail()
        result = self.call(store, gmail)
        self.assertEqual(result.status, "processed")
        self.assertEqual(result.history_id, "100")
        self.assertEqual(store.cursor, "100")
        self.assertEqual(len(store.processed), 1)

    def test_partial_sync_paginates_and_commits_only_after_all_records(self):
        store = FakeStore(cursor="100")
        gmail = FakeGmail([
            {"history": [{"id": "101"}], "historyId": "101", "nextPageToken": "next"},
            {"history": [{"id": "102"}, {"id": "103"}], "historyId": "103"},
        ])
        seen = []
        result = self.call(store, gmail, processor=lambda record: seen.append(record["id"]))
        self.assertEqual(seen, ["101", "102", "103"])
        self.assertEqual(result.history_records_processed, 3)
        self.assertEqual(store.cursor, "103")
        self.assertEqual(len(gmail.calls), 2)

    def test_processor_failure_does_not_advance_cursor_and_releases_lease(self):
        store, gmail = FakeStore(cursor="100"), FakeGmail([
            {"history": [{"id": "101"}], "historyId": "101"},
        ])
        with self.assertRaisesRegex(RuntimeError, "processor failed"):
            self.call(store, gmail, processor=lambda _record: (_ for _ in ()).throw(RuntimeError("processor failed")))
        self.assertEqual(store.cursor, "100")
        self.assertEqual(len(store.released), 1)
        self.assertEqual(store.processed, set())

    def test_expired_history_cursor_falls_back_to_full_sync(self):
        store = FakeStore(cursor="100")
        class ExpiredGmail(FakeGmail):
            def history_list(self, *args, **kwargs):
                raise HistoryCursorExpired("expired")
        result = self.call(store, ExpiredGmail(), full_sync=lambda: "900")
        self.assertEqual(result.history_id, "900")
        self.assertEqual(store.cursor, "900")

    def test_duplicate_pubsub_notification_is_not_reprocessed(self):
        store, gmail = FakeStore(), FakeGmail()
        first = self.call(store, gmail)
        second = self.call(store, gmail)
        self.assertEqual(first.status, "processed")
        self.assertEqual(second.status, "duplicate_or_in_flight")
        self.assertEqual(len(store.committed), 1)

    def test_push_rejects_wrong_subscription_mailbox_or_service_identity(self):
        with self.assertRaises(InvalidPubSubPush):
            self.call(FakeStore(), FakeGmail(), payload={**envelope(), "subscription": "wrong"})
        with self.assertRaises(InvalidPubSubPush):
            self.call(FakeStore(), FakeGmail(), payload=envelope(email="attacker@example.test"))
        with self.assertRaises(InvalidPubSubPush):
            self.call(FakeStore(), FakeGmail(), identity=lambda *_: {
                "aud": AUDIENCE, "email": "attacker@example.test", "email_verified": True,
            })

    def test_watch_renews_before_expiration_and_preserves_existing_cursor(self):
        store, gmail = FakeStore(cursor="700", expiration=1000), FakeGmail()
        renewed = renew_gmail_watch_if_due(
            owner_id=OWNER, mailbox_key=mailbox_key_for(MAILBOX), store=store,
            gmail=gmail, topic_name="projects/dreamco/topics/buddy", now_ms=2000,
        )
        self.assertTrue(renewed)
        self.assertEqual(store.cursor, "700")
        self.assertEqual(store.expiration, 9000000000000)
        self.assertEqual(len(gmail.watch_calls), 1)

    def test_watch_does_not_renew_when_far_from_expiration(self):
        store, gmail = FakeStore(cursor="700", expiration=10**15), FakeGmail()
        renewed = renew_gmail_watch_if_due(
            owner_id=OWNER, mailbox_key=mailbox_key_for(MAILBOX), store=store,
            gmail=gmail, topic_name="projects/dreamco/topics/buddy", now_ms=1000,
        )
        self.assertFalse(renewed)
        self.assertEqual(gmail.watch_calls, [])


if __name__ == "__main__":
    unittest.main()
