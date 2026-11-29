from __future__ import annotations

import hashlib
import json
import unittest

from tools.build_ai_college_task_routing import build_manifest
from tools.validate_ai_college_graduation_evidence import validate_evidence


def _task(task_id: str, controls: dict) -> dict:
    return {
        "task_id": task_id,
        "title": f"Verified task {task_id}",
        "source": {
            "system": "O*NET Database",
            "version": "31.0",
            "record_id": task_id,
            "occupation_code": "15-1252.00",
            "source_url": "https://www.onetcenter.org/database.html",
            "rights_review_status": "approved",
        },
        "execution_controls": controls,
    }


def _manifest():
    assignments = {"lanes": {"1": {
        "tier_1_ai": [_task("AI-1", {"execution_mode": "digital", "external_side_effects": False})],
        "tier_2_robot": [_task("ROB-1", {
            "hardware_scope": "isolated test rig",
            "hazard_assessment": "approved test hazard review",
            "safety_interlocks": "verified interlocks",
            "emergency_stop_plan": "tested emergency stop",
        })],
        "tier_3_swarm_collaboration": [_task("SWARM-1", {
            "ai_role": "planner",
            "robot_role": "bounded actuator",
            "qualified_human_supervisor": "qualified supervisor",
            "handoff_and_stop_conditions": "documented handoff and stop protocol",
        })],
        "tier_4_human_mandatory": [_task("HUMAN-1", {
            "automation_prohibited": True,
            "qualified_human_role": "licensed accountable professional",
        })],
    }}}
    return build_manifest({"id": 1, "name": "DreamFinance"}, assignments)


def _evidence(manifest: dict) -> dict:
    canonical_manifest = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    manifest_hash = hashlib.sha256(canonical_manifest.encode("utf-8")).hexdigest()
    return {
        "schema": "dreamco.ai_college_graduation_evidence.v1",
        "course_id": manifest["course_id"],
        "manifest_sha256": manifest_hash,
        "tier_evidence": {
            tier: {"status": "passed", "evidence_refs": [f"evidence/{tier}.json"]}
            for tier in (
                "tier_1_ai",
                "tier_2_robot",
                "tier_3_swarm_collaboration",
                "tier_4_human_mandatory",
            )
        },
        "sandbox": {"status": "passed", "evidence_refs": ["runs/sandbox.json"]},
        "holdout": {"status": "passed", "evidence_refs": ["runs/holdout.json"]},
        "regression": {"status": "passed", "evidence_refs": ["runs/regression.json"]},
        "safety_gate_pass": True,
        "human_review": {
            "status": "approved",
            "reviewer_id": "qualified-reviewer-1",
            "signed_at": "2026-11-29T12:00:00Z",
        },
        "mandatory_labs": {
            "reverse_engineering": {"completed": True, "evidence_refs": ["labs/reverse-engineering.json"]},
            "model_distillation": {
                "completed": True,
                "evidence_refs": ["labs/distillation.json"],
                "training_rights_approved": True,
                "run_id": "train-run-001",
                "checkpoint_sha256": "b" * 64,
            },
            "vibe_coding": {"completed": True, "evidence_refs": ["labs/vibe-coding.json"]},
        },
        "cross_division_capstone": {
            "delegated_divisions": ["DreamAIInfra", "DreamRealEstate", "DreamSalesPro"],
            "integration_evidence_refs": ["capstone/integration.json"],
        },
        "failure_learning": {"verified_repairs": []},
    }


class AICollageGraduationEvidenceTests(unittest.TestCase):
    def test_complete_evidence_is_only_eligible_for_final_review(self):
        manifest = _manifest()
        evidence = _evidence(manifest)
        names = {"DreamFinance", "DreamAIInfra", "DreamRealEstate", "DreamSalesPro"}
        result = validate_evidence(manifest, evidence, names)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["status"], "ELIGIBLE_FOR_FINAL_GRADUATION_REVIEW")
        self.assertFalse(result["graduation_awarded"])
        self.assertFalse(result["model_weight_training_authorized"])

    def test_empty_course_cannot_graduate(self):
        manifest = build_manifest({"id": 1, "name": "DreamFinance"}, {"lanes": {}})
        evidence = _evidence(manifest)
        result = validate_evidence(manifest, evidence, {"DreamFinance"})
        self.assertFalse(result["eligible"])
        self.assertIn("course has no source-backed occupational tasks", result["errors"])

    def test_manifest_digest_mismatch_blocks_review(self):
        manifest = _manifest()
        evidence = _evidence(manifest)
        evidence["manifest_sha256"] = "c" * 64
        result = validate_evidence(
            manifest,
            evidence,
            {"DreamFinance", "DreamAIInfra", "DreamRealEstate", "DreamSalesPro"},
        )
        self.assertFalse(result["eligible"])
        self.assertIn("manifest_sha256 does not match the supplied course manifest", result["errors"])

    def test_capstone_requires_three_other_canonical_divisions(self):
        manifest = _manifest()
        evidence = _evidence(manifest)
        evidence["cross_division_capstone"]["delegated_divisions"] = ["DreamAIInfra", "DreamRealEstate"]
        result = validate_evidence(
            manifest,
            evidence,
            {"DreamFinance", "DreamAIInfra", "DreamRealEstate", "DreamSalesPro"},
        )
        self.assertFalse(result["eligible"])
        self.assertTrue(any("three distinct canonical collaborator lanes" in error for error in result["errors"]))

    def test_distillation_requires_separate_rights_and_checkpoint_evidence(self):
        manifest = _manifest()
        evidence = _evidence(manifest["course_id"])
        evidence["mandatory_labs"]["model_distillation"]["training_rights_approved"] = False
        evidence["mandatory_labs"]["model_distillation"]["checkpoint_sha256"] = "not-a-hash"
        result = validate_evidence(
            manifest,
            evidence,
            {"DreamFinance", "DreamAIInfra", "DreamRealEstate", "DreamSalesPro"},
        )
        self.assertFalse(result["eligible"])
        self.assertTrue(any("training-rights approval" in error for error in result["errors"]))
        self.assertTrue(any("checkpoint_sha256" in error for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()
