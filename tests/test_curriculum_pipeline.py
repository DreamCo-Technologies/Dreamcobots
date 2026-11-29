from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path, name: str):
    import sys
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


schema = load(ROOT / "stages/02_curriculum/schema.py", "curriculum_schema_test")
factory = load(ROOT / "stages/02_curriculum/curriculum_ingest.py", "curriculum_factory_test")


class CurriculumSchemaTests(unittest.TestCase):
    def test_division_registry_has_exactly_65_canonical_entries(self):
        divisions = factory.load_divisions(ROOT / "config/masterbot-65-registry.json")
        self.assertEqual(set(divisions), set(range(1, 66)))

    def test_rejects_out_of_range_division(self):
        provenance = schema.ProvenanceRecord(
            source_id="unit", source_url="https://example.org/data", source_revision="v1",
            license_spdx="MIT", license_evidence_ref="evidence/license.txt",
            license_evidence_sha256="a" * 64, policy_decision_id="review-1",
            policy_tier="PERMISSIVE_COMMERCIAL",
        )
        record = schema.CurriculumRecord(
            record_id="x1", pillar=schema.KnowledgePillar.SOFTWARE_SYSTEMS,
            division_id=66, subdomain="python", difficulty=1,
            modality=schema.ModalityType.CODE, prompt="Write a function",
            target_response="def f(): return 1", solution_rationale="Returns one.",
            verification_method=schema.VerificationMethod.UNIT_TEST_SANDBOX,
            provenance=provenance,
            safety=schema.SafetyAndCompliance(pii_scrubbed=True, safety_review_status="approved"),
        )
        with self.assertRaises(ValueError):
            record.validate()

    def test_medical_records_require_review_flag(self):
        provenance = schema.ProvenanceRecord(
            source_id="unit", source_url="https://example.org/data", source_revision="v1",
            license_spdx="CC-BY-4.0", license_evidence_ref="evidence/license.txt",
            license_evidence_sha256="b" * 64, policy_decision_id="review-2",
            policy_tier="PUBLIC_DOMAIN",
        )
        medical = schema.CurriculumRecord(
            record_id="med-1", pillar=schema.KnowledgePillar.MEDICAL_CLINICAL,
            division_id=25, subdomain="clinical-safety", difficulty=1,
            modality=schema.ModalityType.TEXT, prompt="Explain the safety workflow",
            target_response="Escalate to a qualified clinician.",
            solution_rationale="The workflow requires qualified review.",
            verification_method=schema.VerificationMethod.CLINICAL_RUBRIC_GATE,
            provenance=provenance,
            safety=schema.SafetyAndCompliance(pii_scrubbed=True, safety_review_status="approved"),
        )
        medical.validate()
        self.assertTrue(medical.safety.requires_medical_review)

    def test_factory_fails_closed_without_explicit_commercial_policy(self):
        source = {
            "source_id": "unregistered", "source_url": "https://unknown.example/dataset",
            "license_spdx": "MIT", "license_evidence_path": "evidence/license.txt",
            "license_evidence_sha256": "c" * 64, "license_record_verified": True,
        }
        raw = {
            "record_id": "task-1", "division_id": 1, "pillar": "software_systems",
            "subdomain": "python", "difficulty": 1, "modality": "code",
            "prompt": "Write code", "target_response": "print(1)",
            "solution_rationale": "Prints the integer one.",
            "verification_method": "unit_test_sandbox",
            "policy_decision_id": "owner-review-1", "source_record": source,
            "safety": {"pii_scrubbed": True, "safety_review_status": "approved"},
        }
        result = factory.build_shards([raw], policy_registry={"sources": []}, division_registry={1: "DreamFinance"})
        self.assertEqual(result["accepted_records"], 0)
        self.assertEqual(result["rejected_records"], 1)
        self.assertFalse(result["training_started"])

    def test_factory_rejects_record_without_source_provenance(self):
        result = factory.build_shards(
            [{"record_id": "bad"}],
            policy_registry={"sources": []},
            division_registry={1: "DreamFinance"},
        )
        self.assertEqual(result["accepted_records"], 0)
        self.assertEqual(result["rejected_records"], 1)

    def test_write_shards_refuses_overwrite(self):
        result = {
            "division_shards": {"1": [{"id": "one"}]},
            "shared_backbone_shard": [{"id": "one"}],
            "schema": "dreamco.curriculum_shard_build.v1",
        }
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            factory.write_shards(result, out)
            with self.assertRaises(FileExistsError):
                factory.write_shards(result, out)


if __name__ == "__main__":
    unittest.main()
