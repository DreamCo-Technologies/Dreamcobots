import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.runtime.golden_division import (
    GoldenDivisionEngine, evaluate_cases, generate_synthetic_examples, verify_receipt,
)
from tools.bootstrap_golden_divisions import bootstrap
from tools.audit_golden_divisions import audit


def registry_payload():
    return {"canonical_count": 65, "divisions": [{"id": i, "name": f"Division{i}"} for i in range(1, 66)]}


def write_registry(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


class GoldenDivisionRuntimeTests(unittest.TestCase):
    def build_one(self, root):
        registry = root / "registry.json"
        write_registry(registry, registry_payload())
        output = root / "divisions"
        report = bootstrap(registry, output, apply=True)
        self.assertEqual(report["status"], "APPLIED")
        return output / "001_division1"

    def test_health_check_and_unimplemented_domain_task_are_truthful(self):
        with tempfile.TemporaryDirectory() as temp:
            division = self.build_one(Path(temp))
            engine = GoldenDivisionEngine(division)
            receipt = engine.run({"action": "health_check"})
            self.assertEqual(receipt["status"], "BASELINE_ONLY")
            self.assertFalse(receipt["output_summary"]["domain_capabilities_verified"])
            self.assertTrue(verify_receipt(receipt))
            failed = engine.run({"action": "execute_domain_task", "task_prompt": "synthetic"})
            self.assertEqual(failed["status"], "NOT_IMPLEMENTED")
            self.assertFalse(failed["output_summary"]["domain_capabilities_verified"])

    def test_registered_handler_runs_but_cannot_verify_itself(self):
        with tempfile.TemporaryDirectory() as temp:
            division = self.build_one(Path(temp))

            def handler(payload):
                payload["task_prompt"] = "changed by the handler"
                return {"status": "PRODUCTION_READY", "domain_capabilities_verified": True, "artifacts": ["a"]}

            engine = GoldenDivisionEngine(division, {"execute_domain_task": handler})
            payload = {"action": "execute_domain_task", "task_prompt": "synthetic"}
            receipt = engine.run(payload)
            self.assertEqual(receipt["status"], "UNVERIFIED")
            self.assertFalse(receipt["output_summary"]["domain_capabilities_verified"])
            self.assertTrue(verify_receipt(receipt))
            self.assertEqual(payload["task_prompt"], "synthetic")
            self.assertEqual(engine.run(payload, dry_run=False)["status"], "BLOCKED")

    def test_handler_registration_rejects_unsafe_entries(self):
        with tempfile.TemporaryDirectory() as temp:
            engine = GoldenDivisionEngine(self.build_one(Path(temp)))
            engine.register_handler("plan", lambda payload: {})
            for action, handler, error in (
                ("plan", lambda payload: {}, ValueError),
                ("health_check", lambda payload: {}, ValueError),
                (" ", lambda payload: {}, ValueError),
                ("other", "not callable", TypeError),
            ):
                with self.subTest(action=action), self.assertRaises(error):
                    engine.register_handler(action, handler)

    def test_receipt_hmac_signing_and_idempotency(self):
        with tempfile.TemporaryDirectory() as temp:
            division = self.build_one(Path(temp))
            with patch.dict(os.environ, {"DREAMCO_RECEIPT_HMAC_KEY": "test-only-signing-key"}):
                engine = GoldenDivisionEngine(division)
                first = engine.run({"action": "health_check"}, commit_sha="a" * 40)
                second = engine.run({"action": "health_check"}, commit_sha="a" * 40)
                self.assertEqual(first, second)
                self.assertEqual(first["signature_status"], "SIGNED")
                self.assertTrue(verify_receipt(first, "test-only-signing-key"))
                self.assertFalse(verify_receipt(first, "wrong-key"))

    def test_synthetic_records_default_to_not_training_approved_and_keep_groups_together(self):
        templates = [
            {"template_id": "a", "group_id": "same", "task_prompt": "original prompt A"},
            {"template_id": "b", "group_id": "same", "task_prompt": "original prompt B"},
        ]
        records = generate_synthetic_examples(templates, division_id="001_division1", seed="fixture")
        self.assertEqual({row["split"] for row in records}, {"train"} if records[0]["split"] == "train" else {"holdout"})
        self.assertTrue(all(row["training_use_status"] == "NOT_APPROVED_FOR_TRAINING" for row in records))
        self.assertTrue(all(row["rights_status"] == "PENDING_REVIEW" for row in records))

    def test_evaluator_does_not_certify_empty_or_failed_evidence(self):
        self.assertEqual(evaluate_cases([], evaluation_id="empty")["status"], "NO_EVIDENCE")
        failed = evaluate_cases([{"expected": 1, "actual": 2}], evaluation_id="bad")
        self.assertEqual(failed["status"], "FAIL")
        self.assertEqual(failed["certification"], "NOT_GRANTED")

    def test_bootstrapper_preserves_existing_custom_code_and_audits_full_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "registry.json"
            write_registry(registry, registry_payload())
            output = root / "divisions"
            custom = output / "001_division1" / "src" / "engine.py"
            custom.parent.mkdir(parents=True)
            custom.write_text("# owner implementation\n", encoding="utf-8")
            report = bootstrap(registry, output, apply=True)
            self.assertEqual(report["status"], "APPLIED")
            self.assertEqual(report["preserved_files"], 1)
            self.assertEqual(custom.read_text(encoding="utf-8"), "# owner implementation\n")
            audit_report = audit(registry, root / "configs", output, require_layout=True)
            self.assertEqual(audit_report["status"], "PASS_WITH_PENDING_ROLLOUT")


if __name__ == "__main__":
    unittest.main()
