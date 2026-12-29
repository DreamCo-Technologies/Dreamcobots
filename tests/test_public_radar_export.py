from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

from tools.export_public_radar import (
    build,
    check_no_sensitive_values,
    issue_summary,
    workflow_summary,
)


class PublicRadarExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "config").mkdir()
        (self.root / "config/model-fleet-120-registry.json").write_text(
            json.dumps(
                {
                    "canonical_model_count": 2,
                    "parameter_count_target": 45038208,
                    "masterbot_models": [
                        {
                            "model_id": "dreamco/masterbot/001-alpha",
                            "masterbot_name": "Alpha",
                            "model_status": "SPECIFIED_NOT_TRAINED",
                            "parameter_count_target": 45038208,
                        }
                    ],
                    "domain_models": [
                        {
                            "model_id": "dreamco/domain/001-beta",
                            "domain_name": "Beta",
                            "model_status": "PLANNED_PATHS_NOT_CREATED",
                            "parameter_count_target": 45038208,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        (self.root / "config/specialist-repository-catalog.json").write_text(
            json.dumps(
                {
                    "repositories": [
                        {
                            "repository_name": "dreamco-language-labs",
                            "domain": "Language arena",
                            "language": "Python",
                            "readiness": "review_pending",
                            "capability_ids": ["arena.python"],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        (self.root / "config/generated").mkdir(parents=True)
        (self.root / "config/generated/bot-accounting-placement-audit.json").write_text(
            json.dumps(
                {
                    "canonical_bot_count": 1,
                    "production_ready_profiles": 0,
                    "canonical_profiles": [
                        {
                            "slug": "buddy-test",
                            "division": "TestDivision",
                            "category": "test",
                            "cohort": "canonical",
                            "source": "private/source/path.json",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        (self.root / "config/generated/runtime-connection-readiness.json").write_text(
            json.dumps(
                {
                    "connection_count": 3,
                    "runtime_verified_count": 0,
                    "all_declared_runtime_connections_verified": False,
                    "connections": [{"connection_id": "secret-connection-name"}],
                }
            ),
            encoding="utf-8",
        )
        (self.root / "config/buddy-model-router.json").write_text(
            json.dumps(
                {
                    "default_mode": "free",
                    "policy": {
                        "automatic_paid_upgrade": False,
                        "paid_use_requires_per_request_approval": True,
                        "free_fallback_required": True,
                    },
                    "connectors": [
                        {
                            "id": "premium-test",
                            "label": "Premium Test",
                            "mode": "premium",
                            "protocol": "provider_adapter",
                            "implementation_status": "contract_only",
                            "availability": "configuration_required",
                            "task_types": ["reasoning"],
                            "secret_references": ["DO_NOT_EXPORT_API_KEY"],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        (self.root / "config/generated/buddy_open_model_coding_lab.json").write_text(
            json.dumps(
                {
                    "catalog_reviewed_on": "2026-12-11",
                    "stale_after_days": 7,
                    "model_families": [
                        {
                            "id": "amazon-ergo-1.0",
                            "label": "Amazon Ergo 1.0",
                            "developer": "Amazon",
                            "access": "open_weight",
                            "license": "review required",
                            "official_source": "https://huggingface.co/Amazon-FMR/Ergo",
                            "model_id": "Amazon-FMR/Ergo",
                            "architecture": "MoE",
                            "modalities": ["text"],
                            "context_window_tokens": 1048576,
                            "maximum_output_tokens": 131072,
                            "weight_formats": ["safetensors"],
                            "checkpoint_variants": [
                                {
                                    "id": "mxfp4",
                                    "repository": "Amazon-FMR/Ergo",
                                    "download_size_gb": 626,
                                }
                            ],
                            "exact_checkpoint_review_required": True,
                            "hardware_note": "private owner hardware note",
                        }
                    ],
                    "frontier_references": [
                        {
                            "id": "frontier-amazon-ergo-bedrock",
                            "label": "Amazon Ergo on Bedrock",
                            "provider": "Amazon",
                            "access": "hosted_api",
                            "official_source": "https://docs.aws.amazon.com/bedrock/",
                            "exact_model_id_required_at_run": True,
                            "exact_model_id": "amazon.ergo-1.0",
                            "inference_profiles": ["global.amazon.ergo-1.0"],
                            "adapter_status": "configuration_required",
                            "free_tier": False,
                            "paid_approval_required": True,
                            "pricing_usd_per_million_tokens": {
                                "global": {"input": 1.0, "output": 3.0}
                            },
                        }
                    ],
                    "model_artifact_sources": [
                        {
                            "id": "public-hub",
                            "name": "Public Hub",
                            "url": "https://example.org",
                            "access": "free_public",
                            "metadata_status": "connected",
                            "integration_status": "needs_secret",
                            "router_connector_id": "hub",
                            "exact_checkpoint_license_review_required": True,
                            "automatic_download": False,
                            "automatic_execution": False,
                            "secret_references": ["HF_TOKEN"],
                        }
                    ],
                    "inference_provider_matrix": [
                        {
                            "id": "buddy_native",
                            "provider": "Buddy Native",
                            "mode": "free",
                            "protocol": "local_planner",
                            "implementation_status": "local_ready",
                            "configuration_status": "always",
                            "paid_calls_automatic": False,
                            "connection_truth": "local_planner_only",
                            "credential_references": ["SECRET"],
                        }
                    ],
                    "weight_access_classes": [
                        {
                            "id": "free_open_weights",
                            "label": "Free public open weights",
                            "download_cost": "No charge",
                            "rights": "Exact license review required",
                        }
                    ],
                    "capability_taxonomy": ["coding_and_software_engineering"],
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_unknown_training_and_benchmarks_stay_unknown(self):
        output = self.root / "out"
        build(self.root, output, None, "a" * 40)
        leaderboard = json.loads((output / "model_leaderboard.json").read_text())
        self.assertEqual(leaderboard["model_count"], 2)
        self.assertEqual(leaderboard["trained_model_count"], 0)
        self.assertEqual(leaderboard["models"][0]["status"], "SPECIFIED_NOT_TRAINED")
        self.assertFalse(leaderboard["models"][0]["trained"])
        self.assertIsNone(leaderboard["models"][0]["metrics"])
        fleet = json.loads((output / "fleet_health.json").read_text())
        self.assertEqual(fleet["workflow_health"]["status"], "NOT_AVAILABLE")
        self.assertIsNone(fleet["workflow_health"]["pass_rate_percent"])
        self.assertEqual(fleet["issue_health"]["status"], "NOT_AVAILABLE")
        self.assertIsNone(fleet["issue_health"]["open_issues"])
        factory = json.loads((output / "data_factory_stats.json").read_text())
        self.assertEqual(factory["status"], "NOT_REPORTED")
        self.assertIsNone(factory["sample_count"])
        capability = json.loads((output / "capability_catalog.json").read_text())
        self.assertEqual(
            capability["bot_registry_status"], "CANONICAL_PROFILE_REGISTRY"
        )
        self.assertEqual(capability["bot_profile_count"], 1)
        fleet = json.loads((output / "fleet_health.json").read_text())
        self.assertEqual(fleet["bot_profiles"]["production_ready"], 0)
        self.assertEqual(fleet["runtime_connections"]["declared"], 3)
        self.assertEqual(fleet["runtime_connections"]["verified"], 0)
        self.assertEqual(fleet["runtime_connections"]["status"], "CONNECTIONS_PENDING")
        self.assertNotIn("connections", fleet["runtime_connections"])
        self.assertEqual(capability["bot_profiles"][0]["lifecycle_state"], "CATALOGUED")
        self.assertIsNone(capability["bot_profiles"][0]["dependencies"])
        self.assertNotIn("source", capability["bot_profiles"][0])
        leaderboard = json.loads((output / "model_leaderboard.json").read_text())
        self.assertEqual(leaderboard["routing_policy"]["default_mode"], "free")
        self.assertFalse(leaderboard["routing_policy"]["automatic_paid_upgrade"])
        self.assertTrue(
            leaderboard["routing_policy"]["paid_use_requires_per_request_approval"]
        )
        self.assertEqual(
            leaderboard["routing_policy"]["connectors"][0]["mode"], "premium"
        )
        self.assertNotIn(
            "secret_references", leaderboard["routing_policy"]["connectors"][0]
        )
        self.assertEqual(leaderboard["routing_metrics_status"], "NOT_REPORTED")
        self.assertIsNone(leaderboard["router_confusion_matrix"])
        external = leaderboard["external_model_catalog"]
        self.assertEqual(external["status"], "CATALOGUED")
        self.assertEqual(external["model_families"][0]["access"], "open_weight")
        self.assertTrue(external["hosted_provider_models"][0]["paid_approval_required"])
        self.assertFalse(external["hosted_provider_models"][0]["free_tier"])
        self.assertNotIn("hardware_note", external["model_families"][0])
        self.assertEqual(external["artifact_source_count"], 1)
        self.assertEqual(external["inference_provider_count"], 1)
        self.assertEqual(
            external["capability_areas"], ["coding_and_software_engineering"]
        )
        self.assertNotIn("secret_references", external["artifact_sources"][0])
        self.assertNotIn("credential_references", external["inference_providers"][0])

    def test_only_explicit_trained_states_count_as_trained(self):
        registry_path = self.root / "config/model-fleet-120-registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        registry["domain_models"][0]["model_status"] = "TRAINED_UNVALIDATED"
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        output = self.root / "trained-out"
        build(self.root, output, None, "a" * 40)
        leaderboard = json.loads((output / "model_leaderboard.json").read_text())
        self.assertEqual(leaderboard["trained_model_count"], 1)
        self.assertTrue(leaderboard["models"][1]["trained"])
        registry["domain_models"][0]["model_status"] = "TRAINING_PLANNED"
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        output = self.root / "unknown-out"
        build(self.root, output, None, "a" * 40)
        leaderboard = json.loads((output / "model_leaderboard.json").read_text())
        self.assertEqual(leaderboard["trained_model_count"], 0)
        self.assertFalse(leaderboard["models"][1]["trained"])

    def test_commit_pinned_aggregate_metrics_are_summarized(self):
        telemetry = self.root / "artifacts/telemetry/public-radar"
        telemetry.mkdir(parents=True)
        records = [
            {
                "model_id": "dreamco/masterbot/001-alpha",
                "benchmark_id": "b1",
                "suite": "coding",
                "score_percent": 80,
                "pass_rate_percent": 70,
                "latency_ms": 10,
                "memory_mb": 100,
                "evaluated_at": "2026-12-12T10:00:00Z",
                "commit_sha": "b" * 40,
                "model_revision": "rev-1",
                "holdout_status": "passed",
                "evidence_sha256": "c" * 64,
            },
            {
                "model_id": "dreamco/masterbot/001-alpha",
                "benchmark_id": "b2",
                "suite": "coding",
                "score_percent": 90,
                "pass_rate_percent": 80,
                "latency_ms": 30,
                "memory_mb": 120,
                "evaluated_at": "2026-12-12T11:00:00Z",
                "commit_sha": "b" * 40,
                "model_revision": "rev-1",
                "holdout_status": "passed",
                "evidence_sha256": "d" * 64,
            },
        ]
        (telemetry / "model-aggregates.jsonl").write_text(
            "\n".join(json.dumps(x) for x in records), encoding="utf-8"
        )
        output = self.root / "out"
        build(self.root, output, None, "a" * 40)
        leaderboard = json.loads((output / "model_leaderboard.json").read_text())
        metrics = leaderboard["models"][0]["metrics"]
        self.assertEqual(metrics["benchmark_count"], 2)
        self.assertEqual(metrics["score_mean_percent"], 85)
        self.assertEqual(metrics["latency_ms"]["p50"], 20)
        self.assertEqual(metrics["holdout_status"], "passed")
        self.assertEqual(metrics["pass_rate_mean_percent"], 75)
        self.assertEqual(metrics["suite_metrics"][0]["suite"], "coding")
        self.assertEqual(metrics["suite_metrics"][0]["pass_rate_mean_percent"], 75)

    def test_sensitive_value_patterns_fail_closed_without_task_name_false_positives(
        self,
    ):
        with self.assertRaisesRegex(ValueError, "Sensitive value pattern"):
            check_no_sensitive_values({"public_name": "key sk-" + "1234567890" * 2})
        with self.assertRaisesRegex(ValueError, "Sensitive value pattern"):
            check_no_sensitive_values({"contact": "person@example.com"})
        check_no_sensitive_values({"repository": "dreamco-task-automation-engine"})

    def test_raw_prompt_field_fails_closed(self):
        telemetry = self.root / "artifacts/telemetry/public-radar"
        telemetry.mkdir(parents=True)
        record = {
            "model_id": "x",
            "benchmark_id": "b",
            "suite": "coding",
            "commit_sha": "b" * 40,
            "holdout_status": "not_run",
            "score_percent": 80,
            "prompt": "private",
        }
        (telemetry / "model-aggregates.jsonl").write_text(
            json.dumps(record), encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "Forbidden sensitive field"):
            build(self.root, self.root / "out", None, "a" * 40)

    def test_local_sanitizer_runs_after_failed_live_fetch_without_greenwashing(self):
        workflow = (
            Path(__file__).resolve().parents[1] / ".github/workflows/public-radar.yml"
        ).read_text(encoding="utf-8")
        self.assertNotIn("continue-on-error:", workflow)
        for prerequisite in (
            "schema_dependencies",
            "runtime_audit",
            "sanitizer_preview",
            "validated_preview",
        ):
            self.assertIn(
                f"!cancelled() && steps.{prerequisite}.outcome == 'success'", workflow
            )
        self.assertNotIn("pages: write", workflow)
        self.assertNotIn("contents: write", workflow)

    @unittest.skipUnless(
        shutil.which("bash") and shutil.which("jq"), "requires Linux CI shell tools"
    )
    def test_live_workflow_fetch_is_atomic_and_failure_remains_failure(self):
        output = self.root / "runner/public-radar-workflow-runs.json"
        result = self._run_live_fetch(
            "Fetch public workflow metadata only",
            "printf '%s' '{\u0022workflow_runs\u0022:['; exit 22\n",
            output,
        )
        self.assertEqual(result.returncode, 22)
        self.assertFalse(output.exists())
        self.assertEqual(workflow_summary(output)["status"], "NOT_AVAILABLE")
        result = self._run_live_fetch(
            "Fetch public workflow metadata only",
            "printf '%s\\n' '{\u0022wrong\u0022:[]}'\n",
            output,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())
        result = self._run_live_fetch(
            "Fetch public workflow metadata only",
            "printf '%s\\n' '{\u0022workflow_runs\u0022:[]}'\n",
            output,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(output.read_text()), {"workflow_runs": []})

    @unittest.skipUnless(
        shutil.which("bash") and shutil.which("jq"), "requires Linux CI shell tools"
    )
    def test_live_issue_fetch_never_exports_partial_counts(self):
        output = self.root / "runner/public-radar-issue-counts.json"
        result = self._run_live_fetch(
            "Fetch public issue counts only",
            'case "$*" in *label:production-readiness*) printf 0; exit 22;; *) printf 7;; esac\n',
            output,
        )
        self.assertEqual(result.returncode, 22)
        self.assertFalse(output.exists())
        self.assertIsNone(issue_summary(output)["open_issues"])
        result = self._run_live_fetch(
            "Fetch public issue counts only",
            "printf '%s' '-1'\n",
            output,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())
        result = self._run_live_fetch(
            "Fetch public issue counts only",
            'case "$*" in *label:production-readiness*) printf 2;; *) printf 7;; esac\n',
            output,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(issue_summary(output)["open_issues"], 7)
        self.assertEqual(issue_summary(output)["open_production_readiness_issues"], 2)

    def _run_live_fetch(self, name, synthetic_gh, output):
        # Simulate only the external command outcomes; run the exact workflow shell.
        # These are local test fixtures, never live telemetry.
        path = (
            Path(__file__).resolve().parents[1] / ".github/workflows/public-radar.yml"
        )
        workflow = path.read_text(encoding="utf-8")
        block = workflow.split(f"      - name: {name}", 1)[1].split(
            "\n      - name:", 1
        )[0]
        body = block.split("        run: |\n", 1)[1]
        # Strip the adjacent workflow-level comment, which is not shell input.
        script = textwrap.dedent(body.split("\n      #", 1)[0])
        output.parent.mkdir(exist_ok=True)
        output.write_text("stale metadata must not be reused", encoding="utf-8")
        stub = self.root / "bin"
        stub.mkdir(exist_ok=True)
        gh = stub / "gh"
        gh.write_text(f"#!/bin/sh\n{synthetic_gh}", encoding="utf-8")
        gh.chmod(0o700)
        env = {
            **os.environ,
            "PATH": f"{stub}{os.pathsep}{os.environ['PATH']}",
            "RUNNER_TEMP": str(output.parent),
            "GITHUB_REPOSITORY": "DreamCo-Technologies/Dreamcobots",
            "GH_TOKEN": "",
            "GITHUB_TOKEN": "",
        }
        result = subprocess.run(
            ["bash", "-e", "-o", "pipefail", "-c", script],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertFalse(
            [path for path in output.parent.glob(output.stem + ".*") if path != output]
        )
        return result

    def test_issue_summary_exposes_only_aggregate_counts(self):
        path = self.root / "issue-counts.json"
        path.write_text(
            json.dumps({"open_issues": 100, "open_production_readiness_issues": 16}),
            encoding="utf-8",
        )
        summary = issue_summary(path)
        self.assertEqual(summary["status"], "AVAILABLE")
        self.assertEqual(summary["open_issues"], 100)
        self.assertEqual(summary["open_production_readiness_issues"], 16)
        path.write_text(
            json.dumps(
                {
                    "open_issues": 1,
                    "open_production_readiness_issues": 0,
                    "issue_titles": ["private"],
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "only open_issues"):
            issue_summary(path)

    def test_workflow_metadata_is_reduced_to_latest_public_status(self):
        payload = {
            "workflow_runs": [
                {
                    "workflow_id": 1,
                    "name": "Core Health",
                    "status": "completed",
                    "conclusion": "failure",
                    "run_number": 1,
                    "updated_at": "2026-12-11T10:00:00Z",
                    "html_url": "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/1",
                    "actor": {"login": "private-user"},
                },
                {
                    "workflow_id": 1,
                    "name": "Core Health",
                    "status": "completed",
                    "conclusion": "success",
                    "run_number": 2,
                    "updated_at": "2026-12-12T10:00:00Z",
                    "html_url": "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/2",
                    "actor": {"login": "private-user"},
                },
            ]
        }
        path = self.root / "runs.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        summary = workflow_summary(path)
        self.assertEqual(summary["pass_rate_percent"], 100)
        self.assertEqual(summary["success_count"], 1)
        self.assertEqual(summary["failure_count"], 0)
        self.assertEqual(len(summary["latest_by_workflow"]), 1)
        self.assertEqual(summary["latest_by_workflow"][0]["conclusion"], "success")
        self.assertNotIn("actor", summary["latest_by_workflow"][0])

    def test_partial_workflow_window_distinguishes_manual_and_cancelled(self):
        empty = workflow_summary(None)
        self.assertEqual(empty["coverage"], "NOT_AVAILABLE")
        self.assertIsNone(empty["pass_rate_percent"])
        path = self.root / "runs.json"
        outcomes = [
            ("completed", "success"),
            ("completed", "failure"),
            ("completed", "action_required"),
            ("completed", "cancelled"),
            ("in_progress", None),
            ("unknown", None),
        ]
        path.write_text(
            json.dumps(
                {
                    "workflow_runs": [
                        {
                            "workflow_id": i,
                            "name": f"workflow {i}",
                            "status": status,
                            "conclusion": conclusion,
                            "run_number": i,
                            "html_url": "https://github.com/other/private/actions/runs/1",
                        }
                        for i, (status, conclusion) in enumerate(outcomes, 1)
                    ]
                }
            ),
            encoding="utf-8",
        )
        summary = workflow_summary(path)
        self.assertEqual(summary["coverage"], "WINDOW_ONLY")
        self.assertEqual(summary["pass_rate_percent"], 50)
        for field in (
            "success_count",
            "failure_count",
            "action_required_count",
            "cancelled_count",
            "in_progress_count",
            "other_count",
        ):
            self.assertEqual(summary[field], 1)
        self.assertTrue(
            all(row["url"] is None for row in summary["latest_by_workflow"])
        )


if __name__ == "__main__":
    unittest.main()
