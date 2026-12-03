import unittest
from hashlib import sha256

from buddy.bootcamp.division_source_plan import build_division_source_plan
from buddy.bootcamp.source_registry import SourceKind, SourceRecord


def registry():
    return {"divisions": [{"id": i, "name": f"Division{i}"} for i in range(1, 66)]}


def source(source_id="dreamco-course"):
    return SourceRecord(
        source_id=source_id, kind=SourceKind.BOOTCAMP,
        title="DreamCo owned lesson", uri="https://dreamco.example/lesson",
        license_id="proprietary", rights_basis="DreamCo authored and owns lesson",
        commercial_use=True, redistribution_allowed=False,
        permission_evidence="dreamco-authorship:lesson-ownership-v1",
        content_sha256=sha256(b"lesson").hexdigest(),
        retrieved_at="2026-12-02T00:00:00Z",
        terms_reviewed_at="2026-12-02T00:00:00Z", owner_or_author="DreamCo",
    )


class DivisionSourcePlanTests(unittest.TestCase):
    def test_emits_all_65_lanes_and_only_explicit_assignments(self):
        plan = build_division_source_plan(
            registry(), [source()], {"dreamco-course": [1, 26]}
        )
        self.assertEqual(len(plan["divisions"]), 65)
        self.assertEqual(plan["covered_division_count"], 2)
        self.assertEqual(plan["divisions"][0]["approved_source_count"], 1)
        self.assertEqual(plan["divisions"][1]["approved_source_count"], 0)
        self.assertEqual(plan["divisions"][25]["approved_source_count"], 1)
        evidence = plan["divisions"][0]["sources"][0]
        self.assertEqual(evidence["content_sha256"], sha256(b"lesson").hexdigest())
        self.assertEqual(evidence["license_id"], "proprietary")
        self.assertEqual(evidence["revision_id"], "")
        self.assertFalse(plan["training_started"])

    def test_google_discovery_does_not_make_lane_training_eligible(self):
        google = source("google-result")
        google = SourceRecord(**{**google.__dict__, "kind": SourceKind.GOOGLE})
        plan = build_division_source_plan(
            registry(), [google], {"google-result": [3]}
        )
        self.assertFalse(plan["divisions"][2]["training_eligible"])
        self.assertEqual(plan["divisions"][2]["sources"][0]["decision"], "discovery_only")

    def test_rejects_registry_not_exactly_65(self):
        with self.assertRaises(ValueError):
            build_division_source_plan({"divisions": []}, [], {})

    def test_rejects_unknown_source_assignment(self):
        with self.assertRaises(ValueError):
            build_division_source_plan(registry(), [], {"missing": [1]})

    def test_rejects_unknown_division_assignment(self):
        with self.assertRaises(ValueError):
            build_division_source_plan(
                registry(), [source()], {"dreamco-course": [66]}
            )

    def test_assignment_iterators_are_consumed_once(self):
        plan = build_division_source_plan(
            registry(), [source()], {"dreamco-course": iter([1, 26])}
        )
        self.assertEqual(plan["covered_division_count"], 2)

    def test_rejects_boolean_division_ids(self):
        bad = registry()
        bad["divisions"][0]["id"] = True
        with self.assertRaisesRegex(ValueError, "unique integers"):
            build_division_source_plan(bad, [], {})

    def test_unassigned_source_is_not_smeared_across_lanes(self):
        plan = build_division_source_plan(registry(), [source()], {})
        self.assertEqual(plan["covered_division_count"], 0)
        self.assertEqual(len(plan["uncovered_division_ids"]), 65)


if __name__ == "__main__":
    unittest.main()
