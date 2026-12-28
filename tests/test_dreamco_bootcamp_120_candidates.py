import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.build_dreamco_bootcamp_120_candidates import (
    build_all_candidates,
    write_candidates,
)


def seed_examples():
    rows = []
    for index in range(14):
        rows.append(
            {
                "example_id": f"lesson-{index:02d}",
                "module_id": f"module-{index:02d}",
                "split": (
                    "train" if index < 10 else "validation" if index < 12 else "test"
                ),
                "prompt": f"Explain the original DreamCo engineering lesson number {index} with its constraints and use cases.",
                "response": f"This original lesson explains engineering concept {index}, its constraints, validation method, safe use, and evidence requirements in detail.",
                "rubric": [
                    "Explains the concept correctly",
                    "Identifies validation and safety requirements",
                ],
                "tags": ["engineering", f"module-{index}"],
                "source": {
                    "kind": "dreamco_original_authored_draft",
                    "source_id": "dreamco-bootcamp-core-v1",
                    "source_version": "1.0.0",
                    "external_text_included": False,
                },
                "authoring": {
                    "status": "DRAFT_REQUIRES_HUMAN_REVIEW",
                    "owner_claim": "PENDING_ASSIGNMENT_REVIEW",
                    "training_permission": "NOT_GRANTED",
                },
                "target_scope": "shared_foundation_candidate",
            }
        )
    return rows


def registries():
    masterbots = [
        {
            "masterbot_id": index,
            "masterbot_name": f"MasterBot{index:03d}",
            "model_id": f"dreamco/masterbot/{index:03d}",
        }
        for index in range(1, 66)
    ]
    domains = [
        {
            "domain_id": f"domain{index:03d}",
            "domain_name": f"Domain{index:03d}",
            "model_id": f"dreamco/domain/domain{index:03d}",
        }
        for index in range(1, 56)
    ]
    fleet_domains = [dict(row) for row in domains]
    fleet = {
        "canonical_model_count": 120,
        "masterbot_models": masterbots,
        "domain_models": fleet_domains,
    }
    domain_registry = {"canonical_count": 55, "domains": domains}
    divisions = []
    for row in masterbots:
        divisions.append(
            {
                "division_id": f"masterbot-{row['masterbot_id']:03d}",
                "division_type": "masterbot",
                "division_name": row["masterbot_name"],
                "model_id": row["model_id"],
                "model_status": "SPECIFIED_NOT_TRAINED",
                "parameter_count_target": 54342144,
                "shared_trainable_weights": False,
                "adapter_only_qualifies": False,
                "independent_initialization": True,
            }
        )
    for row in domains:
        divisions.append(
            {
                "division_id": f"domain-{row['domain_id']}",
                "division_type": "domain",
                "division_name": row["domain_name"],
                "model_id": row["model_id"],
                "model_status": "SPECIFIED_NOT_TRAINED",
                "parameter_count_target": 45038208,
                "shared_trainable_weights": False,
                "adapter_only_qualifies": False,
                "independent_initialization": True,
            }
        )
    catalog = {
        "schema": "dreamco.canonical_120_division_catalog.v1",
        "canonical_division_count": 120,
        "divisions": divisions,
    }
    return fleet, domain_registry, catalog


