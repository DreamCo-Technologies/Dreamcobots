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


class FakeApprovalGate:
    def __init__(self):
        self.calls = []

    def verify_and_consume(self, record, **bindings):
        if record != {"signed": "approval"}:
            raise PermissionError("invalid test approval")
        self.calls.append(bindings)


class FakeChannel:
    def __init__(self, accepted=True):
        self.accepted = accepted
        self.sent = []

    def send(self, recipient, message, metadata):
        self.sent.append((recipient, message, dict(metadata)))
        return {"accepted": self.accepted, "provider_id": "test-1"}


class NotificationGatewayTests(unittest.TestCase):
    def setUp(self):
        self.gate = FakeApprovalGate()
        self.channel = FakeChannel()
        self.gateway = NotificationGateway(
            {"sms": self.channel},
            policy=lambda *_: "AUTO_ALLOW",
            approval_gate=self.gate,
            principal_id="owner-1",
            commit_sha="a" * 40,
        )

    def test_signed_one_use_approval_is_required_before_send(self):
        pending = self.gateway.deliver("sms", "+15555550123", "Hello")
        self.assertEqual(pending["status"], "awaiting_approval")
        self.assertEqual(self.channel.sent, [])
        delivered = self.gateway.deliver("sms", "+15555550123", "Hello",
                                         approval_record={"signed": "approval"})
        self.assertTrue(delivered["sent"])
        self.assertEqual(self.gate.calls[0]["capability_id"], "dreamco.notification_send")
        self.assertEqual(self.gate.calls[0]["required_scope"], "external:notification_send")
        self.assertEqual(len(self.channel.sent), 1)

    def test_blocked_unconnected_and_unconfirmed_channel_never_report_sent(self):
        blocked = NotificationGateway(
            {"sms": self.channel}, policy=lambda *_: "BLOCK",
            approval_gate=self.gate, principal_id="owner-1", commit_sha="a" * 40,
        )
        with self.assertRaises(NotificationBlocked):
            blocked.deliver("sms", "+15555550123", "Hello",
                            approval_record={"signed": "approval"})
        with self.assertRaises(NotificationBlocked):
            self.gateway.deliver("slack", "channel", "Hello",
                                 approval_record={"signed": "approval"})
        failing_channel = FakeChannel(accepted=False)
        failing = NotificationGateway(
            {"sms": failing_channel}, policy=lambda *_: "AUTO_ALLOW",
            approval_gate=self.gate, principal_id="owner-1", commit_sha="a" * 40,
        )
        with self.assertRaises(NotificationBlocked):
            failing.deliver("sms", "+15555550123", "Hello",
                            approval_record={"signed": "approval"})


if __name__ == "__main__":
    unittest.main()
