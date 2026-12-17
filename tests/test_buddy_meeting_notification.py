from __future__ import annotations

import unittest

from buddy.orchestrator.meeting_copilot import MeetingCopilot, MeetingBlocked
from buddy.runtime.notification_gateway import NotificationGateway, NotificationBlocked


class MeetingCopilotTests(unittest.TestCase):
    @staticmethod
    def verify_once(record, scope):
        if record.get("signature_valid") is not True or record.get("consumed") is True:
            return False
        if record.get("owner_id") != scope["owner_id"]:
            return False
        if record.get("meeting_id") != scope["meeting_id"]:
            return False
        if record.get("transcript_sha256") != scope["transcript_sha256"]:
            return False
        participants = set(record.get("participant_ids", []))
        consented = set(record.get("consented_participant_ids", []))
        if not participants or participants != consented:
            return False
        record["consumed"] = True
        return True

    def test_signed_participant_consent_is_bound_to_owner_meeting_and_transcript(self):
        import hashlib

        transcript = "Alex: Jordan will deliver the test report Friday."
        copilot = MeetingCopilot(
            lambda text: [{"title": "Deliver test report", "assignee": "Jordan", "due": "Friday"}],
            consent_verifier=self.verify_once,
        )
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(
                transcript, meeting_id="meeting-1", consent_evidence=None, owner_id="owner"
            )
        evidence = {
            "signature_valid": True,
            "owner_id": "owner",
            "meeting_id": "meeting-1",
            "transcript_sha256": hashlib.sha256(transcript.encode()).hexdigest(),
            "participant_ids": ["owner", "alex"],
            "consented_participant_ids": ["owner", "alex"],
        }
        result = copilot.process_transcript(
            transcript, meeting_id="meeting-1", consent_evidence=evidence, owner_id="owner"
        )
        self.assertFalse(result["raw_transcript_retained"])
        self.assertFalse(result["external_followups_sent"])
        self.assertNotIn(transcript, str(result))
        self.assertEqual(result["action_items"][0]["status"], "draft_requires_owner_review")
        self.assertTrue(evidence["consumed"])
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(
                transcript, meeting_id="meeting-1", consent_evidence=evidence, owner_id="owner"
            )

    def test_missing_or_mismatched_consent_verifier_fails_closed(self):
        transcript = "A short consented meeting transcript."
        evidence = {
            "signature_valid": True,
            "owner_id": "other-owner",
            "meeting_id": "meeting-1",
            "transcript_sha256": "0" * 64,
            "participant_ids": ["owner"],
            "consented_participant_ids": ["owner"],
        }
        copilot = MeetingCopilot(lambda _text: [], consent_verifier=self.verify_once)
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(
                transcript, meeting_id="meeting-1", consent_evidence=evidence, owner_id="owner"
            )
        without_verifier = MeetingCopilot(lambda _text: [])
        with self.assertRaises(MeetingBlocked):
            without_verifier.process_transcript(
                transcript, meeting_id="meeting-1", consent_evidence=evidence, owner_id="owner"
            )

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


class FakeChannel:
    def __init__(self):
        self.sent = []

    def send(self, recipient, message, metadata):
        self.sent.append((recipient, message))
        return {"accepted": True, "provider_id": "test-1"}


class NotificationGatewayTests(unittest.TestCase):
    @staticmethod
    def verify_once(record, action):
        if (
            record.get("signature_valid") is not True
            or record.get("unused") is not True
            or record.get("action") != action["action"]
            or record.get("recipient") != action["recipient"]
        ):
            return False
        record["unused"] = False
        return True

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
        approval = {"signature_valid": True, "unused": True,
                    "action": "notification:sms", "recipient": "+15555550123"}
        delivered = gateway.deliver(
            "sms", "+15555550123", "Hello", approval_record=approval
        )
        self.assertTrue(delivered["sent"])
        self.assertFalse(approval["unused"])
        with self.assertRaises(NotificationBlocked):
            gateway.deliver("sms", "+15555550123", "Hello", approval_record=approval)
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
