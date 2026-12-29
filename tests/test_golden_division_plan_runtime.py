import tempfile
import unittest
from pathlib import Path

from buddy.runtime.golden_division import GoldenDivisionEngine, verify_receipt
from tools.audit_division_plan_runtime import audit, feature_state
from tools.bootstrap_golden_divisions import bootstrap


class GoldenDivisionPlanRuntimeTests(unittest.TestCase):
    def test_actual_roster_layers_and_feature_page(self):
        result = audit(selected_division="DreamCodeLab", feature_offset=200)
        self.assertEqual(
            (
                result["canonical_programs"],
                result["supplemental_domains"],
                result["domain_divisions"],
                result["masterbot_lanes"],
                result["runtime_divisions"],
            ),
            (45, 10, 55, 65, 57),
        )
        self.assertEqual(
            result["adjacent_runtime_divisions"], ["Dream3D", "GrokTeammates"]
        )
        self.assertEqual(result["independent_platform_runtime_verified"], 0)
        self.assertFalse(result["production_ready"])
        row = next(r for r in result["divisions"] if r["domain"] == "DreamCodeLab")
        self.assertEqual(len(row["feature_details"]), 200)
        self.assertEqual(row["feature_next_offset"], 400)
        self.assertEqual(row["feature_runtime_verified_by_this_audit"], 0)
        self.assertEqual(sum(row["metadata_linkage"].values()), row["planned_features"])

    def test_missing_or_conflicting_feature_mapping_never_promotes(self):
        manifests = {"bot": {"division": "A", "capabilities": ["task"]}}
        self.assertEqual(
            feature_state({"name": "task", "source_bot_slug": "bot"}, manifests, "A"),
            "DECLARATION_LINKED_NOT_FEATURE_TESTED",
        )
        self.assertEqual(
            feature_state({"name": "task", "source_bot_slug": "bot"}, manifests, "B"),
            "SOURCE_BOT_DIVISION_MISMATCH",
        )
        self.assertEqual(
            feature_state({"name": "other", "source_bot_slug": "bot"}, manifests, "A"),
            "NOT_LINKED_TO_EXPANDED_RUNTIME_PROFILE",
        )
        self.assertEqual(
            feature_state(
                {"name": "task", "source_bot_slug": "missing"}, manifests, "A"
            ),
            "MISSING_SOURCE_BOT",
        )
        self.assertEqual(
            feature_state({"name": []}, manifests, "A"), "INVALID_DECLARATION"
        )

    def test_actual_shared_runtime_smoke_is_not_feature_proof(self):
        result = audit(run_smoke=True, selected_division="CommandCore")
        row = next(r for r in result["divisions"] if r["domain"] == "CommandCore")
        self.assertTrue(row["generic_smoke"])
        self.assertTrue(
            all(x["status"] == "PASS_GENERIC_OFFLINE" for x in row["generic_smoke"])
        )
        self.assertTrue(all(x["run_id"] for x in row["generic_smoke"]))
        self.assertEqual(row["feature_runtime_verified_by_this_audit"], 0)

    def test_receipt_replay_is_immutable_and_handler_cannot_promote(self):
        class ClaimingEngine(GoldenDivisionEngine):
            def execute_domain_logic(self, payload):
                return {
                    "status": "PRODUCTION_READY",
                    "division_id": "wrong-owner",
                    "domain_capabilities_verified": True,
                    "evidence_scope": "self_claim",
                }

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bootstrap(Path("config/masterbot-65-registry.json"), root, apply=True)
            division = next(root.glob("001_*"))
            engine = ClaimingEngine(division)
            first = engine.run({"action": "execute_domain_task"})
            self.assertEqual(first["status"], "UNVERIFIED")
            self.assertEqual(first["output_summary"]["division_id"], engine.division_id)
            self.assertFalse(first["output_summary"]["domain_capabilities_verified"])
            self.assertTrue(verify_receipt(first))
            first["output_summary"]["domain_capabilities_verified"] = True
            self.assertFalse(verify_receipt(first))
            replay = engine.run({"action": "execute_domain_task"})
            self.assertFalse(replay["output_summary"]["domain_capabilities_verified"])
            self.assertTrue(verify_receipt(replay))


if __name__ == "__main__":
    unittest.main()
