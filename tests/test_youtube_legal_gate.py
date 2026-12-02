import unittest
from unittest.mock import patch
from core.youtube_legal_gate import YouTubeLegalComplianceGate

class YouTubeRightsGateTests(unittest.TestCase):
    def test_trainability_requires_company_in_permitted_list(self):
        gate = YouTubeLegalComplianceGate(permitted_company_name="DreamCo Technologies")
        with patch.object(gate, "check_video_trainability", return_value={"allowed": True, "permitted": ["DreamCo Technologies"]}):
            self.assertTrue(gate.evaluate(video_id="abc", channel_id="chan", intended_use="MODEL_TRAINING")["allowed"])
        with patch.object(gate, "check_video_trainability", return_value={"allowed": False, "permitted": ["Other Company"]}):
            self.assertFalse(gate.evaluate(video_id="abc", channel_id="chan", intended_use="MODEL_TRAINING")["allowed"])

    def test_cc_metadata_is_not_a_training_override(self):
        gate = YouTubeLegalComplianceGate()
        with patch.object(gate, "check_video_trainability", return_value={"allowed": False}):
            result = gate.evaluate(video_id="abc", channel_id="chan", intended_use="MODEL_TRAINING")
        self.assertFalse(result["allowed"])

    def test_reference_extraction_fails_closed(self):
        result = YouTubeLegalComplianceGate().evaluate(video_id="abc", channel_id="chan", intended_use="EPHEMERAL_REFERENCE")
        self.assertFalse(result["allowed"])


    def test_trainability_permission_has_expiry_metadata(self):
        gate = YouTubeLegalComplianceGate()
        with patch.object(gate, "check_video_trainability", return_value={
            "allowed": True, "expires_at": "2030-01-31T00:00:00+00:00"
        }):
            result = gate.evaluate(video_id="abc", channel_id="chan", intended_use="MODEL_TRAINING")
        self.assertEqual(result["retention_days"], 30)
        self.assertEqual(result["expires_at"], "2030-01-31T00:00:00+00:00")

if __name__ == "__main__":
    unittest.main()
