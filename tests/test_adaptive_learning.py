import pytest

from buddy.teaching.adaptive_learning import LearningAssessment, assess_and_adapt


def test_human_learner_advances_only_with_retention_transfer_and_low_hint_use():
    result = assess_and_adapt(
        LearningAssessment(
            learner_id="learner-1",
            capability_id="python.functions",
            audience="human",
            accuracy=0.96,
            retention=0.92,
            transfer=0.88,
            hints_used=0,
            attempts=5,
        )
    )
    assert result.mastery_verified
    assert result.next_action == "advance_and_retest"
    assert result.next_difficulty == "increase"


def test_low_retention_triggers_reteaching_even_when_accuracy_is_high():
    result = assess_and_adapt(
        LearningAssessment(
            learner_id="learner-2",
            capability_id="rust.ownership",
            audience="human",
            accuracy=0.95,
            retention=0.35,
            transfer=0.80,
            hints_used=0,
            attempts=4,
        )
    )
    assert not result.mastery_verified
    assert result.next_action == "reteach_with_scaffolding"


def test_model_needs_independent_holdout_before_mastery():
    result = assess_and_adapt(
        LearningAssessment(
            learner_id="model-41",
            capability_id="reasoning",
            audience="ai_model",
            accuracy=1.0,
            retention=1.0,
            transfer=1.0,
            hints_used=0,
            attempts=100,
            holdout_evaluated=False,
        )
    )
    assert not result.mastery_verified
    assert result.next_action == "run_independent_holdout"


def test_model_holdout_can_verify_mastery():
    result = assess_and_adapt(
        LearningAssessment(
            learner_id="model-41",
            capability_id="reasoning",
            audience="ai_model",
            accuracy=0.94,
            retention=0.90,
            transfer=0.86,
            hints_used=0,
            attempts=100,
            holdout_evaluated=True,
        )
    )
    assert result.mastery_verified


def test_invalid_scores_are_rejected():
    with pytest.raises(ValueError):
        assess_and_adapt(
            LearningAssessment(
                learner_id="x",
                capability_id="y",
                audience="human",
                accuracy=1.2,
                retention=0.8,
                transfer=0.8,
                hints_used=0,
                attempts=1,
            )
        )
