from __future__ import annotations

import unittest

from buddy.orchestrator.meeting_copilot import MeetingCopilot, MeetingBlocked
from buddy.runtime.notification_gateway import NotificationGateway, NotificationBlocked


class MeetingCopilotTests(unittest.TestCase):
    def test_consent_required_and_raw_transcript_not_returned(self):
        transcript = "Alex: Jordan will deliver the test report Friday."
        copilot = MeetingCopilot(lambda text: [{"title": "Deliver test report", "assignee": "Jordan", "due": "Friday"}])
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(transcript, meeting_id="meeting-1",
                                       participant_consent=False, owner_id="owner")
        result = copilot.process_transcript(transcript, meeting_id="meeting-1",
                                            participant_consent=True, owner_id="owner")
        self.assertFalse(result["raw_transcript_retained"])
        self.assertFalse(result["external_followups_sent"])
        self.assertNotIn(transcript, str(result))
        self.assertEqual(result["action_items"][0]["status"], "draft_requires_owner_review")


class FakeChannel:
    def __init__(self):
        self.sent = []

    def send(self, recipient, message, metadata):
        self.sent.append((recipient, message))
        return {"accepted": True, "provider_id": "test-1"}


class NotificationGatewayTests(unittest.TestCase):
    @staticmethod
    def verify_once(record, action):
        return (
            record.get("signature_valid") is True
            and record.get("unused") is True
            and record.get("action") == action["action"]
            and record.get("recipient") == action["recipient"]
        )

    def test_signed_scoped_one_use_approval_required_before_channel_send(self):
        channel = FakeChannel()
        gateway = NotificationGateway(
            {"sms": channel},
            policy=lambda *_: "REQUIRE_APPROVAL",
            approval_verifier=self.verify_once,
        )
        result = gateway.deliver("sms", "+15555550123", "Hello")
        self.assertEqual(result["status"], "awaiting_approval")
        self.assertEqual(channel.sent, [])
        with self.assertRaises(NotificationBlocked):
            gateway.deliver(
                "sms", "+15555550123", "Hello",
                approval_record={"signature_valid": True, "unused": True,
                                 "action": "notification:sms", "recipient": "+15555559999"},
            )
        self.assertEqual(channel.sent, [])
        delivered = gateway.deliver(
            "sms", "+15555550123", "Hello",
            approval_record={"signature_valid": True, "unused": True,
                             "action": "notification:sms", "recipient": "+15555550123"},
        )
        self.assertTrue(delivered["sent"])
        self.assertEqual(len(channel.sent), 1)

    def test_approval_record_cannot_be_used_for_blocked_or_unconnected_channel(self):
        channel = FakeChannel()
        approval = {"signature_valid": True, "unused": True,
                    "action": "notification:sms", "recipient": "+15555550123"}
        blocked = NotificationGateway(
            {"sms": channel}, policy=lambda *_: "BLOCK",
            approval_verifier=self.verify_once,
        )
        with self.assertRaises(NotificationBlocked):
            blocked.deliver("sms", "+15555550123", "Hello", approval_record=approval)
        with self.assertRaises(NotificationBlocked):
            blocked.deliver("slack", "channel", "Hello", approval_record=approval)
        self.assertEqual(channel.sent, [])

    def test_required_approval_fails_closed_without_canonical_verifier(self):
        channel = FakeChannel()
        gateway = NotificationGateway({"sms": channel}, policy=lambda *_: "REQUIRE_APPROVAL")
        with self.assertRaises(NotificationBlocked):
            gateway.deliver(
                "sms", "+15555550123", "Hello",
                approval_record={"signature_valid": True},
            )
        self.assertEqual(channel.sent, [])


if __name__ == "__main__":
    unittest.main()
