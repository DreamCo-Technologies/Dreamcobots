"""Orchestrate comparable strategy bake-offs across canonical divisions."""
from __future__ import annotations
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, Sequence
from training_college.core import TrainerStrategy, TrainingContractError, TrainingEvidence, VerifiedDataSplitBinding, certify_strategy
from training_college.targets import load_canonical_targets


@dataclass(frozen=True)
class TrainingDataBatch:
    train_records: Sequence[Mapping[str, Any]]
    holdout_records: Sequence[Mapping[str, Any]]
    data_binding: VerifiedDataSplitBinding
    suite_id: str
    split_id: str


class DatasetSplitLoader(Protocol):
    def load(self, target: Mapping[str, Any]) -> TrainingDataBatch:
        """Return records bound to verified train and evaluation-only holdout splits."""


StrategyFactory = Callable[[Mapping[str, Any]], TrainerStrategy]


def run_bakeoffs(
    *,
    targets: Sequence[Mapping[str, Any]],
    data_loader: DatasetSplitLoader,
    candidate_factory: StrategyFactory,
    baseline_factory: StrategyFactory,
    checkpoint_root: str | Path,
    evidence_ledger: str | Path,
    min_improvement: float = 0.0,
) -> tuple[TrainingEvidence, ...]:
    """Run one independent bake-off per target; stop immediately on any contract failure."""
    if not targets:
        raise TrainingContractError("at least one canonical target is required")
    seen: set[str] = set()
    results: list[TrainingEvidence] = []
    reference_suite_id: str | None = None
    strategy_instance_ids: set[int] = set()
    strategy_instances: list[TrainerStrategy] = []
    root = Path(checkpoint_root)
    for target in targets:
        division_id = target.get("division_id")
        if not isinstance(division_id, str) or not re.fullmatch(r"(masterbot-\d{3}|domain-[a-z0-9-]+)", division_id):
            raise TrainingContractError("bake-off target must use a canonical division_id")
        if division_id in seen:
            raise TrainingContractError(f"duplicate bake-off target: {division_id}")
        seen.add(division_id)
        batch = data_loader.load(target)
        if not isinstance(batch, TrainingDataBatch):
            raise TrainingContractError(f"{division_id}: dataset loader must return TrainingDataBatch")
        if reference_suite_id is None:
            reference_suite_id = batch.suite_id
        elif batch.suite_id != reference_suite_id:
            raise TrainingContractError("all canonical targets must use the same benchmark suite")
        candidate = candidate_factory(target)
        baseline = baseline_factory(target)
        if not isinstance(candidate, TrainerStrategy) or not isinstance(baseline, TrainerStrategy):
            raise TrainingContractError(f"{division_id}: strategy factories must return TrainerStrategy instances")
        if candidate is baseline or id(candidate) in strategy_instance_ids or id(baseline) in strategy_instance_ids:
            raise TrainingContractError(f"{division_id}: each target requires fresh, independent candidate and baseline strategy instances")
        strategy_instance_ids.update((id(candidate), id(baseline)))
        strategy_instances.extend((candidate, baseline))
        if not re.fullmatch(r"[a-z0-9_.-]+", candidate.strategy_id):
            raise TrainingContractError(f"{division_id}: candidate strategy_id is not a safe artifact name")
        destination = root / division_id / f"{candidate.strategy_id}.candidate.json"
        results.append(certify_strategy(
            candidate=candidate,
            baseline=baseline,
            train_records=batch.train_records,
            holdout_records=batch.holdout_records,
            data_binding=batch.data_binding,
            division_target=division_id,
            suite_id=batch.suite_id,
            split_id=batch.split_id,
            checkpoint_path=destination,
            evidence_ledger=evidence_ledger,
            min_improvement=min_improvement,
        ))
    return tuple(results)


def run_canonical_bakeoffs(
    *,
    catalog_path: str | Path,
    data_loader: DatasetSplitLoader,
    candidate_factory: StrategyFactory,
    baseline_factory: StrategyFactory,
    checkpoint_root: str | Path,
    evidence_ledger: str | Path,
    min_improvement: float = 0.0,
) -> tuple[TrainingEvidence, ...]:
    """Load the validated 65 + 55 catalog, then run all 120 targets independently."""
    targets = load_canonical_targets(catalog_path)
    if len(targets) != 120:
        raise TrainingContractError("canonical bake-off requires all 120 independent targets")
    return run_bakeoffs(
        targets=targets, data_loader=data_loader,
        candidate_factory=candidate_factory, baseline_factory=baseline_factory,
        checkpoint_root=checkpoint_root, evidence_ledger=evidence_ledger,
        min_improvement=min_improvement,
    )
