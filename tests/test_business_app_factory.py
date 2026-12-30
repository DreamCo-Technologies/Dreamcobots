import hashlib
import json
import tempfile
import zipfile
import unittest
from unittest.mock import patch
from pathlib import Path

from businesses.core.productivity_router import BusinessProductivityRouter
from businesses.core.role_app_synthesizer import RoleAppSynthesizer
from core.reverse_business_bridge import ReverseBusinessBridge
from core.youtube_legal_gate import YouTubeLegalComplianceGate
from tools.dreamco_factory_cli import inspect_drop_target

class BusinessFactoryTests(unittest.TestCase):
    def test_unknown_task_defaults_to_copilot(self):
        route = BusinessProductivityRouter().classify_task("handle unusual customer request")
        self.assertEqual(route["execution_mode"], "HUMAN_AI_COPILOT")

    def test_physical_task_does_not_dispatch_robot_without_verified_capability(self):
        route = BusinessProductivityRouter().classify_task("pack and deliver an order")
        self.assertEqual(route["execution_mode"], "HUMAN_AI_COPILOT")
        self.assertIn("independently verified", route["execution_rationale"])
        declared = BusinessProductivityRouter().classify_task({
            "description": "pack and deliver an order", "robot_capability_verified": True
        })
        self.assertEqual(declared["execution_mode"], "HUMAN_AI_COPILOT")

    def test_no_invented_productivity_gain(self):
        blueprint = BusinessProductivityRouter().organize_business("Example", "Retail", [
            {"role_id": "CLERK", "role_title": "Clerk", "raw_tasks": ["audit invoice"]}
        ])
        self.assertIsNone(blueprint["employees"][0]["tasks"][0]["productivity_gain_pct"])

    def test_business_id_is_opaque_and_generated_app_is_inert(self):
        with tempfile.TemporaryDirectory() as tmp:
            blueprint = BusinessProductivityRouter().organize_business("Private Co", "Retail", [
                {"role_id": "OPS", "role_title": "Ops", "raw_tasks": ["schedule work"]}
            ])
            paths = RoleAppSynthesizer(Path(tmp)).build_apps_for_business(blueprint)
            self.assertEqual(len(blueprint["business_id"]), 32)
            source = Path(paths[0]).read_text()
            self.assertIn('"execution_enabled": False', source)
            self.assertIn('"DRAFT_ONLY"', source)
            self.assertTrue((Path(paths[0]).parent / "requirements.txt").is_file())
            self.assertTrue((Path(paths[0]).parent / "README.md").is_file())

    def test_reverse_engineering_does_not_claim_clean_room(self):
        result = ReverseBusinessBridge().reverse_engineer_legacy_workflow(
            "legacy.csv", [{"customer_email": "private@example.com", "amount": 10}], [])
        self.assertFalse(result["clean_room_verified"])
        self.assertNotIn("private@example.com", json.dumps(result))

    def test_youtube_gate_fails_closed_without_proof(self):
        gate = YouTubeLegalComplianceGate()
        with patch.object(gate, "check_video_trainability", return_value={"allowed": False}):
            result = gate.evaluate(video_id="", channel_id="channel", intended_use="MODEL_TRAINING")
        self.assertFalse(result["allowed"])
        self.assertFalse(result["raw_video_download_allowed"])


    def test_zip_inspection_lists_paths_without_extracting_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "legacy.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("exports/orders.csv", "customer_email,amount\nprivate@example.com,50")
            result = inspect_drop_target(str(archive_path), None)
            self.assertIn("archive_files", result["inferred_schema"])
            self.assertNotIn("private@example.com", json.dumps(result))
            self.assertFalse(result["clean_room_verified"])


    def test_business_knowledge_graph_is_preserved_and_compiled_per_role(self):
        context = {
            "workflow_summary": "Customer intake flows to estimate, approval, and service delivery.",
            "departments": [{"department_id": "SERVICE", "name": "Service"}],
            "approved_tools": [{"tool_id": "CRM", "name": "CRM", "approval_status": "approved"}],
            "sops": [{"sop_id": "SOP-1", "title": "Quote approval", "steps": ["Draft", "Review"]}],
            "revenue_bottlenecks": [{"bottleneck_id": "BOT-1", "description": "Quote turnaround"}],
            "workflow_edges": [{"from_node": "intake", "to_node": "quote", "relationship": "feeds"}]
        }
        blueprint = BusinessProductivityRouter().organize_business("Example Auto", "Automotive", [
            {"role_id": "ADVISOR", "role_title": "Service Advisor", "raw_tasks": [
                {"description": "Draft a repair estimate", "frequency": "daily"},
                {"description": "Follow up on quote approval", "frequency": "daily"}
            ]}
        ], business_context=context)
        self.assertEqual(blueprint["business_knowledge_graph"]["departments"][0]["name"], "Service")
        jobs = ReverseBusinessBridge().compile_vibe_coding_spec(
            blueprint, {"inferred_schema": {"vin": ["str"]}}
        )
        self.assertEqual(len(jobs), 1)
        self.assertEqual(len(jobs[0]["tasks"]), 2)
        self.assertIn("business_knowledge_graph", jobs[0])

if __name__ == "__main__":
    unittest.main()
