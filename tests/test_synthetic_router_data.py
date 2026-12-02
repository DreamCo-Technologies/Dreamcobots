import unittest
from pathlib import Path

from tools.generate_synthetic_router_data import (
    HOLDOUT_TEMPLATES,
    TRAIN_TEMPLATES,
    build_records,
    load_canonical_sources,
)

ROOT = Path(__file__).resolve().parents[1]


class SyntheticRouterDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.divisions, cls.profiles, cls.source_hashes = load_canonical_sources(ROOT)

    def test_canonical_profiles_include_commandcore_and_all_55_domains(self):
        self.assertEqual(len(self.profiles), 55)
        self.assertIn("CommandCore", self.profiles)
        self.assertEqual(self.profiles["CommandCore"]["focus_areas"][0], "orchestration")

    def test_canonical_registry_generates_825_disjoint_router_tasks(self):
        rows = build_records(self.divisions, self.profiles, owner_approved=False, source_hashes=self.source_hashes)
        self.assertEqual(len(self.divisions), 55)
        self.assertEqual(len(rows), 825)
        self.assertEqual(sum(row["split"] == "train" for row in rows), 660)
        self.assertEqual(sum(row["split"] == "holdout" for row in rows), 165)
        self.assertEqual(len({row["record_id"] for row in rows}), 825)
        self.assertEqual(
            {row["template_family"] for row in rows if row["split"] == "train"},
            {f"train_{i:02d}" for i in range(len(TRAIN_TEMPLATES))},
        )
        self.assertEqual(
            {row["template_family"] for row in rows if row["split"] == "holdout"},
            {f"holdout_{i:02d}" for i in range(len(HOLDOUT_TEMPLATES))},
        )

    def test_dataset_is_not_training_authorized_by_default(self):
        rows = build_records(self.divisions, self.profiles, owner_approved=False, source_hashes=self.source_hashes)
        self.assertTrue(all(row["training_authorized"] is False for row in rows))
        self.assertTrue(all(row["rights_status"] == "pending_owner_attestation" for row in rows))
        self.assertTrue(all(row["approval"]["cryptographic_signature"] == "not_present" for row in rows))

    def test_explicit_owner_approval_is_required_to_authorize_synthetic_router_rows(self):
        rows = build_records(self.divisions, self.profiles, owner_approved=True, source_hashes=self.source_hashes)
        self.assertTrue(all(row["training_authorized"] is True for row in rows))
        self.assertTrue(all(row["rights_status"] == "dreamco_generated_internal" for row in rows))
        self.assertTrue(all(row["split"] in {"train", "holdout"} for row in rows))

    def test_missing_division_profile_fails_closed(self):
        profiles = dict(self.profiles)
        profiles.pop(self.divisions[0]["name"])
        with self.assertRaisesRegex(ValueError, "profile missing"):
            build_records(self.divisions, profiles, owner_approved=True, source_hashes=self.source_hashes)


if __name__ == "__main__":
    unittest.main()
