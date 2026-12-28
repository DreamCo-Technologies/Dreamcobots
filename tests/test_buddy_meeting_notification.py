from __future__ import annotations

import unittest

from buddy.orchestrator.meeting_copilot import MeetingBlocked, MeetingCopilot
from buddy.runtime.notification_gateway import NotificationBlocked, NotificationGateway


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
        if scope.get("processing_location") != "local":
            return False
        participants = set(record.get("participant_ids", []))
        consented = set(record.get("consented_participant_ids", []))
        if not participants or participants != consented:
            return False
        record["consumed"] = True
        return True

    def test_signed_participant_consent_is_bound_to_owner_meeting_transcript_and_local_processing(
        self,
    ):
        import hashlib

        transcript = "Alex: Jordan will deliver the test report Friday."
        copilot = MeetingCopilot(
            lambda _text: [
                {"title": "Deliver test report", "assignee": "Jordan", "due": "Friday"}
            ],
            consent_verifier=self.verify_once,
        )
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(
                transcript,
                meeting_id="meeting-1",
                consent_evidence=None,
                owner_id="owner",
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
            transcript,
            meeting_id="meeting-1",
            consent_evidence=evidence,
            owner_id="owner",
        )
        self.assertFalse(result["raw_transcript_retained"])
        self.assertFalse(result["external_followups_sent"])
        self.assertNotIn(transcript, str(result))
        self.assertEqual(
            result["action_items"][0]["status"], "draft_requires_owner_review"
        )
        self.assertTrue(evidence["consumed"])
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(
                transcript,
                meeting_id="meeting-1",
                consent_evidence=evidence,
                owner_id="owner",
            )

    def test_owner_or_participant_mismatch_fails_closed(self):
        import hashlib

        transcript = "Private meeting transcript."
        evidence = {
            "signature_valid": True,
            "owner_id": "other-owner",
            "meeting_id": "meeting-1",
            "transcript_sha256": hashlib.sha256(transcript.encode()).hexdigest(),
            "participant_ids": ["owner", "attendee"],
            "consented_participant_ids": ["owner"],
        }
        copilot = MeetingCopilot(lambda _text: [], consent_verifier=self.verify_once)
        with self.assertRaises(MeetingBlocked):
            copilot.process_transcript(
                transcript,
                meeting_id="meeting-1",
                consent_evidence=evidence,
                owner_id="owner",
            )
        without_verifier = MeetingCopilot(lambda _text: [])
        with self.assertRaises(MeetingBlocked):
            without_verifier.process_transcript(
                transcript,
                meeting_id="meeting-1",
                consent_evidence=evidence,
                owner_id="owner",
            )


class FakeApprovalGate:
    def __init__(self):
        self.calls = []
        self.consumed = set()

    def verify_and_consume(self, record, **bindings):
        signature = record.get("signed") if isinstance(record, dict) else None
        if signature != "approval" or signature in self.consumed:
            raise PermissionError("invalid or replayed test approval")
        self.consumed.add(signature)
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
        approval = {"signed": "approval"}
        delivered = self.gateway.deliver(
            "sms", "+15555550123", "Hello", approval_record=approval
        )
        self.assertTrue(delivered["sent"])
        self.assertEqual(
            self.gate.calls[0]["capability_id"], "dreamco.notification_send"
        )
        self.assertEqual(
            self.gate.calls[0]["required_scope"], "external:notification_send"
        )
        with self.assertRaisesRegex(
            NotificationBlocked, "notification_approval_denied"
        ):
            self.gateway.deliver(
                "sms", "+15555550123", "Hello", approval_record=approval
            )
        self.assertEqual(len(self.channel.sent), 1)

    def test_invalid_approval_is_blocked_without_consuming_or_sending(self):
        with self.assertRaisesRegex(
            NotificationBlocked, "notification_approval_denied"
        ):
            self.gateway.deliver(
                "sms", "+15555550123", "Hello", approval_record={"signed": "invalid"}
            )
        self.assertEqual(self.channel.sent, [])
        self.assertEqual(self.gate.calls, [])
        self.assertEqual(self.gate.consumed, set())

    def test_blocked_unconnected_and_unconfirmed_channel_never_report_sent(self):
        blocked = NotificationGateway(
            {"sms": self.channel},
            policy=lambda *_: "BLOCK",
            approval_gate=self.gate,
            principal_id="owner-1",
            commit_sha="a" * 40,
        )
        with self.assertRaises(NotificationBlocked):
            blocked.deliver(
                "sms", "+15555550123", "Hello", approval_record={"signed": "approval"}
            )
        with self.assertRaises(NotificationBlocked):
            self.gateway.deliver(
                "slack", "channel", "Hello", approval_record={"signed": "approval"}
            )
        failing_channel = FakeChannel(accepted=False)
        failing = NotificationGateway(
            {"sms": failing_channel},
            policy=lambda *_: "AUTO_ALLOW",
            approval_gate=self.gate,
            principal_id="owner-1",
            commit_sha="a" * 40,
        )
        with self.assertRaises(NotificationBlocked):
            failing.deliver(
                "sms", "+15555550123", "Hello", approval_record={"signed": "approval"}
            )


if __name__ == "__main__":
    unittest.main()
