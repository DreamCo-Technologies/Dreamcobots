"""Shared training strategy contracts and fail-closed benchmark certification."""
from __future__ import annotations
import hashlib
import json
import math
import os
import re
import uuid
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
        if isinstance(self.value, bool) or not isinstance(self.value, (int, float)) or not math.isfinite(float(self.value)):
            raise TrainingContractError("metric value must be a finite numeric value")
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
    data_binding: Mapping[str, Any]
    data_binding_sha256: str


@dataclass(frozen=True)
class VerifiedDatasetSplit:
    """Receipt-backed identity and loader binding for one immutable dataset split."""
    dataset_id: str
    manifest_sha256: str
    split_id: str
    loader_split_id: str
    data_plane: str
    license_id: str
    rights_verified: bool
    provenance_verified: bool
    split_hash_verified: bool
    rights_receipt_sha256: str
    provenance_receipt_sha256: str
    split_receipt_sha256: str
    holdout: bool
    training_approved: bool

    def validate(self, role: str) -> None:
        if not isinstance(self.dataset_id, str) or not self.dataset_id.strip() or not isinstance(self.split_id, str) or not self.split_id.strip() or self.loader_split_id != self.split_id:
            raise TrainingContractError("dataset loader must be bound to its exact immutable split ID")
        hashes = (self.manifest_sha256, self.rights_receipt_sha256,
                  self.provenance_receipt_sha256, self.split_receipt_sha256)
        if any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value) for value in hashes):
            raise TrainingContractError("dataset manifest and verification receipts require SHA-256 identities")
        allowed_licenses = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC-BY-4.0", "PUBLIC-DOMAIN", "PROPRIETARY"}
        if self.license_id not in allowed_licenses:
            raise TrainingContractError("dataset license is not approved for DreamCo commercial training")
        if any(value is not True for value in (self.rights_verified, self.provenance_verified, self.split_hash_verified)):
            raise TrainingContractError("dataset rights, provenance, and split hashes must be independently verified")
        if role == "training":
            if self.data_plane not in {"dreamco_owned_training", "licensed_training", "user_contributed_opt_in_training", "public_domain_training", "permissive_commercial_training", "proprietary_training"}:
                raise TrainingContractError("training split uses a non-training data plane")
            if self.holdout is not False or self.training_approved is not True:
                raise TrainingContractError("training split must be approved and cannot be a holdout")
        elif role == "holdout":
            if self.data_plane != "evaluation_only_holdout" or self.holdout is not True or self.training_approved is not False:
                raise TrainingContractError("private holdout must be evaluation-only and blocked from training")
        else:
            raise TrainingContractError("unknown dataset split role")


@dataclass(frozen=True)
class VerifiedDataSplitBinding:
    training: VerifiedDatasetSplit
    private_holdout: VerifiedDatasetSplit

    def validate(self, expected_holdout_split_id: str) -> None:
        self.training.validate("training")
        self.private_holdout.validate("holdout")
        if self.training.dataset_id == self.private_holdout.dataset_id:
            raise TrainingContractError("training and private holdout must use separate dataset identities")
        if self.training.split_id == self.private_holdout.split_id:
            raise TrainingContractError("training and private holdout split IDs must be distinct")
        if self.private_holdout.split_id != expected_holdout_split_id:
            raise TrainingContractError("evaluation loader is not bound to the requested private holdout split")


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


