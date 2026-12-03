import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas"


def sample_task():
    return {
        "schema": "dreamco.specialist_task.v1",
        "task_id": "7e57c6a4-6a4f-4a2a-8c1f-8c4c9d7d3a10",
        "capability_id": "dreamco.game_simulation",
        "operation": "advance_fixed_step_world",
        "target_repository": "DreamCo-Technologies/dreamco-game-simulation",
        "target_commit_sha": "a" * 40,
        "issued_at": "2026-12-03T12:00:00Z",
        "expires_at": "2026-12-03T12:01:00Z",
        "attempt": 1,
        "idempotency_key": "game-sim-task-000000000001",
        "orchestrator": {"repository": "DreamCo-Technologies/Dreamcobots", "component": "Buddy OS / CommandCore", "commit_sha": "b" * 40},
        "input": {"ticks": 10, "seed": 42},
        "data": {"classification": "public", "rights_status": "PUBLIC_DOMAIN", "source_refs": ["https://example.org/public-fixture"], "license_ids": ["CC0-1.0"]},
        "constraints": {"network_access": "deny", "filesystem_access": "workspace_read_only", "hardware_access": "deny", "max_duration_seconds": 120, "max_memory_mb": 256, "max_output_bytes": 1048576},
        "approval": {"required": True, "approved": True, "approval_id": "approval-123", "approved_by": "owner:test", "approved_at": "2026-12-03T12:00:00Z"},
        "signature": {"algorithm": "HMAC-SHA256", "key_id": "test-key", "value": "c" * 64},
    }


def sample_result(task):
    return {
        "schema": "dreamco.specialist_result.v1",
        "task_id": task["task_id"],
        "capability_id": task["capability_id"],
        "operation": task["operation"],
        "repository": task["target_repository"],
        "commit_sha": task["target_commit_sha"],
        "status": "succeeded",
        "started_at": "2026-12-03T12:00:00Z",
        "completed_at": "2026-12-03T12:00:00Z",
        "duration_ms": 10,
        "output": {"ticks_advanced": 10},
        "evidence": [{"kind": "test", "path": "tests/test_simulation_world.py", "sha256": "d" * 64, "size_bytes": 100, "description": "Unit test evidence"}],
        "execution": {"sandbox_profile": "network-disabled", "network_access_disabled": True, "filesystem_access": "workspace_read_only", "side_effects": [], "resource_usage": {"cpu_ms": 8, "peak_memory_mb": 32, "output_bytes": 128}},
        "error": None,
        "signature": {"algorithm": "HMAC-SHA256", "key_id": "test-key", "value": "e" * 64},
    }


class SpecialistEnvelopeSchemaTests(unittest.TestCase):
    def validate_schema(self, name, payload):
        schema = json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)

    def test_task_result_and_dispatch_receipt_schemas_are_valid(self):
        task = sample_task()
        result = sample_result(task)
        receipt = {
            "schema": "dreamco.specialist_dispatch_receipt.v1",
            "task_id": task["task_id"],
            "capability_id": task["capability_id"],
            "repository": task["target_repository"],
            "commit_sha": task["target_commit_sha"],
            "workflow_run_id": "123456789",
            "run_url": "https://github.com/DreamCo-Technologies/dreamco-game-simulation/actions/runs/123456789",
            "result_sha256": "f" * 64,
            "verified_at": "2026-12-03T12:00:00Z",
            "verified_by": "DreamCo-Buddy-Registry",
            "signature": {"algorithm": "HMAC-SHA256", "key_id": "test-key", "value": "a" * 64},
        }
        self.validate_schema("specialist-task.schema.json", task)
        self.validate_schema("specialist-result.schema.json", result)
        self.validate_schema("specialist-dispatch-receipt.schema.json", receipt)

    def test_task_schema_rejects_arbitrary_commands_and_network_access(self):
        task = sample_task()
        task["input"]["command"] = "rm -rf /"
        schema = json.loads((SCHEMA_DIR / "specialist-task.schema.json").read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        self.assertTrue(list(validator.iter_errors(task)))
        task = sample_task()
        task["constraints"]["network_access"] = "allow"
        self.assertTrue(list(validator.iter_errors(task)))


if __name__ == "__main__":
    unittest.main()
