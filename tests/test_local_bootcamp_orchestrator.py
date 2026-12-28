from __future__ import annotations

import ast
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.bootcamp.local_first_orchestrator import (
    AUTH_SCHEMA,
    BootcampPlanError,
    build_readiness_plan,
    write_readiness_plan,
)


class LocalBootcampOrchestratorTests(unittest.TestCase):
    def fixture_root(self, root: Path) -> None:
        (root / "config").mkdir()
        (root / "config/masterbot-65-registry.json").write_text(json.dumps({
            "canonical_count": 65,
            "divisions": [{"id": i, "name": f"Division{i}"} for i in range(1, 66)],
        }), encoding="utf-8")
        (root / "config/division-model-productization.json").write_text(json.dumps({
            "canonical_registry": "config/masterbot-65-registry.json",
        }), encoding="utf-8")
        (root / "config/dreamco-first-party-training-factory.json").write_text(json.dumps({
            "division_count": 65,
            "seed_corpus": {
                "rights_status": "PENDING_HUMAN_REVIEW",
                "training_permission": "NOT_GRANTED",
                "training_started": False,
            },
        }), encoding="utf-8")
        (root / "config/dreamco-universal-capability-taxonomy.json").write_text(json.dumps({
            "schema": "dreamco.universal_capability_taxonomy.v1",
            "ownership_class": "dreamco_owned",
            "capability_domains": [{"id": "domain"}],
            "curriculum_modules": [{"id": "M01"}],
            "exercise_types": [{"id": "E01"}],
            "project_types": [{"id": "P01"}],
            "assessment_types": [{"id": "A01"}],
            "actor_modes": [{"id": "human_ai"}],
            "mastery_policy": {"training_weight_updates_authorized": False},
        }), encoding="utf-8")

    def add_authorized_lane(self, root: Path, division_id: int) -> None:
        inputs = root / "local-inputs" / str(division_id)
        inputs.mkdir(parents=True)
        for name in (
            "dataset-manifest.json", "dataset-manifest.sig", "policy-public.pem",
            "recipe.json", "run-ticket.json", "run-ticket.sig",
            "run-ticket-public.pem", "teacher-policy.json",
        ):
            (inputs / name).write_text("{}", encoding="utf-8")
        (inputs / "tokenizer").mkdir()
        config_path = root / "config/local-bootcamp-authorizations.json"
        if config_path.exists():
            payload = json.loads(config_path.read_text(encoding="utf-8"))
        else:
            payload = {"schema": AUTH_SCHEMA, "lanes": []}
        payload["lanes"].append({
            "division_id": division_id,
            "dataset_manifest": f"local-inputs/{division_id}/dataset-manifest.json",
            "dataset_signature": f"local-inputs/{division_id}/dataset-manifest.sig",
            "policy_public_key": f"local-inputs/{division_id}/policy-public.pem",
            "recipe": f"local-inputs/{division_id}/recipe.json",
            "tokenizer_dir": f"local-inputs/{division_id}/tokenizer",
            "run_ticket": f"local-inputs/{division_id}/run-ticket.json",
            "run_ticket_signature": f"local-inputs/{division_id}/run-ticket.sig",
            "run_ticket_public_key": f"local-inputs/{division_id}/run-ticket-public.pem",
            "teacher_policy": f"local-inputs/{division_id}/teacher-policy.json",
            "rights_review": {
                "approved": True,
                "reviewer": "reviewer-test",
                "approval_reference": "RIGHTS-TEST-1",
                "evidence_reference": "evidence/rights-test.json",
            },
            "compute_budget": {
                "approved": True,
                "max_cost_usd": 0,
                "max_wall_hours": 1,
            },
        })
        config_path.write_text(json.dumps(payload), encoding="utf-8")

    def test_emits_all_65_lanes_and_blocks_missing_authorizations(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture_root(root)
            plan = build_readiness_plan(root)
        self.assertEqual(plan["division_count"], 65)
        self.assertEqual(len(plan["lanes"]), 65)
        self.assertEqual(plan["blocked_divisions"], 65)
        self.assertEqual(plan["ready_for_foundry_preflight"], 0)
        self.assertTrue(all(row["readiness_status"] == "BLOCKED" for row in plan["lanes"]))
        self.assertTrue(all(row["training_started"] is False for row in plan["lanes"]))
        self.assertTrue(all(row["curriculum_status"] == "SHARED_FOUNDATION_TEMPLATE_NOT_DOMAIN_AUTHORED" for row in plan["lanes"]))
        self.assertTrue(all(row["curriculum"]["mastery_awarded"] is False for row in plan["lanes"]))
        self.assertEqual(plan["curriculum_foundation"]["module_count"], 1)
        self.assertFalse(plan["external_network_required"])
        self.assertFalse(plan["huggingface_hub_required"])

    def test_one_complete_lane_becomes_preflight_ready_not_trained(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture_root(root)
            self.add_authorized_lane(root, 7)
            plan = build_readiness_plan(root)
        lane = plan["lanes"][6]
        self.assertEqual(lane["readiness_status"], "READY_FOR_FOUNDRY_PREFLIGHT")
        self.assertEqual(plan["ready_for_foundry_preflight"], 1)
        self.assertFalse(lane["training_started"])
        self.assertFalse(lane["weights_updated"])
        self.assertEqual(lane["holdout_evaluation"], "NOT_RUN")
        self.assertEqual(lane["release_status"], "NOT_AUTHORIZED")

    def test_rejects_duplicate_or_unknown_authorization_lanes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture_root(root)
            self.add_authorized_lane(root, 7)
            config_path = root / "config/local-bootcamp-authorizations.json"
            payload = json.loads(config_path.read_text(encoding="utf-8"))
            payload["lanes"].append(payload["lanes"][0])
            config_path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(BootcampPlanError):
                build_readiness_plan(root)

    def test_rejects_noncanonical_registry_count(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture_root(root)
            path = root / "config/masterbot-65-registry.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["divisions"].pop()
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(BootcampPlanError):
                build_readiness_plan(root)

    def test_readiness_planner_does_not_need_network(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture_root(root)
            with patch.object(socket.socket, "connect", side_effect=AssertionError("network used")):
                plan = build_readiness_plan(root)
        self.assertEqual(plan["division_count"], 65)

    def test_core_modules_do_not_import_hub_or_transformers_packages(self):
        root = Path(__file__).resolve().parents[1]
        paths = [
            root / "buddy/bootcamp/local_first_orchestrator.py",
            root / "scripts/run_local_bootcamp.py",
        ]
        for path in paths:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            self.assertFalse({"huggingface_hub", "transformers"} & imported)

    def test_writes_atomic_local_readiness_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture_root(root)
            plan = write_readiness_plan(root)
            target = root / "local_bootcamp_artifacts/local_bootcamp_readiness.json"
            saved = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(saved["division_count"], 65)
        self.assertEqual(plan["output_path"], "local_bootcamp_artifacts/local_bootcamp_readiness.json")


if __name__ == "__main__":
    unittest.main()