class Bootcamp120CandidateTests(unittest.TestCase):
    def test_builds_120_distinct_review_only_dataset_candidates(self):
        result = build_all_candidates(seed_examples(), *registries())
        self.assertEqual(
            result["target_counts"],
            {"masterbots": 65, "domain_models": 55, "total": 120},
        )
        self.assertEqual(result["candidate_dataset_count"], 120)
        self.assertEqual(result["seed_example_count"], 14)
        self.assertEqual(result["candidate_row_count"], 1680)
        self.assertEqual(
            result["status"], "REVIEW_ONLY_NO_DATASET_INGESTION_NO_TRAINING"
        )
        self.assertFalse(result["training_approved"])
        self.assertFalse(result["training_started"])
        self.assertFalse(result["weights_trained"])
        self.assertEqual(
            len({item["dataset_id"] for item in result["candidates"]}), 120
        )
        self.assertEqual(
            len(
                {item["manifest"]["candidate_sha256"] for item in result["candidates"]}
            ),
            120,
        )

        masterbots = [
            item
            for item in result["candidates"]
            if item["division_type"] == "masterbot"
        ]
        domains = [
            item for item in result["candidates"] if item["division_type"] == "domain"
        ]
        self.assertEqual(len(masterbots), 65)
        self.assertEqual(len(domains), 55)
        for item in result["candidates"]:
            manifest = item["manifest"]
            card = item["card"]
            self.assertFalse(manifest["training_approved"])
            self.assertFalse(manifest["training_started"])
            self.assertFalse(manifest["eligible_for_training"])
            self.assertEqual(manifest["rights_status"], "PENDING_HUMAN_REVIEW")
            self.assertEqual(manifest["candidate_scope"], "SHARED_FOUNDATION_ONLY")
            expected_specialization = (
                "NOT_POPULATED_MASTERBOT_SPECIFIC_LESSONS_REQUIRED"
                if item["division_type"] == "masterbot"
                else "NOT_POPULATED_DOMAIN_SPECIFIC_LESSONS_REQUIRED"
            )
            self.assertEqual(manifest["specialization_status"], expected_specialization)
            self.assertEqual(
                manifest["dataset_quality_status"],
                "SEED_ONLY_INSUFFICIENT_FOR_MODEL_TRAINING",
            )
            self.assertEqual(
                manifest["training_readiness_status"],
                "BLOCKED_INSUFFICIENT_SPECIALIST_DATA_AND_PENDING_REVIEW",
            )
            self.assertEqual(card["specialization_status"], expected_specialization)
            self.assertEqual(
                card["dataset_quality_status"],
                "SEED_ONLY_INSUFFICIENT_FOR_MODEL_TRAINING",
            )
            self.assertEqual(
                card["training_readiness_status"],
                "BLOCKED_INSUFFICIENT_SPECIALIST_DATA_AND_PENDING_REVIEW",
            )
            self.assertEqual(
                manifest["parameter_count_target"],
                54342144 if item["division_type"] == "masterbot" else 45038208,
            )
            self.assertFalse(card["ai_training_allowed"])
            self.assertFalse(card["training_approved"])
            self.assertFalse(card["content_rights_verified"])
            self.assertFalse(card["owner_assignment_verified"])
            self.assertFalse(card["contributor_rights_verified"])
            self.assertEqual(card["candidate_scope"], "SHARED_FOUNDATION_ONLY")
            self.assertEqual(len(manifest["candidate_sha256"]), 64)
        for item in masterbots:
            self.assertTrue(all("masterbot_id" in row for row in item["rows"]))
            self.assertTrue(all("domain_model_id" not in row for row in item["rows"]))
        for item in domains:
            self.assertTrue(all("domain_model_id" in row for row in item["rows"]))
            self.assertTrue(all("masterbot_id" not in row for row in item["rows"]))
            self.assertEqual(
                item["card"]["primary_domain_id"],
                item["division_id"].removeprefix("domain-"),
            )

    def test_rejects_cross_family_parameter_targets(self):
        for family, wrong in (("masterbot", 45038208), ("domain", 54342144)):
            fleet, domains, catalog = registries()
            next(row for row in catalog["divisions"] if row["division_type"] == family)[
                "parameter_count_target"
            ] = wrong
            with self.assertRaisesRegex(
                ValueError, "parameter target must match its family"
            ):
                build_all_candidates(seed_examples(), fleet, domains, catalog)

    def test_generation_is_deterministic(self):
        first = build_all_candidates(seed_examples(), *registries())
        second = build_all_candidates(seed_examples(), *registries())
        self.assertEqual(
            [item["manifest"]["candidate_sha256"] for item in first["candidates"]],
            [item["manifest"]["candidate_sha256"] for item in second["candidates"]],
        )

    def test_rejects_missing_or_merged_domain_targets(self):
        fleet, domains, catalog = registries()
        fleet["domain_models"].pop()
        with self.assertRaisesRegex(ValueError, "55 domain models"):
            build_all_candidates(seed_examples(), fleet, domains, catalog)

        fleet, domains, catalog = registries()
        catalog["divisions"][-1]["shared_trainable_weights"] = True
        with self.assertRaisesRegex(ValueError, "shared trainable weights"):
            build_all_candidates(seed_examples(), fleet, domains, catalog)

    def test_cli_runs_from_outside_repository_working_directory(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bootcamp-candidates"
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            completed = subprocess.run(
                [
                    sys.executable,
                    str(root / "tools/build_dreamco_bootcamp_120_candidates.py"),
                    "--out",
                    str(output),
                ],
                cwd=temp,
                check=False,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(
                completed.returncode, 0, completed.stdout + completed.stderr
            )
            report = json.loads(
                (output / "build-report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["candidate_dataset_count"], 120)
            self.assertEqual(report["candidate_row_count"], 1680)
            self.assertFalse(report["training_started"])

    def test_writes_120_target_directories_and_refuses_overwrite(self):
        result = build_all_candidates(seed_examples(), *registries())
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "candidates"
            summary = write_candidates(result, output)
            self.assertEqual(summary["candidate_dataset_count"], 120)
            self.assertEqual(len(list(output.glob("*/dataset.jsonl"))), 120)
            self.assertEqual(len(list(output.glob("*/manifest.json"))), 120)
            self.assertEqual(len(list(output.glob("*/dataset-card.json"))), 120)
            report = json.loads(
                (output / "build-report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(report["candidates"]), 120)
            with self.assertRaisesRegex(FileExistsError, "non-empty"):
                write_candidates(result, output)


if __name__ == "__main__":
    unittest.main()
