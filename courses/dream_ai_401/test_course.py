from __future__ import annotations

import hashlib
from dataclasses import replace

import pytest

from courses.dream_ai_401.distill_engine import (
    DistillationTrace,
    DreamCoDistillationStudio,
    HoldoutAuthorization,
)


def rights_evidence() -> dict[str, object]:
    return {
        "review_status": "approved",
        "commercial_training_allowed": True,
        "rights_evidence_ref": "rights-review://DCO-TEST-001",
        "review_ticket": "DCO-RIGHTS-001",
        "reviewer": "independent-reviewer",
        "reviewed_at": "2026-12-04T12:00:00Z",
        "owner_label": "Synthetic test fixture only; no real asset rights asserted",
        "scope": "synthetic_test_fixture",
        "source_asset_sha256": hashlib.sha256(b"synthetic fixture").hexdigest(),
    }


def trace(
    trace_id: str,
    answer: str,
    *,
    rights: dict[str, object] | None = None,
) -> DistillationTrace:
    item = DistillationTrace(
        trace_id=trace_id,
        prompt="Solve 3x - 9 = 0",
        solution_steps=["Add 9 to both sides to obtain 3x = 9.", "Divide both sides by 3 to obtain x = 3."],
        final_answer=answer,
        teacher_id="dreamco-synthetic-teacher-fixture",
        rights_evidence=rights if rights is not None else {},
    )
    if rights is None:
        evidence = rights_evidence()
        evidence["trace_content_sha256"] = DreamCoDistillationStudio.trace_content_sha256(item)
        item.rights_evidence = evidence
    return item


def authorization(
    items: list[dict[str, str]],
    *,
    baseline_pass_rate: float = 0.5,
) -> HoldoutAuthorization:
    dataset_sha256 = DreamCoDistillationStudio.holdout_items_sha256(items)
    return HoldoutAuthorization(
        evaluator_id="independent-evaluator-fixture",
        authorization_ref="EVAL-AUTH-001",
        holdout_dataset_sha256=dataset_sha256,
        signed_receipt_ref="evidence://signed-evaluator-receipt",
        evaluator_only=True,
        training_worker_receives_holdout=False,
        baseline_model_id="dreamco-baseline-fixture-v1",
        baseline_model_sha256="a" * 64,
        baseline_evidence_ref="evidence://pinned-baseline-receipt",
        baseline_holdout_dataset_sha256=dataset_sha256,
        baseline_pass_rate=baseline_pass_rate,
    )


def test_rights_gate_and_sandbox_rejection_are_fail_closed() -> None:
    studio = DreamCoDistillationStudio()
    licensed = trace("trace-good", "3")
    unlicensed = trace(
        "trace-unlicensed",
        "2",
        rights={"commercial_training_allowed": False, "review_status": "pending"},
    )
    wrong = trace("trace-wrong", "99")

    accepted, rejected = studio.filter_and_verify_traces(
        [licensed, unlicensed, wrong],
        lambda prompt, answer: answer == "3",
    )

    assert [item.trace_id for item in accepted] == ["trace-good"]
    assert {item["reason"] for item in rejected} == {
        "blocked_unverified_commercial_rights",
        "failed_sandbox_verifier",
    }


def test_verifier_exception_is_quarantined() -> None:
    studio = DreamCoDistillationStudio()
    accepted, rejected = studio.filter_and_verify_traces(
        [trace("trace-error", "3")],
        lambda _prompt, _answer: (_ for _ in ()).throw(RuntimeError("do not leak this")),
    )
    assert accepted == []
    assert rejected == [{"trace_id": "trace-error", "reason": "sandbox_verifier_error"}]


def test_preference_pair_requires_same_prompt_and_rights_cleared_negative() -> None:
    studio = DreamCoDistillationStudio()
    chosen = trace("chosen", "3")
    rejected_candidate = trace("rejected", "99")
    accepted, rejection_log = studio.filter_and_verify_traces(
        [chosen, rejected_candidate],
        lambda _prompt, answer: answer == "3",
    )
    pairs = studio.build_preference_pairs(accepted, [chosen, rejected_candidate], rejection_log)
    assert len(pairs) == 1
    assert pairs[0]["chosen"] == "3"
    assert pairs[0]["rejected"] == "99"


