"""Evidence-gated Hugging Face task router for Buddy.

This module layers runtime selection on DreamCo's existing canonical taxonomy.
It does not download models, execute remote code, or infer that a catalog entry
is production-ready. Runtime executors are injected explicitly.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, Sequence


SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
APPROVED_STATES = {"approved", "deployed"}
APPROVED_LICENSE_STATES = {"approved"}


class RoutingError(RuntimeError):
    """Raised when a task cannot be routed safely."""


class Executor(Protocol):
    def run(self, model: Mapping[str, Any], task: Mapping[str, Any],
            payload: Mapping[str, Any]) -> Any: ...


@dataclass(frozen=True)
class RouteRequirements:
    privacy_tier: str = "private"
    max_cost_per_1k_tokens: float | None = None
    max_vram_gb: float | None = None
    min_context_tokens: int = 0
    allowed_backends: tuple[str, ...] = ()


class HuggingFaceTaskRouter:
    def __init__(
        self,
        taxonomy_path: str | Path,
        matrix_path: str | Path,
        inventory_path: str | Path,
        executors: Mapping[str, Executor] | None = None,
    ) -> None:
        self.taxonomy_path = Path(taxonomy_path)
        self.matrix_path = Path(matrix_path)
        self.inventory_path = Path(inventory_path)
        self.executors = dict(executors or {})
        self.taxonomy = self._read_json(self.taxonomy_path)
        self.matrix = self._read_json(self.matrix_path)
        self.inventory = self._read_json(self.inventory_path)
        self._validate_contracts()

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        if not path.is_file():
            raise FileNotFoundError(f"Required registry file not found: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Registry must contain a JSON object: {path}")
        return data

    def _validate_contracts(self) -> None:
        if self.taxonomy.get("schema") != "dreamco.huggingface_task_taxonomy.v1":
            raise ValueError("Unsupported canonical Hugging Face taxonomy schema.")
        if self.matrix.get("schema") != "dreamco.huggingface_capability_runtime_matrix.v1":
            raise ValueError("Unsupported runtime matrix schema.")
        if self.inventory.get("schema") != "dreamco.hf_approved_model_inventory.v1":
            raise ValueError("Unsupported model inventory schema.")
        task_rows = self.taxonomy.get("task_families")
        models = self.inventory.get("models")
        if not isinstance(task_rows, list) or not isinstance(models, list):
            raise ValueError("Taxonomy task_families and inventory models must be arrays.")
        self.tasks: dict[str, dict[str, Any]] = {}
        for row in task_rows:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                raise ValueError("Every task family must have a string id.")
            if row["id"] in self.tasks:
                raise ValueError(f"Duplicate task id in taxonomy: {row['id']}")
            self.tasks[row["id"]] = row

    def list_tasks(self) -> list[dict[str, Any]]:
        """Return taxonomy rows without claiming that any model is operational."""
        return [dict(row) for row in self.tasks.values()]

    def unknown_tasks(self, discovered_task_ids: Sequence[str]) -> list[str]:
        """Preserve newly discovered Hub task tags for review; never auto-execute them."""
        return sorted(set(discovered_task_ids) - set(self.tasks))

    @staticmethod
    def _model_is_eligible(model: Mapping[str, Any], task_id: str,
                           req: RouteRequirements) -> bool:
        if task_id not in model.get("supported_task_ids", []):
            return False
        if model.get("lifecycle_state") not in APPROVED_STATES:
            return False
        if model.get("license_status") not in APPROVED_LICENSE_STATES:
            return False
        if not SHA40.fullmatch(str(model.get("revision", ""))):
            return False
        if not SHA256.fullmatch(str(model.get("sha256", ""))):
            return False
        license_evidence = model.get("license_evidence", {})
        artifact_evidence = model.get("artifact_verification", {})
        benchmark_evidence = model.get("benchmark_evidence", {})
        if not isinstance(license_evidence, dict) or not all(
            license_evidence.get(key) for key in ("evidence_uri", "reviewed_at", "reviewed_by")
        ):
            return False
        if not isinstance(artifact_evidence, dict) or (
            artifact_evidence.get("status") != "verified"
            or artifact_evidence.get("sha256") != model.get("sha256")
            or not artifact_evidence.get("evidence_uri")
            or not artifact_evidence.get("verified_at")
        ):
            return False
        if not isinstance(benchmark_evidence, dict) or not all(
            benchmark_evidence.get(key) for key in ("run_id", "evidence_uri")
        ):
            return False
        if req.privacy_tier not in model.get("privacy_tiers", []):
            return False
        if req.allowed_backends and model.get("backend") not in req.allowed_backends:
            return False
        if req.max_cost_per_1k_tokens is not None:
            cost = model.get("cost_per_1k_tokens")
            if cost is None or float(cost) > req.max_cost_per_1k_tokens:
                return False
        if req.max_vram_gb is not None:
            vram = model.get("min_vram_gb")
            if vram is None or float(vram) > req.max_vram_gb:
                return False
        if int(model.get("context_window_tokens", 0)) < req.min_context_tokens:
            return False
        return True

    def select_model(self, task_id: str,
                     requirements: RouteRequirements | None = None) -> dict[str, Any]:
        if task_id not in self.tasks:
            raise RoutingError(
                f"Unknown task '{task_id}'. Preserve it for taxonomy review; execution is blocked."
            )
        req = requirements or RouteRequirements()
        candidates = [
            model for model in self.inventory.get("models", [])
            if isinstance(model, dict) and self._model_is_eligible(model, task_id, req)
        ]
        if not candidates:
            raise RoutingError(
                f"No approved, pinned, evidence-backed model supports task '{task_id}' "
                f"under privacy/resource constraints."
            )

        def rank(model: Mapping[str, Any]) -> tuple[float, float, float, float]:
            return (
                -float(model.get("benchmark_score", 0.0)),
                -float(model.get("reliability_score", 0.0)),
                float(model.get("latency_ms", float("inf"))),
                float(model.get("cost_per_1k_tokens", float("inf"))),
            )

        chosen = dict(sorted(candidates, key=rank)[0])
        task = self.tasks[task_id]
        backend = chosen.get("backend")
        profile = self.matrix.get("execution_profiles", {}).get(backend)
        if not isinstance(profile, dict):
            raise RoutingError(f"Backend '{backend}' has no registered execution profile.")
        pipeline_tag = task.get("pipeline_tag")
        if backend == "transformers_local" and not pipeline_tag:
            raise RoutingError(
                f"Task '{task_id}' has no documented pipeline tag; it requires a custom adapter."
            )
        if backend == "transformers_local":
            local_path = Path(str(chosen.get("local_path", ""))).resolve()
            if not local_path.is_dir():
                raise RoutingError("Local model path is missing; automatic downloads are disabled.")
            artifact_files = chosen.get("artifact_files", [])
            if not artifact_files:
                raise RoutingError("Local model requires a per-file SHA-256 artifact manifest.")
            for artifact in artifact_files:
                if not isinstance(artifact, dict) or not artifact.get("path"):
                    raise RoutingError("Malformed local artifact manifest entry.")
                artifact_path = (local_path / str(artifact["path"])).resolve()
                if local_path not in artifact_path.parents or not artifact_path.is_file():
                    raise RoutingError("Artifact manifest path escapes model directory or is missing.")
                if not SHA256.fullmatch(str(artifact.get("sha256", ""))):
                    raise RoutingError("Artifact manifest contains an invalid SHA-256 digest.")
                if sha256_file(artifact_path) != artifact["sha256"]:
                    raise RoutingError(f"Local model artifact checksum mismatch: {artifact['path']}")
        if backend == "custom_adapter" and not chosen.get("adapter_id"):
            raise RoutingError("Custom adapter model requires adapter_id.")
        if backend == "openai_compatible_endpoint":
            secret_ref = str(chosen.get("endpoint_secret_ref", ""))
            if not secret_ref.startswith(("vault://", "env://", "gh-secret://")):
                raise RoutingError("Endpoint credentials must be secret references, never plaintext.")
        return {
            "task_id": task_id,
            "task_family": task.get("family"),
            "modality": task.get("modality"),
            "pipeline_tag": pipeline_tag,
            "model": chosen,
            "backend": backend,
            "status": "routable_not_yet_executed",
        }

    def execute(self, task_id: str, payload: Mapping[str, Any],
                requirements: RouteRequirements | None = None) -> Any:
        route = self.select_model(task_id, requirements)
        backend = route["backend"]
        executor = self.executors.get(backend)
        if executor is None:
            raise RoutingError(
                f"No executor is registered for backend '{backend}'. "
                "A route plan is not proof of execution."
            )
        return executor.run(route["model"], route, payload)


class TransformersLocalExecutor:
    """Optional local-only Transformers executor; requires a pre-staged model snapshot."""

    def __init__(self, device: str = "cpu") -> None:
        self.device = device
        self._pipelines: dict[tuple[str, str, str], Any] = {}

    def run(self, model: Mapping[str, Any], task: Mapping[str, Any],
            payload: Mapping[str, Any]) -> Any:
        try:
            from transformers import pipeline
        except ImportError as exc:
            raise RoutingError(
                "Install a compatible transformers runtime before enabling this executor."
            ) from exc

        model_path = str(model["local_path"])
        revision = str(model["revision"])
        task_tag = str(task["pipeline_tag"])
        cache_key = (task_tag, model_path, revision)
        pipe = self._pipelines.get(cache_key)
        if pipe is None:
            pipe = pipeline(
                task_tag,
                model=model_path,
                revision=revision,
                device=self.device,
                trust_remote_code=False,
                local_files_only=True,
            )
            self._pipelines[cache_key] = pipe

        inputs = payload.get("inputs")
        if inputs is None:
            raise ValueError("Payload must include 'inputs'.")
        kwargs = payload.get("pipeline_kwargs", {})
        if not isinstance(kwargs, dict):
            raise ValueError("pipeline_kwargs must be an object.")
        return pipe(inputs, **kwargs)


def sha256_file(path: str | Path) -> str:
    """Hash a staged model artifact for inventory verification."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
