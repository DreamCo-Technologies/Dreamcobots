"""Independent metrics for vision-model holdout evaluation."""
from __future__ import annotations

from typing import Any


class VisionEvaluationError(ValueError):
    """Raised when the vision evaluation contract is not satisfied."""


def evaluate_classifier(model: Any, holdout_loader: Any, *, device: str = "cpu", criterion: Any = None) -> dict[str, Any]:
    """Evaluate classification metrics without updating model parameters."""
    try:
        import torch
    except ImportError as exc:
        raise VisionEvaluationError("PyTorch is required for vision evaluation") from exc
    if model is None or holdout_loader is None:
        raise VisionEvaluationError("model and private holdout loader are required")
    model.to(device)
    model.eval()
    total = 0
    correct = 0
    loss_sum = 0.0
    batches = 0
    with torch.inference_mode():
        for batch in holdout_loader:
            if not isinstance(batch, (tuple, list)) or len(batch) < 2:
                raise VisionEvaluationError("each evaluation batch must contain images and labels")
            images, labels = batch[0].to(device), batch[1].to(device)
            logits = model(images)
            predictions = logits.argmax(dim=1)
            total += int(labels.numel())
            correct += int((predictions == labels).sum().item())
            if criterion is not None:
                loss_sum += float(criterion(logits, labels).detach().cpu().item())
            batches += 1
    if total == 0 or batches == 0:
        raise VisionEvaluationError("private holdout loader produced no evaluation examples")
    return {
        "schema": "dreamco.vision_evaluation.v1",
        "examples": total,
        "correct": correct,
        "accuracy": correct / total,
        "mean_batch_loss": loss_sum / batches if criterion is not None else None,
        "evaluation_split": "private_holdout",
        "model_updated_during_evaluation": False
    }