def test_teach_back_requires_verified_rights_and_sandbox() -> None:
    studio = DreamCoDistillationStudio()
    item = trace("trace-unverified", "3")
    with pytest.raises(PermissionError):
        studio.build_teach_back_lesson(item)

    accepted, _ = studio.filter_and_verify_traces([item], lambda _prompt, _answer: True)
    lesson = studio.build_teach_back_lesson(accepted[0])
    assert lesson["course_id"] == "dream-ai-401"
    assert len(lesson["lesson_sha256"]) == 64
    assert lesson["mastery_awarded"] is False
    assert "auditable_solution_steps" in lesson


def test_torch_distillation_loss_and_gradient_flow() -> None:
    torch = pytest.importorskip("torch")
    studio = DreamCoDistillationStudio(temperature=2.0, alpha_soft=0.7)
    teacher_logits = torch.tensor([[4.0, 1.0, -1.0], [0.5, 3.5, 0.2]])
    student_logits = torch.tensor(
        [[1.0, 1.0, 1.0], [1.0, 1.0, 1.0]],
        requires_grad=True,
    )
    targets = torch.tensor([0, 1], dtype=torch.long)
    loss = studio.compute_distillation_loss(student_logits, teacher_logits, targets)
    loss.backward()
    assert torch.isfinite(loss)
    assert loss.item() > 0.0
    assert student_logits.grad is not None
    assert torch.isfinite(student_logits.grad).all()


def test_distillation_rejects_invalid_shapes_and_nonfinite_logits() -> None:
    torch = pytest.importorskip("torch")
    studio = DreamCoDistillationStudio()
    student = torch.tensor([[float("nan"), 0.0]], requires_grad=True)
    teacher = torch.tensor([[1.0, 0.0]])
    with pytest.raises(ValueError, match="finite"):
        studio.compute_distillation_loss(student, teacher, torch.tensor([0]))
    with pytest.raises(ValueError, match="identical shapes"):
        studio.compute_distillation_loss(torch.zeros((2, 3)), torch.zeros((1, 3)), torch.tensor([0, 1]))


def test_holdout_requires_authorization_minimum_and_beats_baseline() -> None:
    studio = DreamCoDistillationStudio(minimum_holdout_items=2)
    items = [
        {"item_id": "h1", "prompt": "Solve 4x - 12 = 0", "expected": "3"},
        {"item_id": "h2", "prompt": "Solve 5x - 10 = 0", "expected": "2"},
    ]
    result = studio.run_holdout_exam(
        ["Solve 3x - 9 = 0"],
        items,
        lambda prompt: "3" if "4x" in prompt else "2",
        authorization=authorization(items),
    )
    assert result["pass_rate"] == 1.0
    assert result["beats_pinned_baseline"] is True
    assert result["exam_passed"] is True
    assert result["eligible_for_independent_graduation_review"] is True
    assert result["certified"] is False
    assert result["mastery_awarded"] is False
    assert result["production_promotion_authorized"] is False


def test_holdout_rejects_empty_duplicate_and_contaminated_sets() -> None:
    studio = DreamCoDistillationStudio(minimum_holdout_items=1)
    empty_items: list[dict[str, str]] = []
    with pytest.raises(ValueError, match="at least"):
        studio.run_holdout_exam(
            ["train prompt"], empty_items, lambda _prompt: "ok",
            authorization=authorization(empty_items),
        )
    contaminated = [{"item_id": "h1", "prompt": " solve 3x - 9 = 0 ", "expected": "3"}]
    with pytest.raises(ValueError, match="contamination"):
        studio.run_holdout_exam(
            ["Solve 3x - 9 = 0"], contaminated, lambda _prompt: "3",
            authorization=authorization(contaminated),
        )
    duplicate = [
        {"item_id": "h1", "prompt": "same prompt", "expected": "3"},
        {"item_id": "h2", "prompt": " SAME   PROMPT ", "expected": "3"},
    ]
    with pytest.raises(ValueError, match="duplicate normalized"):
        studio.run_holdout_exam(
            ["train prompt"], duplicate, lambda _prompt: "3",
            authorization=authorization(duplicate),
        )


def test_holdout_cannot_certify_when_it_does_not_beat_baseline() -> None:
    studio = DreamCoDistillationStudio(minimum_holdout_items=1)
    items = [{"item_id": "h1", "prompt": "new prompt", "expected": "3"}]
    result = studio.run_holdout_exam(
        ["train prompt"],
        items,
        lambda _prompt: "3",
        authorization=authorization(items, baseline_pass_rate=1.0),
        minimum_items=1,
    )
    assert result["exam_passed"] is False
    assert result["certified"] is False



