"""Original study-guide contract validation and conservative similarity gate."""
from __future__ import annotations

import re
from typing import Any

REQUIRED = (
    "guide_id", "title", "learning_objectives", "lesson",
    "practice_lab", "assessment", "safety_notes",
)


def validate_guide(guide: dict[str, Any]) -> list[str]:
    errors = []
    for key in REQUIRED:
        if key not in guide:
            errors.append(f"missing:{key}")
    for key in ("learning_objectives", "safety_notes"):
        if key in guide and (not isinstance(guide[key], list) or not guide[key]):
            errors.append(f"invalid:{key}")
    for key in ("guide_id", "title", "lesson", "practice_lab", "assessment"):
        if key in guide and (not isinstance(guide[key], str) or not guide[key].strip()):
            errors.append(f"invalid:{key}")
    if "provenance" in guide:
        errors.append("provenance_must_be_stored_outside_learner_guide")
    return errors


def _ngrams(text: str, n: int = 5) -> set[tuple[str, ...]]:
    tokens = re.findall(r"[a-z0-9_]+", text.lower())
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def similarity_ratio(candidate: str, reference: str) -> float:
    """Jaccard overlap of token n-grams; a heuristic, not a legal determination."""
    candidate_ngrams = _ngrams(candidate)
    reference_ngrams = _ngrams(reference)
    if not candidate_ngrams or not reference_ngrams:
        return 0.0
    return len(candidate_ngrams & reference_ngrams) / len(candidate_ngrams | reference_ngrams)


def clean_room_gate(
    guide: dict[str, Any],
    references: list[str],
    threshold: float = 0.18,
) -> dict[str, Any]:
    """Validate a guide and compare it with a non-empty, supplied reference corpus.

    A pass means only that this heuristic did not detect an above-threshold
    match. It is not proof of originality, non-infringement, or legal clearance.
    """
    errors = validate_guide(guide)
    if not isinstance(references, list) or not references:
        errors.append("missing_reference_corpus")
        references = []
    elif any(not isinstance(ref, str) or not ref.strip() for ref in references):
        errors.append("invalid_reference_corpus")

    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool) or not 0 <= threshold <= 1:
        errors.append("invalid_similarity_threshold")
        threshold = 0.18

    candidate = " ".join(
        str(value) for value in guide.values() if isinstance(value, (str, list))
    )
    scores = [
        similarity_ratio(candidate, ref)
        for ref in references
        if isinstance(ref, str) and ref.strip()
    ]
    maximum = max(scores, default=0.0)
    return {
        "accepted": not errors and maximum < threshold,
        "validation_errors": errors,
        "max_ngram_jaccard": round(maximum, 6),
        "threshold": threshold,
        "similarity_method": "token_5gram_jaccard_heuristic",
        "reference_count": len(references),
        "requires_human_rights_review": True,
        "warning": (
            "A similarity-screening pass is not proof of originality, "
            "non-infringement, zero overlap, or rights clearance."
        ),
    }
