"""Standard-library tests for Buddy's evidence-gated Hugging Face router."""
import json
import tempfile
import unittest
from pathlib import Path

from buddy_os.models.hf_task_router import (
    HuggingFaceTaskRouter,
    RouteRequirements,
    RoutingError,
    sha256_file,
)

ROOT = Path(__file__).resolve().parents[1]


def build_router(tmp_path, models):
    taxonomy = json.loads((ROOT / "config/huggingface-task-taxonomy.json").read_text())
    matrix = json.loads((ROOT / "buddy_os/models/hf_capability_matrix.json").read_text())
    inventory = {
        "schema": "dreamco.hf_approved_model_inventory.v1",
        "models": models,
    }
    tax_path = tmp_path / "taxonomy.json"
    matrix_path = tmp_path / "matrix.json"
    inventory_path = tmp_path / "inventory.json"
    tax_path.write_text(json.dumps(taxonomy))
    matrix_path.write_text(json.dumps(matrix))
    inventory_path.write_text(json.dumps(inventory))
    return HuggingFaceTaskRouter(tax_path, matrix_path, inventory_path)


def approved_model(**overrides):
    model = {
        "model_id": "dreamco/test-classifier",
        "backend": "custom_adapter",
        "revision": "a" * 40,
        "sha256": "b" * 64,
        "license_id": "apache-2.0",
        "license_status": "approved",
        "license_evidence": {
            "evidence_uri": "evidence://license-review-001",
            "reviewed_at": "2026-11-30T00:00:00Z",
            "reviewed_by": "dreamco-license-review",
        },
        "artifact_verification": {
            "status": "verified",
            "sha256": "b" * 64,
            "evidence_uri": "evidence://artifact-check-001",
            "verified_at": "2026-11-30T00:00:00Z",
        },
        "benchmark_evidence": {
            "run_id": "benchmark-001",
            "evidence_uri": "evidence://benchmark-001",
        },
        "lifecycle_state": "approved",
        "supported_task_ids": ["text-classification"],
        "privacy_tiers": ["private", "restricted"],
        "benchmark_score": 0.91,
        "reliability_score": 0.99,
        "latency_ms": 20,
        "cost_per_1k_tokens": 0.0,
        "min_vram_gb": 0.0,
        "context_window_tokens": 8192,
        "adapter_id": "dreamco.test.classifier",
    }
    model.update(overrides)
    return model


class HuggingFaceTaskRouterTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.root = Path(self.tempdir.name)

    def test_unknown_hub_tasks_are_preserved_for_review(self):
        router = build_router(self.root, [])
        self.assertEqual(
            router.unknown_tasks(["text-classification", "new-hub-task"]),
            ["new-hub-task"],
        )
        with self.assertRaisesRegex(RoutingError, "Unknown task"):
            router.select_model("new-hub-task")

    def test_unapproved_or_unpinned_models_cannot_route(self):
        router = build_router(self.root, [approved_model(license_status="unknown")])
        with self.assertRaisesRegex(RoutingError, "No approved"):
            router.select_model("text-classification")
        router = build_router(self.root, [approved_model(revision="mutable-tag")])
        with self.assertRaisesRegex(RoutingError, "No approved"):
            router.select_model("text-classification")

    def test_privacy_and_resource_constraints_are_enforced(self):
        router = build_router(self.root, [approved_model()])
        with self.assertRaisesRegex(RoutingError, "No approved"):
            router.select_model(
                "text-classification",
                RouteRequirements(privacy_tier="local_airgapped"),
            )
        with self.assertRaisesRegex(RoutingError, "No approved"):
            router.select_model(
                "text-classification",
                RouteRequirements(max_vram_gb=0.0, min_context_tokens=16000),
            )

    def test_approved_model_produces_route_plan_but_not_execution_claim(self):
        router = build_router(self.root, [approved_model()])
        route = router.select_model("text-classification")
        self.assertEqual(route["model"]["model_id"], "dreamco/test-classifier")
        self.assertEqual(route["status"], "routable_not_yet_executed")

    def test_execution_requires_registered_executor(self):
        router = build_router(self.root, [approved_model()])
        with self.assertRaisesRegex(RoutingError, "No executor"):
            router.execute("text-classification", {"inputs": "hello"})

    def test_local_artifact_digest_helper(self):
        artifact = self.root / "weights.bin"
        artifact.write_bytes(b"dreamco-test-artifact")
        self.assertEqual(len(sha256_file(artifact)), 64)


if __name__ == "__main__":
    unittest.main()
