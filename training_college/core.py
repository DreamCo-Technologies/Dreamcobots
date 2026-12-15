"""Shared training strategy contracts and fail-closed benchmark certification."""
from __future__ import annotations
import hashlib
import json
import math
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence


class TrainingContractError(ValueError):
    """Raised when a strategy or its evidence violates the shared contract."""


@dataclass(frozen=True)
class MetricResult:
    metric_name: str
    value: float
    direction: str
    suite_id: str
    split_id: str
    sample_count: int
    split_role: str = "private_holdout"

    def __post_init__(self) -> None:
        if not self.metric_name or not self.suite_id or not self.split_id:
            raise TrainingContractError("metric_name, suite_id, and split_id are required")
        if self.direction not in {"minimize", "maximize"}:
            raise TrainingContractError("direction must be 'minimize' or 'maximize'")
        if self.split_role != "private_holdout":
            raise TrainingContractError("certification metrics must come from a private_holdout split")
        if isinstance(self.value, bool) or not math.isfinite(float(self.value)):
            raise TrainingContractError("metric value must be a finite number")
        if isinstance(self.sample_count, bool) or not isinstance(self.sample_count, int) or self.sample_count <= 0:
            raise TrainingContractError("sample_count must be a positive integer")

    def improvement_over(self, baseline: "MetricResult") -> float:
        identity = ("metric_name", "suite_id", "split_id", "split_role", "direction", "sample_count")
        mismatches = [key for key in identity if getattr(self, key) != getattr(baseline, key)]
        if mismatches:
            raise TrainingContractError("candidate and baseline metrics are not comparable: " + ", ".join(mismatches))
        if self.direction == "minimize":
            return float(baseline.value) - float(self.value)
        return float(self.value) - float(baseline.value)


@dataclass(frozen=True)
class TrainingEvidence:
    schema: str
    strategy_id: str
    baseline_strategy_id: str
    college_id: str
    division_target: str
    baseline_metric: Mapping[str, Any]
    candidate_metric: Mapping[str, Any]
    delta_over_baseline: float
    improvement_over_baseline: float
    tokens_processed: int
    wall_clock_sec: float
    checkpoint_path: str
    checkpoint_sha256: str
    passed_gate: bool
    promotion_status: str


class TrainerStrategy(ABC):
    """Every algorithm plugs into the same data, training, evaluation, and export API."""

    def __init__(self, strategy_id: str, college_id: str, config: Mapping[str, Any] | None = None):
        if not strategy_id or not college_id:
            raise TrainingContractError("strategy_id and college_id are required")
        self.strategy_id = strategy_id
        self.college_id = college_id
        self.config = dict(config or {})

    @abstractmethod
    def prepare_data(self, raw_records: Sequence[Mapping[str, Any]]) -> Any:
        """Convert authorized records to the strategy's native training representation."""

    @abstractmethod
    def train_step(self, batch: Any) -> Mapping[str, float]:
        """Perform one bounded training step and return measured metrics."""

    @abstractmethod
    def evaluate(self, holdout_records: Sequence[Mapping[str, Any]], *, suite_id: str, split_id: str) -> MetricResult:
        """Evaluate without training or tuning on the private holdout."""

    @abstractmethod
    def export_checkpoint(self, destination: Path) -> Mapping[str, Any]:
        """Write a candidate checkpoint and return its non-sensitive manifest."""


def _validate_record_splits(train_records: Sequence[Mapping[str, Any]], holdout_records: Sequence[Mapping[str, Any]]) -> None:
    if not train_records or not holdout_records:
        raise TrainingContractError("non-empty train and private holdout records are required")

    def ids(records: Sequence[Mapping[str, Any]], label: str) -> set[str]:
        values: list[str] = []
        for row in records:
            value = row.get("record_id")
            if not isinstance(value, str) or not value.strip():
                raise TrainingContractError(f"every {label} record requires a stable record_id")
            values.append(value)
        if len(values) != len(set(values)):
            raise TrainingContractError(f"{label} record_ids must be unique")
        return set(values)

    if ids(train_records, "train") & ids(holdout_records, "private holdout"):
        raise TrainingContractError("train/private holdout record leakage detected")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def certify_strategy(*, candidate: TrainerStrategy, baseline: TrainerStrategy,
                     train_records: Sequence[Mapping[str, Any]], holdout_records: Sequence[Mapping[str, Any]],
                     division_target: str, suite_id: str, split_id: str,
                     checkpoint_path: str | Path, evidence_ledger: str | Path,
                     min_improvement: float = 0.0) -> TrainingEvidence:
    """Train both strategies on the same train split and compare on one sealed suite.

    This creates a candidate checkpoint and evidence record. It never changes a
    production alias, deploys a model, or grants mastery.
    """
    import time
    if not division_target or not suite_id or not split_id:
        raise TrainingContractError("division_target, suite_id, and split_id are required")
    if isinstance(min_improvement, bool) or not math.isfinite(min_improvement) or min_improvement < 0:
        raise TrainingContractError("min_improvement must be a finite non-negative number")
    _validate_record_splits(train_records, holdout_records)
    started = time.monotonic()
    baseline_stats = baseline.train_step(baseline.prepare_data(train_records))
    candidate_stats = candidate.train_step(candidate.prepare_data(train_records))
    if not isinstance(baseline_stats, Mapping) or not isinstance(candidate_stats, Mapping):
        raise TrainingContractError("train_step must return a metrics mapping")
    baseline_metric = baseline.evaluate(holdout_records, suite_id=suite_id, split_id=split_id)
    candidate_metric = candidate.evaluate(holdout_records, suite_id=suite_id, split_id=split_id)
    if not isinstance(baseline_metric, MetricResult) or not isinstance(candidate_metric, MetricResult):
        raise TrainingContractError("evaluate must return a MetricResult")
    improvement = candidate_metric.improvement_over(baseline_metric)
    destination = Path(checkpoint_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    candidate.export_checkpoint(destination)
    if not destination.is_file():
        raise TrainingContractError("export_checkpoint must create the requested candidate checkpoint file")
    tokens_processed = int(candidate_stats.get("tokens_processed", 0))
    if tokens_processed < 0:
        raise TrainingContractError("tokens_processed cannot be negative")
    passed = improvement > min_improvement
    evidence = TrainingEvidence(
        schema="dreamco.training_evidence.v1",
        strategy_id=candidate.strategy_id,
        baseline_strategy_id=baseline.strategy_id,
        college_id=candidate.college_id,
        division_target=division_target,
        baseline_metric=asdict(baseline_metric),
        candidate_metric=asdict(candidate_metric),
        delta_over_baseline=float(candidate_metric.value) - float(baseline_metric.value),
        improvement_over_baseline=improvement,
        tokens_processed=tokens_processed,
        wall_clock_sec=round(time.monotonic() - started, 6),
        checkpoint_path=str(destination),
        checkpoint_sha256=_sha256(destination),
        passed_gate=passed,
        promotion_status="ELIGIBLE_FOR_SEPARATE_REVIEW" if passed else "REJECTED",
    )
    ledger = Path(evidence_ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(asdict(evidence), sort_keys=True) + "\n")
    return evidence
