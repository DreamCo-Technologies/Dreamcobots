import importlib
import unittest

signals = importlib.import_module("stages.09_watchtower.real_estate_signals")
normalize = signals.normalize_property_signal
score = signals.score_property_signal


def record(**updates):
    data = {
        "property_id": "parcel-123",
        "jurisdiction": "WI",
        "signal": "foreclosure_auction_notice",
        "source_name": "County public notice portal",
        "source_record_id": "notice-456",
        "source_url": "https://records.example.gov/notices/456",
        "observed_at": "2026-12-12T12:00:00-06:00",
        "provenance_verified": True,
        "terms_reviewed": True,
        "explicitly_marketed_for_sale": True,
        "seller_or_representative_authority_verified": True,
        "jurisdiction_status": "APPROVED_FOR_THIS_WORKFLOW",
        "owner_name": "Example Person",
        "owner_phone": "555-0100",
    }
    data.update(updates)
    return data


class PropertySignalTests(unittest.TestCase):
    def test_verified_foreclosure_listing_is_property_evidence_only(self):
        normalized = normalize(record())
        result = score(normalized)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["points"], 12)
        self.assertFalse(result["seller_motivation_verified"])
        self.assertFalse(result["automatic_contact_allowed"])
        self.assertNotIn("owner_name", normalized)
        self.assertNotIn("owner_phone", normalized)

    def test_probate_death_will_and_divorce_are_not_scored(self):
        for signal in ("probate", "death", "will", "divorce", "deceased_owner"):
            normalized = normalize(record(signal=signal))
            self.assertFalse(normalized["accepted"])
            self.assertEqual(score(normalized)["points"], 0)

    def test_estate_property_requires_explicit_listing_and_authority(self):
        normalized = normalize(record(
            signal="estate_property_listing",
            seller_or_representative_authority_verified=False,
        ))
        result = score(normalized)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["points"], 0)

    def test_unreviewed_jurisdiction_blocks_points(self):
        normalized = normalize(record(jurisdiction_status="NOT_REVIEWED"))
        self.assertFalse(score(normalized)["eligible"])

    def test_unverified_source_blocks_points(self):
        normalized = normalize(record(provenance_verified=False))
        self.assertEqual(score(normalized)["points"], 0)

    def test_naive_timestamp_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize(record(observed_at="2026-12-12T12:00:00"))

    def test_non_https_source_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize(record(source_url="http://records.example.gov/456"))


if __name__ == "__main__":
    unittest.main()
