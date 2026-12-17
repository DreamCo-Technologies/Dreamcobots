from __future__ import annotations

import unittest
from unittest.mock import patch

from buddy.comms.gmail_productivity_engine import GmailActionItem, GmailIntent, GmailTriageResult
from buddy.comms.gmail_sync_worker import GmailSyncWorker, InMemoryState, WorkerAPI, WorkerAPIError


class WorkerAPITests(unittest.TestCase):
    def test_worker_api_requires_loopback_http_or_https_and_strong_secret(self):
        secret = "A" * 43
        self.assertEqual(WorkerAPI("http://127.0.0.1:5000", secret).base_url, "http://127.0.0.1:5000")
        self.assertEqual(WorkerAPI("https://buddy.example", secret).base_url, "https://buddy.example")
        with self.assertRaises(ValueError):
            WorkerAPI("http://buddy.example", secret)
        with self.assertRaises(ValueError):
            WorkerAPI("https://buddy.example", "short")

    def test_in_memory_dedupe_is_per_thread_revision(self):
        state = InMemoryState()
        self.assertFalse(state.already_processed("t1", "m1"))
        state.record_processed("t1", "m1", {})
        self.assertTrue(state.already_processed("t1", "m1"))
        self.assertFalse(state.already_processed("t1", "m2"))


class FakeAPI:
    def __init__(self):
        self.calls = []
        self.pages = [{
            "history": [{"messagesAdded": [{"message": {"threadId": "thread_1"}}]}],
            "historyId": "101",
        }]

    def post(self, path, payload=None):
        payload = payload or {}
        self.calls.append((path, payload))
        if path.endswith("/connection"):
            return {"connection": {
                "content_consent": True,
                "granted_scopes": ["https://www.googleapis.com/auth/gmail.readonly"],
                "history_id": "100",
            }}
        if path.endswith("/access-token"):
            return {"accessToken": "short-lived-access-token"}
        if path.endswith("/history-page"):
            return self.pages.pop(0)
        if path.endswith("/triage-result"):
            return {"stored": True, "inserted": True}
        if path.endswith("/advance-cursor"):
            return {}
        if path.endswith("/complete"):
            return {"completed": True}
        if path.endswith("/fail"):
            return {"updated": True}
        return {}


class ExpiredHistoryAPI(FakeAPI):
    def post(self, path, payload=None):
        payload = payload or {}
        self.calls.append((path, payload))
        if path.endswith("/connection"):
            return {"connection": {
                "content_consent": True,
                "granted_scopes": ["https://www.googleapis.com/auth/gmail.readonly"],
                "history_id": "100",
            }}
        if path.endswith("/access-token"):
            return {"accessToken": "token"}
        if path.endswith("/history-page"):
            raise WorkerAPIError(409, "GMAIL_HISTORY_CURSOR_EXPIRED")
        if path.endswith("/fail"):
            return {"updated": True}
        return {}


class GmailSyncWorkerTests(unittest.TestCase):
    def test_process_event_saves_results_before_advancing_cursor_and_completing(self):
        api = FakeAPI()
        worker = GmailSyncWorker(api, analyzer=object())
        result = GmailTriageResult(
            thread_id="thread_1",
            latest_message_id="message_1",
            intent=GmailIntent.ACTION_REQUIRED,
            executive_summary="A response is required.",
            action_items=(GmailActionItem("Reply to the customer"),),
            draft_id=None,
            labels_applied=(),
            archive_proposed=False,
            requires_owner_approval=True,
            audit_sha256="a" * 64,
        )
        class Engine:
            def process_thread(self, thread_id, *, context):
                self.thread_id = thread_id
                self.context = context
                return result
        with patch.object(worker, "_engine", return_value=Engine()):
            worker._process_event({"id": "12", "owner_id": "oauth_" + "a" * 48})
        paths = [path for path, _ in api.calls]
        self.assertLess(paths.index("/api/internal/gmail/worker/triage-result"),
                        paths.index("/api/internal/gmail/worker/advance-cursor"))
        self.assertLess(paths.index("/api/internal/gmail/worker/advance-cursor"),
                        paths.index("/api/internal/gmail/worker/complete"))
        saved = next(payload for path, payload in api.calls if path.endswith("/triage-result"))
        self.assertEqual(saved["threadId"], "thread_1")
        self.assertNotIn("body", saved)
        self.assertEqual(saved["actionItems"][0]["summary"], "Reply to the customer")

    def test_expired_history_cursor_is_not_advanced(self):
        api = ExpiredHistoryAPI()
        worker = GmailSyncWorker(api, analyzer=object())
        with patch.object(worker, "_engine", return_value=object()):
            worker._process_event({"id": "13", "owner_id": "oauth_" + "b" * 48})
        paths = [path for path, _ in api.calls]
        self.assertIn("/api/internal/gmail/worker/fail", paths)
        self.assertNotIn("/api/internal/gmail/worker/advance-cursor", paths)
        self.assertNotIn("/api/internal/gmail/worker/complete", paths)
        failure = next(payload for path, payload in api.calls if path.endswith("/fail"))
        self.assertEqual(failure["errorCode"], "GMAIL_HISTORY_CURSOR_EXPIRED")
        self.assertFalse(failure["retryable"])


if __name__ == "__main__":
    unittest.main()
