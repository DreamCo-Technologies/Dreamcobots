from __future__ import annotations

import hashlib
import sqlite3

import pytest

from buddy.bootcamp.biomed_alignment import align_sequences
from buddy.bootcamp.biomed_study_engine import BiomedComplianceError, BiomedGenomicsLab, BiomedSourceManifest


def eligible_manifest(source_id: str) -> BiomedSourceManifest:
    return BiomedSourceManifest(
        source_id=source_id,
        title="Reviewed educational reference fixture",
        domain="genomics",
        license_spdx="CC-BY-4.0",
        contains_phi=False,
        educational_only=True,
        provenance_verified=True,
        rights_review_id=f"RIGHTS-{source_id}",
        license_url="https://example.org/license",
        asset_version="fixture-v1",
    )


def test_global_alignment_reports_deterministic_insertion_and_deletion_events(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    insertion = align_sequences(
        lab, "ACGGT", "ACGT",
        query_origin="synthetic", reference_origin="synthetic",
    )
    deletion = align_sequences(
        lab, "ACGT", "ACGGT",
        query_origin="synthetic", reference_origin="synthetic",
    )

    assert insertion.aligned_reference == "AC-GT"
    assert insertion.aligned_query == "ACGGT"
    assert insertion.educational_events == ({
        "type": "INSERTION",
        "anchor_after_reference_position_1based": 2,
        "inserted_sequence": "G",
    },)
    assert deletion.educational_events == ({
        "type": "DELETION",
        "reference_start_1based": 3,
        "reference_end_1based": 3,
        "deleted_sequence": "G",
    },)
    assert insertion.identity_pct_excluding_gaps == 100.0


def test_global_alignment_reports_substitutions_with_one_based_reference_positions(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    result = align_sequences(
        lab, "ATGT", "ACGT",
        query_origin="synthetic", reference_origin="synthetic",
    )
    assert result.educational_events == ({
        "type": "SNV",
        "reference_position_1based": 2,
        "reference_base": "C",
        "query_base": "T",
    },)
    assert result.mismatches == 1


def test_reference_inputs_require_independent_item_level_manifests(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="verified item-level"):
        align_sequences(
            lab, "ACGT", "ACGT",
            query_origin="synthetic", reference_origin="reference",
        )

    result = align_sequences(
        lab, "ACGT", "ACGT",
        query_origin="reference",
        reference_origin="reference",
        query_source_manifest=eligible_manifest("QUERY-REFERENCE"),
        reference_source_manifest=eligible_manifest("BASELINE-REFERENCE"),
    )
    assert result.matches == 4


def test_alignment_rejects_invalid_scores_and_computation_over_budget(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(ValueError, match="match_score"):
        align_sequences(
            lab, "ACGT", "ACGT",
            query_origin="synthetic", reference_origin="synthetic",
            match_score=0,
        )
    with pytest.raises(ValueError, match="cell computation budget"):
        align_sequences(
            lab, "A" * 500, "C" * 500,
            query_origin="synthetic", reference_origin="synthetic",
        )


def test_alignment_requires_explicit_origins_and_valid_dna(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(ValueError, match="sequence_origin"):
        align_sequences(lab, "ACGT", "ACGT", query_origin="", reference_origin="synthetic")
    with pytest.raises(ValueError, match="Invalid query sequence"):
        align_sequences(
            lab, "ACGN", "ACGT",
            query_origin="synthetic", reference_origin="synthetic",
        )


def test_alignment_receipt_is_idempotent_and_stores_only_hashes(tmp_path):
    db = tmp_path / "evidence.db"
    lab = BiomedGenomicsLab(str(db))
    first = align_sequences(
        lab, "ACGGT", "ACGT",
        query_origin="synthetic", reference_origin="synthetic",
    )
    second = align_sequences(
        lab, "ACGGT", "ACGT",
        query_origin="synthetic", reference_origin="synthetic",
    )
    assert first == second
    assert first.query_sha256 == hashlib.sha256(b"ACGGT").hexdigest()
    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            "SELECT COUNT(*), MIN(task_type), MIN(evidence_sha256) "
            "FROM biomed_study_receipts WHERE task_type='educational_global_alignment'"
        ).fetchone()
    assert rows[0] == 1
    assert rows[1] == "educational_global_alignment"
    assert len(rows[2]) == 64


def test_alignment_result_carries_nonclinical_and_non_normalization_boundary(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    result = align_sequences(
        lab, "ACGT", "ACGT",
        query_origin="synthetic", reference_origin="synthetic",
    )
    assert "not clinically validated" in result.interpretation_boundary.lower()
    assert "not normalized" in result.interpretation_boundary.lower()
