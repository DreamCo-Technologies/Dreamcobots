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
    def test_approval_is_required_before_channel_send(self):
        channel = FakeChannel()
        gateway = NotificationGateway({"sms": channel},
                                      policy=lambda *_: "REQUIRE_APPROVAL")
        result = gateway.deliver("sms", "+15555550123", "Hello")
        self.assertEqual(result["status"], "awaiting_approval")
        self.assertEqual(channel.sent, [])
        delivered = gateway.deliver("sms", "+15555550123", "Hello", owner_approved=True)
        self.assertTrue(delivered["sent"])
        self.assertEqual(len(channel.sent), 1)

    def test_blocked_or_unconnected_channel_never_sends(self):
        channel = FakeChannel()
        blocked = NotificationGateway({"sms": channel}, policy=lambda *_: "BLOCK")
        with self.assertRaises(NotificationBlocked):
            blocked.deliver("sms", "+15555550123", "Hello", owner_approved=True)
        with self.assertRaises(NotificationBlocked):
            blocked.deliver("slack", "channel", "Hello", owner_approved=True)
        self.assertEqual(channel.sent, [])


if __name__ == "__main__":
    unittest.main()