def test_trace_content_change_invalidates_its_rights_receipt() -> None:
    studio = DreamCoDistillationStudio()
    item = trace("trace-mutated", "3")
    item.final_answer = "altered after review"
    accepted, rejected = studio.filter_and_verify_traces([item], lambda _prompt, _answer: True)
    assert accepted == []
    assert rejected == [
        {"trace_id": "trace-mutated", "reason": "blocked_unverified_commercial_rights"}
    ]


def test_holdout_content_must_match_evaluator_manifest_hash() -> None:
    studio = DreamCoDistillationStudio(minimum_holdout_items=1)
    items = [{"item_id": "h1", "prompt": "new prompt", "expected": "3"}]
    receipt = authorization(items)
    changed = [{"item_id": "h1", "prompt": "changed prompt", "expected": "3"}]
    with pytest.raises(PermissionError, match="dataset hash"):
        studio.run_holdout_exam(
            ["train prompt"],
            changed,
            lambda _prompt: "3",
            authorization=receipt,
        )



def test_holdout_baseline_must_be_pinned_to_the_same_dataset() -> None:
    studio = DreamCoDistillationStudio(minimum_holdout_items=1)
    items = [{"item_id": "h1", "prompt": "new prompt", "expected": "3"}]
    receipt = replace(authorization(items), baseline_holdout_dataset_sha256="f" * 64)
    with pytest.raises(PermissionError, match="pinned baseline"):
        studio.run_holdout_exam(
            ["train prompt"],
            items,
            lambda _prompt: "3",
            authorization=receipt,
        )


def test_numpy_distillation_loss_gradient_matches_finite_differences() -> None:
    np = pytest.importorskip("numpy")
    studio = DreamCoDistillationStudio(temperature=2.0, alpha_soft=0.7)
    rng = np.random.default_rng(0)
    student, teacher = rng.normal(size=(3, 5)), rng.normal(size=(3, 5))
    targets = np.array([0, 3, 4])
    loss, grad = studio.compute_distillation_loss_numpy(student, teacher, targets)
    assert loss > 0 and np.isfinite(grad).all()
    eps = 1e-6
    for i, j in [(0, 0), (1, 3), (2, 1)]:
        up, down = student.copy(), student.copy()
        up[i, j] += eps
        down[i, j] -= eps
        numeric = (
            studio.compute_distillation_loss_numpy(up, teacher, targets)[0]
            - studio.compute_distillation_loss_numpy(down, teacher, targets)[0]
        ) / (2 * eps)
        assert abs(numeric - grad[i, j]) < 1e-6
    with pytest.raises(ValueError, match="finite"):
        studio.compute_distillation_loss_numpy(np.array([[np.nan, 0.0]]), np.zeros((1, 2)), np.array([0]))
    with pytest.raises(ValueError, match="identical shapes"):
        studio.compute_distillation_loss_numpy(np.zeros((2, 3)), np.zeros((1, 3)), np.array([0, 1]))


def test_numpy_and_torch_losses_agree() -> None:
    torch = pytest.importorskip("torch")
    import numpy as np

    studio = DreamCoDistillationStudio(temperature=3.0, alpha_soft=0.4)
    teacher = torch.tensor([[4.0, 1.0, -1.0], [0.5, 3.5, 0.2]])
    student = torch.tensor([[1.0, 0.0, 2.0], [0.3, 1.0, 1.0]], requires_grad=True)
    targets = torch.tensor([0, 1], dtype=torch.long)
    loss = studio.compute_distillation_loss(student, teacher, targets)
    loss.backward()
    np_loss, np_grad = studio.compute_distillation_loss_numpy(
        student.detach().numpy(), teacher.numpy(), targets.numpy()
    )
    assert abs(loss.item() - np_loss) < 1e-5
    assert np.allclose(student.grad.numpy(), np_grad, atol=1e-5)


def test_a_small_student_learns_from_the_teacher() -> None:
    np = pytest.importorskip("numpy")
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/starter_model"))
    from train_tester import TinyLM

    rng = np.random.default_rng(1)
    X = rng.integers(0, 20, (512, 6))
    Y = (X.sum(1) % 20).astype(np.int64)
    teacher = TinyLM(20, seed=3)
    for _ in range(300):
        teacher.step(X, Y, "next_token", 1e-2)
    student = TinyLM(20, dim=8, hidden=32, seed=4)
    studio = DreamCoDistillationStudio(temperature=2.0, alpha_soft=0.7)
    before = student.loss(X, Y)
    t_logits = teacher.forward(X)[2]
    for _ in range(200):
        student.step_with(X, lambda z: studio.compute_distillation_loss_numpy(z, t_logits, Y)[1], 1e-2)
    assert student.loss(X, Y) < before
