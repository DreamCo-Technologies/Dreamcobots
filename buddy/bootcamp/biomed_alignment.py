"""Bounded educational global alignment for synthetic or rights-cleared reference sequences.

This is a deterministic teaching implementation of Needleman-Wunsch. It is
not a clinical aligner, validated variant caller, or production genomics pipeline.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from buddy.bootcamp.biomed_study_engine import BiomedGenomicsLab, BiomedSourceManifest

MAX_ALIGNMENT_SEQUENCE_BP = 2_000
MAX_ALIGNMENT_CELLS = 250_000


@dataclass(frozen=True)
class EducationalAlignmentResult:
    method: str
    query_sha256: str
    reference_sha256: str
    alignment_score: int
    aligned_reference: str
    aligned_query: str
    matches: int
    mismatches: int
    gap_columns: int
    identity_pct_excluding_gaps: float
    educational_events: tuple[dict[str, object], ...]
    tie_break_policy: str
    interpretation_boundary: str = (
        "Educational global alignment only. Not clinically validated; events are not "
        "clinical variants and are not normalized or suitable for diagnosis or treatment."
    )


def _validate_scoring(match_score: int, mismatch_score: int, gap_penalty: int) -> None:
    if any(type(value) is not int for value in (match_score, mismatch_score, gap_penalty)):
        raise ValueError("Alignment scores must be integers.")
    if match_score <= 0 or mismatch_score > 0 or gap_penalty >= 0:
        raise ValueError("Require match_score > 0, mismatch_score <= 0, and gap_penalty < 0.")


def _educational_events(aligned_reference: str, aligned_query: str) -> tuple[dict[str, object], ...]:
    events: list[dict[str, object]] = []
    reference_position = 0
    gap_kind: str | None = None
    gap_start = 0
    gap_anchor = 0
    gap_bases: list[str] = []

    def flush_gap() -> None:
        nonlocal gap_kind, gap_start, gap_anchor, gap_bases
        if gap_kind == "INSERTION":
            events.append({
                "type": "INSERTION",
                "anchor_after_reference_position_1based": gap_anchor,
                "inserted_sequence": "".join(gap_bases),
            })
        elif gap_kind == "DELETION":
            deleted = "".join(gap_bases)
            events.append({
                "type": "DELETION",
                "reference_start_1based": gap_start,
                "reference_end_1based": gap_start + len(deleted) - 1,
                "deleted_sequence": deleted,
            })
        gap_kind, gap_start, gap_bases = None, 0, []

    for ref_base, query_base in zip(aligned_reference, aligned_query):
        if ref_base == "-" and query_base == "-":
            raise ValueError("Invalid alignment: a column cannot contain two gaps.")
        if ref_base != "-":
            reference_position += 1
        if ref_base == "-" and query_base != "-":
            if gap_kind != "INSERTION":
                flush_gap()
                gap_kind = "INSERTION"
                gap_anchor = reference_position
            gap_bases.append(query_base)
        elif ref_base != "-" and query_base == "-":
            if gap_kind != "DELETION":
                flush_gap()
                gap_kind = "DELETION"
                gap_start = reference_position
            gap_bases.append(ref_base)
        else:
            flush_gap()
            if ref_base != query_base:
                events.append({
                    "type": "SNV",
                    "reference_position_1based": reference_position,
                    "reference_base": ref_base,
                    "query_base": query_base,
                })
    flush_gap()
    return tuple(events)


def align_sequences(
    lab: "BiomedGenomicsLab",
    query_sequence: str,
    reference_sequence: str,
    *,
    query_origin: str,
    reference_origin: str,
    query_source_manifest: "BiomedSourceManifest | None" = None,
    reference_source_manifest: "BiomedSourceManifest | None" = None,
    synthetic_query_source_id: str = "SYNTHETIC-ALIGNMENT-QUERY",
    synthetic_reference_source_id: str = "SYNTHETIC-ALIGNMENT-REFERENCE",
    match_score: int = 2,
    mismatch_score: int = -1,
    gap_penalty: int = -2,
) -> EducationalAlignmentResult:
    """Globally align bounded teaching sequences and record hash-only evidence.

    The caller must explicitly assert each sequence origin. Reference-origin
    sequences require their own independently verified source manifest. The
    lab's existing rights gate is reused; synthetic labels are not identity
    detection and do not prove that an input contains no personal data.
    """
    _validate_scoring(match_score, mismatch_score, gap_penalty)

    query_source_id, query_owner = lab._validate_sequence_origin(
        query_origin, query_source_manifest, synthetic_query_source_id
    )
    reference_source_id, reference_owner = lab._validate_sequence_origin(
        reference_origin, reference_source_manifest, synthetic_reference_source_id
    )

    query = lab._clean_dna(query_sequence, "query sequence")
    reference = lab._clean_dna(reference_sequence, "reference sequence")
    if len(query) > MAX_ALIGNMENT_SEQUENCE_BP or len(reference) > MAX_ALIGNMENT_SEQUENCE_BP:
        raise ValueError(f"Educational alignment is limited to {MAX_ALIGNMENT_SEQUENCE_BP} bp per sequence.")
    rows, columns = len(reference) + 1, len(query) + 1
    if rows * columns > MAX_ALIGNMENT_CELLS:
        raise ValueError(f"Alignment exceeds the {MAX_ALIGNMENT_CELLS}-cell computation budget.")

    # Needleman-Wunsch global alignment. Ties prefer diagonal, then deletion,
    # then insertion, making repeated runs stable across supported Python versions.
    scores = [[0] * columns for _ in range(rows)]
    trace = [bytearray(columns) for _ in range(rows)]
    for i in range(1, rows):
        scores[i][0] = i * gap_penalty
        trace[i][0] = 2
    for j in range(1, columns):
        scores[0][j] = j * gap_penalty
        trace[0][j] = 3

    for i in range(1, rows):
        ref_base = reference[i - 1]
        for j in range(1, columns):
            query_base = query[j - 1]
            diagonal = scores[i - 1][j - 1] + (
                match_score if ref_base == query_base else mismatch_score
            )
            deletion = scores[i - 1][j] + gap_penalty
            insertion = scores[i][j - 1] + gap_penalty
            candidates = (diagonal, deletion, insertion)
            best = max(candidates)
            scores[i][j] = best
            trace[i][j] = candidates.index(best) + 1

    i, j = len(reference), len(query)
    aligned_reference: list[str] = []
    aligned_query: list[str] = []
    while i or j:
        direction = trace[i][j]
        if i and j and direction == 1:
            aligned_reference.append(reference[i - 1])
            aligned_query.append(query[j - 1])
            i -= 1
            j -= 1
        elif i and (j == 0 or direction == 2):
            aligned_reference.append(reference[i - 1])
            aligned_query.append("-")
            i -= 1
        else:
            aligned_reference.append("-")
            aligned_query.append(query[j - 1])
            j -= 1

    aligned_ref = "".join(reversed(aligned_reference))
    aligned_qry = "".join(reversed(aligned_query))
    matches = sum(a == b and a != "-" for a, b in zip(aligned_ref, aligned_qry))
    mismatches = sum(a != b and a != "-" and b != "-" for a, b in zip(aligned_ref, aligned_qry))
    gap_columns = sum(a == "-" or b == "-" for a, b in zip(aligned_ref, aligned_qry))
    comparable = matches + mismatches
    events = _educational_events(aligned_ref, aligned_qry)

    result = EducationalAlignmentResult(
        method="Needleman-Wunsch-global-educational-v1",
        query_sha256=hashlib.sha256(query.encode("ascii")).hexdigest(),
        reference_sha256=hashlib.sha256(reference.encode("ascii")).hexdigest(),
        alignment_score=scores[-1][-1],
        aligned_reference=aligned_ref,
        aligned_query=aligned_qry,
        matches=matches,
        mismatches=mismatches,
        gap_columns=gap_columns,
        identity_pct_excluding_gaps=round(matches / comparable * 100.0, 3) if comparable else 0.0,
        educational_events=events,
        tie_break_policy="diagonal_then_deletion_then_insertion",
    )

    receipt_payload = {
        "result": asdict(result),
        "query_origin": query_origin,
        "reference_origin": reference_origin,
        "query_source_id": query_source_id,
        "reference_source_id": reference_source_id,
        "scoring": {
            "match": match_score,
            "mismatch": mismatch_score,
            "gap": gap_penalty,
        },
    }
    evidence_hash = hashlib.sha256(
        json.dumps(receipt_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    owner = query_owner if query_owner == reference_owner else "unassigned_biomedical"
    lab._log_receipt(
        f"{query_source_id}::{reference_source_id}",
        owner,
        "educational_global_alignment",
        True,
        evidence_hash,
    )
    return result
