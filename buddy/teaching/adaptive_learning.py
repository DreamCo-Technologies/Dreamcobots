"""Evidence-based adaptive lesson planning for human and AI-model learners."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Audience = Literal["human", "ai_model"]


@dataclass(frozen=True)
class LearningAssessment:
    learner_id: str
    capability_id: str
    audience: Audience
    accuracy: float
    retention: float
    transfer: float
    hints_used: int
    attempts: int
    holdout_evaluated: bool = False

    def validate(self) -> None:
        if not self.learner_id.strip() or not self.capability_id.strip():
            raise ValueError("learner_id and capability_id are required")
        if self.audience not in ("human", "ai_model"):
            raise ValueError("unsupported learner audience")
        for name in ("accuracy", "retention", "transfer"):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.hints_used < 0 or self.attempts < 1:
            raise ValueError(
                "hints_used must be non-negative and attempts must be positive"
            )


@dataclass(frozen=True)
class LearningDecision:
    learner_id: str
    capability_id: str
    audience: Audience
    score: float
    confidence: str
    next_action: str
    next_difficulty: str
    mastery_verified: bool
    reason: str


def assess_and_adapt(assessment: LearningAssessment) -> LearningDecision:
    """Select the next lesson from demonstrated accuracy, retention, and transfer.

    Model mastery requires an independent holdout assessment. A training score or
    an in-distribution evaluation can never promote a model to MASTERED.
    """
    assessment.validate()
    raw = (
        0.50 * assessment.accuracy
        + 0.30 * assessment.retention
        + 0.20 * assessment.transfer
    )
    hint_penalty = min(0.15, assessment.hints_used * 0.025)
    score = round(max(0.0, raw - hint_penalty), 4)
    confidence = (
        "low"
        if assessment.attempts < 3
        else ("medium" if assessment.attempts < 8 else "high")
    )

    if assessment.audience == "ai_model" and not assessment.holdout_evaluated:
        return LearningDecision(
            assessment.learner_id,
            assessment.capability_id,
            assessment.audience,
            score,
            confidence,
            "run_independent_holdout",
            "unchanged",
            False,
            "Model evaluation is not an independent holdout; mastery cannot be awarded.",
        )

    if (
        score >= 0.85
        and assessment.retention >= 0.80
        and assessment.transfer >= 0.75
        and assessment.hints_used <= 1
    ):
        return LearningDecision(
            assessment.learner_id,
            assessment.capability_id,
            assessment.audience,
            score,
            confidence,
            "advance_and_retest",
            "increase",
            True,
            "Strong accuracy, delayed retention, transfer, and low hint dependence.",
        )
    if score < 0.65 or assessment.retention < 0.60:
        return LearningDecision(
            assessment.learner_id,
            assessment.capability_id,
            assessment.audience,
            score,
            confidence,
            "reteach_with_scaffolding",
            "decrease",
            False,
            "Evidence shows a knowledge or retention gap; reinforce prerequisites and reassess.",
        )
    return LearningDecision(
        assessment.learner_id,
        assessment.capability_id,
        assessment.audience,
        score,
        confidence,
        "targeted_practice_then_retest",
        "maintain",
        False,
        "Partial mastery; practice the weakest skill and reassess before promotion.",
    )
