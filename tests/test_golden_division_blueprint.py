import json
import tempfile
import unittest
from pathlib import Path

from tools.audit_golden_divisions import audit, _validate_manifest, _expected_folder


def registry_payload():
    return {
        "canonical_count": 65,
        "divisions": [{"id": number, "name": f"Division{number}"} for number in range(1, 66)],
    }


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def valid_manifest(number=1, name="Division1", stage="CONFIGURED"):
    return {
        "schema_version": "1.0.0",
        "division_id": _expected_folder(number, name),
        "division_number": number,
        "division_name": name,
        "owner_repo": "DreamCo-Technologies/Dreamcobots",
        "lifecycle_stage": stage,
        "capabilities": [],
        "forbidden_actions": ["unapproved_external_write"],
        "required_permissions": ["sandbox:execute"],
        "entrypoint": "src.engine:DivisionEngine",
        "evidence": [],
    }


class GoldenDivisionBlueprintTests(unittest.TestCase):
    def test_registry_requires_65_unique_contiguous_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "registry.json"
            write_json(registry, registry_payload())
            report = audit(registry, root / "configs", root / "divisions")
            self.assertEqual(report["canonical_count"], 65)
            self.assertEqual(report["status"], "PASS_WITH_PENDING_ROLLOUT")

            payload = registry_payload()
            payload["divisions"][1]["id"] = 1
            write_json(registry, payload)
            report = audit(registry, root / "configs", root / "divisions")
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("duplicate division IDs" in item for item in report["errors"]))

    def test_missing_layout_is_warning_unless_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "registry.json"
            write_json(registry, registry_payload())
            report = audit(registry, root / "configs", root / "divisions")
            self.assertEqual(report["status"], "PASS_WITH_PENDING_ROLLOUT")
            required = audit(registry, root / "configs", root / "divisions", require_layout=True)
            self.assertEqual(required["status"], "FAIL")

    def test_sandbox_verified_requires_pinned_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / "capability.json"
            write_json(manifest, valid_manifest(stage="SANDBOX_VERIFIED"))
            errors = _validate_manifest(manifest, 1, "Division1")
            self.assertTrue(any("requires a passing" in item for item in errors))

            payload = valid_manifest(stage="SANDBOX_VERIFIED")
            payload["evidence"] = [{
                "result": "PASS",
                "verifier": "dreamco-sandbox",
                "verifier_version": "1.0.0",
                "commit_sha": "a" * 40,
                "receipt_sha256": "b" * 64,
                "timestamp_utc": "2026-12-01T12:00:00Z",
            }]
            write_json(manifest, payload)
            self.assertEqual(_validate_manifest(manifest, 1, "Division1"), [])

    def test_layout_requires_all_contract_files_and_valid_io_schemas(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "registry.json"
            write_json(registry, registry_payload())
            config_dir = root / "configs"
            layout = root / "divisions"
            folder = layout / _expected_folder(1, "Division1")
            write_json(folder / ".dreamco" / "capability.json", valid_manifest())
            write_json(folder / "schemas" / "io_contract.json", {
                "schema_version": "1.0.0",
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
            })
            for relative in (
                "src/__init__.py", "src/engine.py", "src/synthesizer.py", "src/evaluator.py",
                "tests/test_contract.py", "tests/test_execution.py", "README.md",
            ):
                target = folder / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("# fixture\n", encoding="utf-8")
            report = audit(registry, config_dir, layout)
            self.assertEqual(report["status"], "PASS_WITH_PENDING_ROLLOUT")
            self.assertEqual(report["division_folder_count"], 1)

            write_json(folder / "schemas" / "io_contract.json", {
                "schema_version": "1.0.0",
                "input_schema": {"type": "string"},
                "output_schema": {"type": "object"},
            })
            report = audit(registry, config_dir, layout)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("input_schema must be" in item for item in report["errors"]))


if __name__ == "__main__":
    unittest.main()
