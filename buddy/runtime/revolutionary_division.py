"""Evidence-producing division execution primitives for Buddy OS.

This module is deliberately additive: canonical division identity remains owned by
config/masterbot-65-registry.json. It does not mark any division production-ready.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import time
from typing import Any


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


@dataclass(frozen=True)
class MissionRequest:
    task_id: str
    objective: str
    context: dict[str, Any] = field(default_factory=dict)
    granted_permissions: tuple[str, ...] = ()
    max_retries: int = 2
    min_quality_score: float = 0.85

    def __post_init__(self) -> None:
        if not self.task_id.strip() or not self.objective.strip():
            raise ValueError("task_id and objective are required")
        if not 0 <= self.max_retries <= 10:
            raise ValueError("max_retries must be between 0 and 10")
        if not 0.0 <= self.min_quality_score <= 1.0:
            raise ValueError("min_quality_score must be between 0 and 1")


@dataclass(frozen=True)
class ExecutionReceipt:
    division_number: int
    division_id: str
    division_name: str
    task_id: str
    status: str
    plan_steps: list[str]
    deliverable: dict[str, Any]
    quality_score: float
    critique_notes: list[str]
    latency_ms: float
    timestamp_utc: str
    verification_scope: str
    receipt_sha256: str


class RevolutionaryDivisionBase(ABC):
    """Plan → execute → critique → hash a receipt; never self-certifies deployment."""

    division_number: int
    division_id: str
    division_name: str
    capabilities: tuple[str, ...] = ()
    required_permissions: tuple[str, ...] = ("read:workspace", "execute:sandbox")
    retryable_exceptions: tuple[type[Exception], ...] = (TimeoutError, ConnectionError)

    def __init__(self, circuit_breaker_threshold: int = 5) -> None:
        if circuit_breaker_threshold < 1:
            raise ValueError("circuit_breaker_threshold must be positive")
        self._failure_threshold = circuit_breaker_threshold
        self._consecutive_failures = 0
        self._circuit_open = False

    @property
    def circuit_open(self) -> bool:
        return self._circuit_open

    def verify_permissions(self, granted: tuple[str, ...]) -> None:
        missing = sorted(set(self.required_permissions) - set(granted))
        if missing:
            raise PermissionError(f"[{self.division_id}] permission gate blocked execution; missing={missing}")

    def decompose_objective(self, req: MissionRequest) -> list[str]:
        steps = [f"Validate objective and supplied context: {req.objective}"]
        steps.extend(f"Apply capability: {cap}" for cap in self.capabilities)
        steps.append("Critique deliverable against required evidence and safety checks")
        steps.append("Create canonical SHA-256 execution receipt")
        return steps

    @abstractmethod
    def synthesize_deliverable(self, req: MissionRequest, plan: list[str]) -> dict[str, Any]:
        """Implement specialist work. Return artifacts and verification_checks."""

    def self_critique(self, deliverable: dict[str, Any]) -> tuple[float, list[str]]:
        notes: list[str] = []
        if not isinstance(deliverable, dict) or not deliverable:
            return 0.0, ["Deliverable is empty or not a JSON object."]
        score = 1.0
        if not isinstance(deliverable.get("artifacts"), list) or not deliverable["artifacts"]:
            score -= 0.25
            notes.append("Missing non-empty structured artifacts.")
        checks = deliverable.get("verification_checks")
        if not isinstance(checks, dict) or not checks:
            score -= 0.25
            notes.append("Missing structured verification checks.")
        elif any(value is not True for value in checks.values()):
            score -= 0.25
            notes.append("One or more declared verification checks did not pass.")
        if not notes:
            notes.append("Structural checks passed; domain correctness still requires independent tests.")
        return round(max(0.0, score), 3), notes

    def run_mission(self, req: MissionRequest) -> ExecutionReceipt:
        if self._circuit_open:
            raise RuntimeError(f"[{self.division_id}] circuit breaker is OPEN")
        self.verify_permissions(req.granted_permissions)
        started = time.perf_counter()
        plan = self.decompose_objective(req)
        deliverable: dict[str, Any] = {}
        score = 0.0
        notes: list[str] = []
        last_error: Exception | None = None

        for attempt in range(req.max_retries + 1):
            try:
                deliverable = self.synthesize_deliverable(req, plan)
                score, notes = self.self_critique(deliverable)
                if score >= req.min_quality_score:
                    self._consecutive_failures = 0
                    break
                notes.append(f"Attempt {attempt + 1} did not meet quality threshold {req.min_quality_score:.3f}.")
                # A quality failure is not retried automatically: retrying identical
                # deterministic work can hide a systematic defect.
                break
            except self.retryable_exceptions as exc:
                last_error = exc
                self._consecutive_failures += 1
                if self._consecutive_failures >= self._failure_threshold:
                    self._circuit_open = True
                    raise RuntimeError(f"[{self.division_id}] circuit opened after repeated transient failures") from exc
                if attempt >= req.max_retries:
                    raise
            except Exception:
                self._consecutive_failures += 1
                if self._consecutive_failures >= self._failure_threshold:
                    self._circuit_open = True
                raise

        if last_error is not None and not deliverable:
            raise last_error
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        timestamp = datetime.now(timezone.utc).isoformat()
        status = "VERIFIED" if score >= req.min_quality_score else "DEGRADED"
        signed_fields = {
            "division_number": self.division_number,
            "division_id": self.division_id,
            "division_name": self.division_name,
            "task_id": req.task_id,
            "status": status,
            "plan_steps": plan,
            "deliverable": deliverable,
            "quality_score": score,
            "critique_notes": notes,
            "latency_ms": elapsed,
            "timestamp_utc": timestamp,
            "verification_scope": "STRUCTURAL_ONLY",
        }
        digest = hashlib.sha256(_canonical_json(signed_fields)).hexdigest()
        return ExecutionReceipt(**signed_fields, receipt_sha256=digest)


def verify_receipt_hash(receipt: ExecutionReceipt | dict[str, Any]) -> bool:
    data = asdict(receipt) if hasattr(receipt, "__dataclass_fields__") else dict(receipt)
    expected = data.pop("receipt_sha256", None)
    return isinstance(expected, str) and hashlib.sha256(_canonical_json(data)).hexdigest() == expected
