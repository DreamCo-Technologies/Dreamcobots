from __future__ import annotations

import unittest

from buddy.orchestrator.meeting_copilot import MeetingCopilot, MeetingBlocked
from buddy.runtime.notification_gateway import NotificationGateway, NotificationBlocked


class MeetingCopilotTests(unittest.TestCase):
    def test_consent_required_and_raw_transcript_not_returned(self):
        transcript = "Alex: Jordan will deliver the test report Friday."
        copilot = MeetingCopilot(
            lambda text: [{"title": "Deliver test report", "assignee": "Jordan", "due": "Friday"}],
            consent_verifier=lambda meeting_id, owner_id: meeting_id == "meeting-1" and owner_id == "owner",
            extractor_is_local=True,
        )
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(transcript, meeting_id="meeting-1",
                                       participant_consent=False, owner_id="owner")
        result = copilot.process_transcript(transcript, meeting_id="meeting-1",
                                            participant_consent=True, owner_id="owner")
        self.assertFalse(result["raw_transcript_retained"])
        self.assertFalse(result["external_followups_sent"])
        self.assertNotIn(transcript, str(result))
        self.assertEqual(result["action_items"][0]["status"], "draft_requires_owner_review")

    def test_unverified_consent_or_remote_extractor_is_blocked(self):
        transcript = "Private meeting transcript."
        remote = MeetingCopilot(lambda _text: [], consent_verifier=lambda *_: True,
                                extractor_is_local=False)
        with self.assertRaises(MeetingBlocked):
            remote.process_transcript(transcript, meeting_id="m1",
                                      participant_consent=True, owner_id="owner")
        unverified = MeetingCopilot(lambda _text: [], consent_verifier=lambda *_: False,
                                    extractor_is_local=True)
        with self.assertRaises(MeetingBlocked):
            unverified.process_transcript(transcript, meeting_id="m1",
                                          participant_consent=True, owner_id="owner")


class FakeGovernedEngine:
    def __init__(self, status="VERIFIED", accepted=True):
        self.status = status
        self.accepted = accepted
        self.calls = []

    def run(self, objective, inputs, *, approval_record=None):
        self.calls.append((objective, dict(inputs), approval_record))
        return {
            "status": self.status,
            "receipt_sha256": "a" * 64,
            "outputs": {"accepted": self.accepted, "provider_receipt": "test"},
        }


class NotificationGatewayTests(unittest.TestCase):
    def test_signed_governed_approval_is_required_before_send(self):
        engine = FakeGovernedEngine()
        gateway = NotificationGateway({"sms"}, policy=lambda *_: "AUTO_ALLOW",
                                      governed_engine=engine)
        pending = gateway.deliver("sms", "+15555550123", "Hello")
        self.assertEqual(pending["status"], "awaiting_approval")
        self.assertEqual(engine.calls, [])
        delivered = gateway.deliver("sms", "+15555550123", "Hello",
                                    approval_record={"signed": "approval"})
        self.assertTrue(delivered["sent"])
        self.assertEqual(engine.calls[0][0], "notification:sms")

    def test_blocked_unconnected_and_unverified_channel_never_report_sent(self):
        engine = FakeGovernedEngine()
        blocked = NotificationGateway({"sms"}, policy=lambda *_: "BLOCK",
                                      governed_engine=engine)
        with self.assertRaises(NotificationBlocked):
            blocked.deliver("sms", "+15555550123", "Hello",
                            approval_record={"signed": "approval"})
        with self.assertRaises(NotificationBlocked):
            blocked.deliver("slack", "channel", "Hello",
                            approval_record={"signed": "approval"})
        unverified = NotificationGateway({"sms"}, policy=lambda *_: "AUTO_ALLOW",
                                         governed_engine=FakeGovernedEngine(status="FAILED"))
        with self.assertRaises(NotificationBlocked):
            unverified.deliver("sms", "+15555550123", "Hello",
                               approval_record={"signed": "approval"})
        self.assertEqual(engine.calls, [])


if __name__ == "__main__":
    unittest.main()
