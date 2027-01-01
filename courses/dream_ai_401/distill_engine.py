"""Governed, clean-room-oriented distillation exercises for DREAM-AI-401.

This module validates rights evidence metadata, runs deterministic rejection
checks, computes a PyTorch distillation objective, and grades an evaluator-
authorized holdout. It does not verify signatures, grant legal rights, expose
private holdout data, train a model, or promote model weights. Those operations
remain in the repository's approved dataset, compute, and evaluation systems.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence


_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_REQUIRED_RIGHTS_FIELDS = (
    "rights_evidence_ref",
    "review_ticket",
    "reviewer",
    "reviewed_at",
    "owner_label",
    "scope",
    "source_asset_sha256",
    "trace_content_sha256",
)


@dataclass
class DistillationTrace:
    """A candidate solution record; solution steps are auditable, not hidden CoT."""

    trace_id: str
    prompt: str
    solution_steps: list[str]
    final_answer: str
    teacher_id: str
    rights_evidence: Mapping[str, Any]
    sandbox_passed: bool = False


@dataclass(frozen=True)
class HoldoutAuthorization:
    """Evaluator-only authorization receipt for one sealed holdout evaluation."""

    evaluator_id: str
    authorization_ref: str
    holdout_dataset_sha256: str
    signed_receipt_ref: str
    evaluator_only: bool
    training_worker_receives_holdout: bool
    baseline_model_id: str
    baseline_model_sha256: str
    baseline_evidence_ref: str
    baseline_holdout_dataset_sha256: str
    baseline_pass_rate: float


@dataclass
class DreamCoDistillationStudio:
    """Test, teach and distill helper with explicit fail-closed boundaries."""

    temperature: float = 2.0
    alpha_soft: float = 0.7
    passing_threshold: float = 0.92
    minimum_holdout_items: int = 30

    def __post_init__(self) -> None:
        if not math.isfinite(self.temperature) or self.temperature <= 0:
            raise ValueError("temperature must be finite and > 0")
        if not math.isfinite(self.alpha_soft) or not 0.0 <= self.alpha_soft <= 1.0:
            raise ValueError("alpha_soft must be between 0.0 and 1.0")
        if not math.isfinite(self.passing_threshold) or not 0.0 <= self.passing_threshold <= 1.0:
            raise ValueError("passing_threshold must be between 0.0 and 1.0")
        if (isinstance(self.minimum_holdout_items, bool)
                or not isinstance(self.minimum_holdout_items, int)
                or self.minimum_holdout_items < 1):
            raise ValueError("minimum_holdout_items must be a positive integer")

    @staticmethod
    def _normalized_prompt(prompt: str) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be a non-empty string")
        return " ".join(prompt.casefold().split())

    @classmethod
    def _prompt_sha256(cls, prompt: str) -> str:
        return hashlib.sha256(cls._normalized_prompt(prompt).encode("utf-8")).hexdigest()

    @staticmethod
    def trace_content_sha256(trace: DistillationTrace) -> str:
        payload = json.dumps(
            {
                "trace_id": trace.trace_id,
                "prompt": trace.prompt,
                "solution_steps": trace.solution_steps,
                "final_answer": trace.final_answer,
                "teacher_id": trace.teacher_id,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _rights_are_approved(evidence: Mapping[str, Any], trace: DistillationTrace | None = None) -> bool:
        if not isinstance(evidence, Mapping):
            return False
        if evidence.get("commercial_training_allowed") is not True:
            return False
        if evidence.get("review_status") != "approved":
            return False
        if any(not isinstance(evidence.get(key), str) or not evidence[key].strip()
               for key in _REQUIRED_RIGHTS_FIELDS):
            return False
        if not _SHA256_RE.fullmatch(str(evidence.get("source_asset_sha256", ""))):
            return False
        if not _SHA256_RE.fullmatch(str(evidence.get("trace_content_sha256", ""))):
            return False
        if trace is not None and evidence.get("trace_content_sha256") != DreamCoDistillationStudio.trace_content_sha256(trace):
            return False
        return True

    def filter_and_verify_traces(
        self,
        candidates: Sequence[DistillationTrace],
        verifier_fn: Callable[[str, str], bool],
    ) -> tuple[list[DistillationTrace], list[dict[str, str]]]:
        """Accept only rights-reviewed traces that pass a deterministic verifier.

        ``verifier_fn`` must be supplied by a separately approved sandbox adapter
        when candidates require code execution. This helper does not create an OS,
        container, network, or resource-isolated sandbox and never executes candidate
        code itself. Verifier exceptions fail closed and are recorded without copying
        exception text or candidate content into the rejection log.
        """
        if not callable(verifier_fn):
            raise TypeError("verifier_fn must be callable")
        accepted: list[DistillationTrace] = []
        rejected: list[dict[str, str]] = []
        seen_ids: set[str] = set()

        for item in candidates:
            if not isinstance(item, DistillationTrace):
                raise TypeError("candidates must contain DistillationTrace records")
            if not item.trace_id or item.trace_id in seen_ids:
                rejected.append({"trace_id": str(item.trace_id), "reason": "missing_or_duplicate_trace_id"})
                continue
            seen_ids.add(item.trace_id)
            if not isinstance(item.prompt, str) or not item.prompt.strip() or not isinstance(item.final_answer, str) or not item.final_answer.strip() or not isinstance(item.teacher_id, str) or not item.teacher_id.strip():
                rejected.append({"trace_id": item.trace_id, "reason": "invalid_trace_content"})
                continue
            if not self._rights_are_approved(item.rights_evidence, item):
                rejected.append({"trace_id": item.trace_id, "reason": "blocked_unverified_commercial_rights"})
                continue
            if not isinstance(item.solution_steps, list) or len(item.solution_steps) < 2 or any(
                not isinstance(step, str) or not step.strip() for step in item.solution_steps
            ):
                rejected.append({"trace_id": item.trace_id, "reason": "insufficient_auditable_solution_steps"})
                continue
            try:
                passed = verifier_fn(item.prompt, item.final_answer)
            except Exception:
                rejected.append({"trace_id": item.trace_id, "reason": "sandbox_verifier_error"})
                continue
            if passed is not True:
                rejected.append({"trace_id": item.trace_id, "reason": "failed_sandbox_verifier"})
                continue
            item.sandbox_passed = True
            accepted.append(item)

        return accepted, rejected

    def build_preference_pairs(
        self,
        accepted: Sequence[DistillationTrace],
        candidates: Sequence[DistillationTrace],
        rejected_log: Sequence[Mapping[str, str]],
    ) -> list[dict[str, str]]:
        """Build chosen/rejected pairs only from rights-cleared same-prompt examples."""
        accepted_by_prompt: dict[str, list[DistillationTrace]] = {}
        for item in accepted:
            if not item.sandbox_passed or not self._rights_are_approved(item.rights_evidence, item):
                continue
            accepted_by_prompt.setdefault(self._prompt_sha256(item.prompt), []).append(item)

        failed_ids = {
            row.get("trace_id")
            for row in rejected_log
            if row.get("reason") == "failed_sandbox_verifier"
        }
        pairs: list[dict[str, str]] = []
        for rejected in candidates:
            if rejected.trace_id not in failed_ids or not self._rights_are_approved(rejected.rights_evidence, rejected):
                continue
            for chosen in accepted_by_prompt.get(self._prompt_sha256(rejected.prompt), []):
                if chosen.trace_id == rejected.trace_id or chosen.final_answer == rejected.final_answer:
                    continue
                pairs.append({
                    "prompt": chosen.prompt,
                    "chosen": chosen.final_answer,
                    "rejected": rejected.final_answer,
                    "chosen_trace_id": chosen.trace_id,
                    "rejected_trace_id": rejected.trace_id,
                    "rights_status": "approved_for_internal_training_pending_dataset_manifest",
                })
        return pairs

    def compute_distillation_loss(self, student_logits: Any, teacher_logits: Any, hard_targets: Any) -> Any:
        """Compute T²-scaled KL(teacher || student) plus hard-target cross entropy.

        PyTorch is imported lazily so rights, provenance and holdout checks remain
        usable in lightweight environments without silently substituting a fake loss.
        """
        try:
            import torch
            import torch.nn.functional as F
        except ImportError as exc:
            raise RuntimeError("PyTorch is required for the real distillation loss") from exc

        if not isinstance(student_logits, torch.Tensor) or not isinstance(teacher_logits, torch.Tensor):
            raise TypeError("student_logits and teacher_logits must be torch.Tensor values")
        if student_logits.ndim != 2 or teacher_logits.ndim != 2:
            raise ValueError("logits must have shape [batch, classes]")
        if student_logits.shape != teacher_logits.shape:
            raise ValueError("student and teacher logits must have identical shapes")
        if not torch.isfinite(student_logits).all() or not torch.isfinite(teacher_logits).all():
            raise ValueError("logits must contain only finite values")
        if not isinstance(hard_targets, torch.Tensor) or hard_targets.ndim != 1:
            raise ValueError("hard_targets must be a one-dimensional torch.Tensor")
        if hard_targets.shape[0] != student_logits.shape[0]:
            raise ValueError("hard_targets batch dimension must match logits")
        if hard_targets.dtype not in (torch.int64, torch.long):
            raise ValueError("hard_targets must contain integer class indices")
        if hard_targets.numel() and (
            int(hard_targets.min().item()) < 0
            or int(hard_targets.max().item()) >= student_logits.shape[-1]
        ):
            raise ValueError("hard_targets contain an out-of-range class index")

        temperature = self.temperature
        teacher_probabilities = F.softmax(teacher_logits.detach() / temperature, dim=-1)
        student_log_probabilities = F.log_softmax(student_logits / temperature, dim=-1)
        soft_loss = F.kl_div(
            student_log_probabilities,
            teacher_probabilities,
            reduction="batchmean",
        ) * (temperature ** 2)
        hard_loss = F.cross_entropy(student_logits, hard_targets)
        return self.alpha_soft * soft_loss + (1.0 - self.alpha_soft) * hard_loss

    def compute_distillation_loss_numpy(self, student_logits: Any, teacher_logits: Any, hard_targets: Any) -> tuple[float, Any]:
        """The same T²-scaled KL(teacher || student) plus hard-target cross entropy, in NumPy.

        Returns (loss, gradient of the loss with respect to student_logits), so a NumPy model
        can train on it. It computes the real objective; tests compare it with the PyTorch
        version whenever PyTorch is installed, and with finite differences always."""
        import numpy as np

        s = np.asarray(student_logits, dtype=np.float64)
        t = np.asarray(teacher_logits, dtype=np.float64)
        y = np.asarray(hard_targets)
        if s.ndim != 2 or t.ndim != 2:
            raise ValueError("logits must have shape [batch, classes]")
        if s.shape != t.shape:
            raise ValueError("student and teacher logits must have identical shapes")
        if not np.isfinite(s).all() or not np.isfinite(t).all():
            raise ValueError("logits must contain only finite values")
        if y.ndim != 1 or y.shape[0] != s.shape[0]:
            raise ValueError("hard_targets must be one-dimensional and match the batch")
        if not np.issubdtype(y.dtype, np.integer):
            raise ValueError("hard_targets must contain integer class indices")
        if y.size and (int(y.min()) < 0 or int(y.max()) >= s.shape[1]):
            raise ValueError("hard_targets contain an out-of-range class index")

        def log_softmax(z):
            z = z - z.max(axis=1, keepdims=True)
            return z - np.log(np.exp(z).sum(axis=1, keepdims=True))

        T, a, n = self.temperature, self.alpha_soft, s.shape[0]
        log_pt = log_softmax(t / T)
        pt = np.exp(log_pt)
        log_ps_T = log_softmax(s / T)
        soft = float((pt * (log_pt - log_ps_T)).sum() / n) * T * T
        log_ps = log_softmax(s)
        hard = float(-log_ps[np.arange(n), y].mean())
        onehot = np.zeros_like(s)
        onehot[np.arange(n), y] = 1.0
        grad = (a * T * (np.exp(log_ps_T) - pt) + (1.0 - a) * (np.exp(log_ps) - onehot)) / n
        return a * soft + (1.0 - a) * hard, grad

    def build_teach_back_lesson(self, trace: DistillationTrace) -> dict[str, Any]:
        """Create a teach-back card from an approved, sandbox-verified solution."""
        if not trace.sandbox_passed or not self._rights_are_approved(trace.rights_evidence, trace):
            raise PermissionError("teach-back requires rights-approved and sandbox-verified evidence")
        canonical = json.dumps(
            {
                "prompt": trace.prompt,
                "solution_steps": trace.solution_steps,
                "answer": trace.final_answer,
                "teacher_id": trace.teacher_id,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return {
            "course_id": "dream-ai-401",
            "lesson_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            "concept_prompt": trace.prompt,
            "auditable_solution_steps": list(trace.solution_steps),
            "verified_solution": trace.final_answer,
            "teach_back_checkpoint_question": (
                "Explain which evidence supports each solution step and identify one condition "
                "under which the method would not apply."
            ),
            "rights_evidence_ref": trace.rights_evidence["rights_evidence_ref"],
            "mastery_awarded": False,
        }

    @staticmethod
    def holdout_items_sha256(holdout_items: Sequence[Mapping[str, str]]) -> str:
        canonical = json.dumps(
            [dict(item) for item in holdout_items],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def run_holdout_exam(
        self,
        train_prompts: Sequence[str],
        holdout_items: Sequence[Mapping[str, str]],
        student_predict_fn: Callable[[str], str],
        *,
        authorization: HoldoutAuthorization,
        minimum_items: int | None = None,
    ) -> dict[str, Any]:
        """Grade a sealed, evaluator-authorized holdout; never award mastery.

        Prompt-hash comparison catches exact normalized duplicates. It is not a
        semantic-leakage detector; production evaluation must additionally run
        the repository's independent dataset and contamination audits.
        """
        if not train_prompts:
            raise ValueError("training prompts must be non-empty")
        if not callable(student_predict_fn):
            raise TypeError("student_predict_fn must be callable")
        if not isinstance(authorization, HoldoutAuthorization):
            raise PermissionError("an evaluator authorization receipt is required")
        if (
            not isinstance(authorization.evaluator_id, str) or not authorization.evaluator_id.strip()
            or not isinstance(authorization.authorization_ref, str) or not authorization.authorization_ref.strip()
            or not isinstance(authorization.signed_receipt_ref, str) or not authorization.signed_receipt_ref.strip()
            or not isinstance(authorization.holdout_dataset_sha256, str)
            or not _SHA256_RE.fullmatch(authorization.holdout_dataset_sha256)
            or not isinstance(authorization.baseline_model_id, str) or not authorization.baseline_model_id.strip()
            or not isinstance(authorization.baseline_model_sha256, str)
            or not _SHA256_RE.fullmatch(authorization.baseline_model_sha256)
            or not isinstance(authorization.baseline_evidence_ref, str) or not authorization.baseline_evidence_ref.strip()
            or authorization.baseline_holdout_dataset_sha256 != authorization.holdout_dataset_sha256
            or isinstance(authorization.baseline_pass_rate, bool)
            or not isinstance(authorization.baseline_pass_rate, (int, float))
            or not math.isfinite(authorization.baseline_pass_rate)
            or not 0.0 <= authorization.baseline_pass_rate <= 1.0
            or authorization.evaluator_only is not True
            or authorization.training_worker_receives_holdout is not False
        ):
            raise PermissionError("holdout authorization or pinned baseline evidence is incomplete")

        required_count = self.minimum_holdout_items if minimum_items is None else minimum_items
        if isinstance(required_count, bool) or not isinstance(required_count, int) or required_count < 1:
            raise ValueError("minimum_items must be a positive integer")
        if len(holdout_items) < required_count:
            raise ValueError(f"holdout requires at least {required_count} items")
        for item in holdout_items:
            if not isinstance(item, Mapping):
                raise ValueError("each holdout item must be a mapping")
            if (not isinstance(item.get("item_id"), str) or not item["item_id"].strip()
                    or not isinstance(item.get("prompt"), str) or not item["prompt"].strip()
                    or not isinstance(item.get("expected"), str) or not item["expected"].strip()):
                raise ValueError("each holdout item requires non-empty item_id, prompt and expected fields")
        if self.holdout_items_sha256(holdout_items) != authorization.holdout_dataset_sha256:
            raise PermissionError("holdout items do not match the evaluator-authorized dataset hash")

        train_hashes = {self._prompt_sha256(prompt) for prompt in train_prompts}
        holdout_hashes: set[str] = set()
        holdout_ids: set[str] = set()
        passed = 0
        for item in holdout_items:
            item_id = item.get("item_id")
            prompt = item.get("prompt")
            expected = item.get("expected")
            if not isinstance(item_id, str) or not item_id.strip():
                raise ValueError("each holdout item requires a non-empty item_id")
            if item_id in holdout_ids:
                raise ValueError("duplicate holdout item_id detected")
            holdout_ids.add(item_id)
            prompt_hash = self._prompt_sha256(prompt)
            if prompt_hash in train_hashes:
                raise ValueError("contamination detected: normalized holdout prompt exists in training set")
            if prompt_hash in holdout_hashes:
                raise ValueError("duplicate normalized holdout prompt detected")
            holdout_hashes.add(prompt_hash)
            if not isinstance(expected, str) or not expected.strip():
                raise ValueError("each holdout item requires a non-empty expected answer")
            prediction = student_predict_fn(prompt)
            if not isinstance(prediction, str):
                raise TypeError("student prediction must be a string")
            if prediction.strip() == expected.strip():
                passed += 1

        total = len(holdout_items)
        pass_rate = round(passed / total, 4)
        exam_passed = (
            total >= required_count
            and pass_rate >= self.passing_threshold
            and pass_rate > authorization.baseline_pass_rate
        )
        return {
            "course_id": "dream-ai-401",
            "evaluator_id": authorization.evaluator_id,
            "holdout_dataset_sha256": authorization.holdout_dataset_sha256,
            "holdout_total": total,
            "holdout_passed": passed,
            "pass_rate": pass_rate,
            "baseline_model_id": authorization.baseline_model_id,
            "baseline_model_sha256": authorization.baseline_model_sha256,
            "baseline_evidence_ref": authorization.baseline_evidence_ref,
            "baseline_holdout_dataset_sha256": authorization.baseline_holdout_dataset_sha256,
            "baseline_pass_rate": authorization.baseline_pass_rate,
            "beats_pinned_baseline": pass_rate > authorization.baseline_pass_rate,
            "exam_passed": exam_passed,
            "eligible_for_independent_graduation_review": exam_passed,
            "certified": False,
            "mastery_awarded": False,
            "production_promotion_authorized": False,
            "semantic_leakage_check": "NOT_PERFORMED_BY_PROMPT_HASH_CHECK",
        }
