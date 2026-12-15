"""DreamCo's evidence-first, seven-college training strategy framework."""

from training_college.core import MetricResult, TrainerStrategy, TrainingEvidence, certify_strategy
from training_college.targets import load_canonical_targets, validate_canonical_catalog

__all__ = ["MetricResult", "TrainerStrategy", "TrainingEvidence", "certify_strategy", "load_canonical_targets", "validate_canonical_catalog"]