def _validate_record_splits(train_records: Sequence[Mapping[str, Any]], holdout_records: Sequence[Mapping[str, Any]], data_binding: VerifiedDataSplitBinding) -> None:
    if not train_records or not holdout_records:
        raise TrainingContractError("non-empty train and private holdout records are required")

    def ids(records: Sequence[Mapping[str, Any]], label: str, dataset_id: str, split_id: str) -> set[str]:
        values: list[str] = []
        for row in records:
            if row.get("dataset_id") != dataset_id or row.get("split_id") != split_id:
                raise TrainingContractError(f"{label} loader returned a record outside its verified dataset split")
            value = row.get("record_id")
            if not isinstance(value, str) or not value.strip():
                raise TrainingContractError(f"every {label} record requires a stable record_id")
            values.append(value)
        if len(values) != len(set(values)):
            raise TrainingContractError(f"{label} record_ids must be unique")
        return set(values)

    if ids(train_records, "train", data_binding.training.dataset_id, data_binding.training.split_id) & ids(holdout_records, "private holdout", data_binding.private_holdout.dataset_id, data_binding.private_holdout.split_id):
        raise TrainingContractError("train/private holdout record leakage detected")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def certify_strategy(*, candidate: TrainerStrategy, baseline: TrainerStrategy,
                     train_records: Sequence[Mapping[str, Any]], holdout_records: Sequence[Mapping[str, Any]],
                     data_binding: VerifiedDataSplitBinding,
                     division_target: str, suite_id: str, split_id: str,
                     checkpoint_path: str | Path, evidence_ledger: str | Path,
                     min_improvement: float = 0.0) -> TrainingEvidence:
    """Train both strategies on the same train split and compare on one sealed suite.

    This creates a candidate checkpoint and evidence record. It never changes a
    production alias, deploys a model, or grants mastery.
    """
    import time
    if not division_target or not re.fullmatch(r"(masterbot-\d{3}|domain-[a-z0-9-]+)", division_target) or not suite_id or not split_id:
        raise TrainingContractError("canonical division_target, suite_id, and split_id are required")
    if baseline.college_id != "college_0_statistical":
        raise TrainingContractError("certification baseline must be a College 0 statistical strategy")
    if isinstance(min_improvement, bool) or not isinstance(min_improvement, (int, float)) or not math.isfinite(float(min_improvement)) or min_improvement < 0:
        raise TrainingContractError("min_improvement must be a finite non-negative number")
    if not isinstance(data_binding, VerifiedDataSplitBinding):
        raise TrainingContractError("a verified training/private-holdout data binding is required")
    data_binding.validate(split_id)
    _validate_record_splits(train_records, holdout_records, data_binding)
    bind_verified_data = getattr(candidate, "bind_verified_data_binding", None)
    if callable(bind_verified_data):
        bind_verified_data(
            data_binding,
            training_record_ids=[row["record_id"] for row in train_records],
            holdout_record_ids=[row["record_id"] for row in holdout_records],
        )
    started = time.monotonic()
    baseline_stats = baseline.train_step(baseline.prepare_data(train_records))
    candidate_stats = candidate.train_step(candidate.prepare_data(train_records))
    if not isinstance(baseline_stats, Mapping) or not isinstance(candidate_stats, Mapping):
        raise TrainingContractError("train_step must return a metrics mapping")
    baseline_metric = baseline.evaluate(holdout_records, suite_id=suite_id, split_id=split_id)
    candidate_metric = candidate.evaluate(holdout_records, suite_id=suite_id, split_id=split_id)
    if not isinstance(baseline_metric, MetricResult) or not isinstance(candidate_metric, MetricResult):
        raise TrainingContractError("evaluate must return a MetricResult")
    for metric in (baseline_metric, candidate_metric):
        if metric.suite_id != suite_id or metric.split_id != split_id or metric.split_role != "private_holdout":
            raise TrainingContractError("evaluators must score the requested benchmark suite and exact private holdout split")
    improvement = candidate_metric.improvement_over(baseline_metric)
    destination = Path(checkpoint_path)
    ledger = Path(evidence_ledger)
    if destination.resolve(strict=False) == ledger.resolve(strict=False):
        raise TrainingContractError("checkpoint_path and evidence_ledger must resolve to different files")
    destination.parent.mkdir(parents=True, exist_ok=True)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink():
        raise TrainingContractError("candidate checkpoint destination already exists; refusing to overwrite it")

    tokens_value = candidate_stats.get("tokens_processed", 0)
    if (isinstance(tokens_value, bool) or not isinstance(tokens_value, (int, float))
            or not math.isfinite(float(tokens_value)) or int(tokens_value) != tokens_value or tokens_value < 0):
        raise TrainingContractError("tokens_processed must be a finite non-negative integer")
    tokens_processed = int(tokens_value)

    staging = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.staging")
    try:
        candidate.export_checkpoint(staging)
        if not staging.is_file() or staging.is_symlink() or staging.stat().st_size <= 0:
            raise TrainingContractError("export_checkpoint must create a fresh, non-empty regular staging file")
        try:
            os.link(staging, destination)
        except FileExistsError as exc:
            raise TrainingContractError("candidate checkpoint destination already exists; refusing to overwrite it") from exc
        staging.unlink()
    finally:
        if staging.exists():
            staging.unlink()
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
        data_binding=asdict(data_binding),
        data_binding_sha256=hashlib.sha256(json.dumps(asdict(data_binding), sort_keys=True).encode("utf-8")).hexdigest(),
    )
    with ledger.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(asdict(evidence), sort_keys=True) + "\n")
    return evidence
