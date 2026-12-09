from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from buddy.learning.course_track_registry import _rows
from buddy.bootcamp.biomed_study_engine import (
    BiomedComplianceError,
    BiomedGenomicsLab,
    BiomedSourceManifest,
)


def eligible_manifest(**overrides):
    values = dict(
        source_id="OPEN-REFERENCE-01",
        title="Approved reference metadata",
        domain="genomics",
        license_spdx="CC-BY-4.0",
        contains_phi=False,
        educational_only=True,
        provenance_verified=True,
        rights_review_id="LEGAL-REVIEW-123",
        license_url="https://example.org/license",
        asset_version="release-1",
    )
    values.update(overrides)
    return BiomedSourceManifest(**values)


def test_blocks_phi_and_identifiable_genomes(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="PHI"):
        lab.verify_source_eligibility(eligible_manifest(contains_phi=True))
    with pytest.raises(BiomedComplianceError, match="identifiable human genomic"):
        lab.verify_source_eligibility(eligible_manifest(identifiable_human_genomic_data=True))


def test_blocks_noncommercial_and_unverified_sources(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="not cleared"):
        lab.verify_source_eligibility(eligible_manifest(license_spdx="CC-BY-NC-4.0"))
    with pytest.raises(BiomedComplianceError, match="provenance"):
        lab.verify_source_eligibility(eligible_manifest(provenance_verified=False))


def test_dna_transcription_translation_and_snv_detection(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    result = lab.analyze_dna_sequence(
        "ATGTATTAA", reference_seq="ATGTTTTAA", source_id="SYNTHETIC-CASE-1", sequence_origin="synthetic", reference_sequence_origin="synthetic"
    )
    assert result.mrna_transcript == "AUGUAUUAA"
    assert result.amino_acid_chain == "MY"
    assert result.mutations_detected == [{
        "position": "5",
        "ref_base": "T",
        "alt_base": "A",
        "variant_type": "SNV",
    }]


def test_sequence_analysis_is_deterministic_and_receipt_is_idempotent(tmp_path):
    db = tmp_path / "evidence.db"
    lab = BiomedGenomicsLab(str(db))
    first = lab.analyze_dna_sequence("ATGTTTTAA", source_id="SYNTHETIC-CASE-2", sequence_origin="synthetic")
    second = lab.analyze_dna_sequence("ATGTTTTAA", source_id="SYNTHETIC-CASE-2", sequence_origin="synthetic")
    assert first == second
    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            "SELECT COUNT(*), MIN(passed) FROM biomed_study_receipts "
            "WHERE source_id = 'SYNTHETIC-CASE-2'"
        ).fetchone()
    assert rows == (1, 1)


def test_rejects_invalid_bases_and_unequal_length_comparison(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(ValueError, match="Invalid DNA sequence"):
        lab.analyze_dna_sequence("ATGN", sequence_origin="synthetic")
    with pytest.raises(ValueError, match="lengths differ"):
        lab.analyze_dna_sequence("ATGTTTTAA", reference_seq="ATGTTTAA", sequence_origin="synthetic", reference_sequence_origin="synthetic")


def test_records_blocked_source_attempts_without_storing_source_payload(tmp_path):
    db = tmp_path / "evidence.db"
    lab = BiomedGenomicsLab(str(db))
    with pytest.raises(BiomedComplianceError):
        lab.verify_source_eligibility(eligible_manifest(contains_phi=True))
    with sqlite3.connect(db) as conn:
        row = conn.execute(
            "SELECT passed, task_type FROM biomed_study_receipts"
        ).fetchone()
    assert row == (0, "source_eligibility")


def test_reference_sequence_requires_verified_manifest(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="verified item-level"):
        lab.analyze_dna_sequence("ATGTTTTAA", sequence_origin="reference")
    manifest = eligible_manifest(source_id="PUBLIC-REFERENCE-1")
    result = lab.analyze_dna_sequence(
        "ATGTTTTAA",
        sequence_origin="reference",
        source_manifest=manifest,
    )
    assert result.length_bp == 9


def test_reference_baseline_requires_independent_manifest_and_rights_review(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="reference baselines require their own"):
        lab.analyze_dna_sequence(
            "ATGTATTAA",
            reference_seq="ATGTTTTAA",
            sequence_origin="synthetic",
            reference_sequence_origin="reference",
        )
    with pytest.raises(BiomedComplianceError, match="not cleared"):
        lab.analyze_dna_sequence(
            "ATGTATTAA",
            reference_seq="ATGTTTTAA",
            sequence_origin="synthetic",
            reference_sequence_origin="reference",
            reference_source_manifest=eligible_manifest(license_spdx="CC-BY-NC-4.0"),
        )
    with pytest.raises(BiomedComplianceError, match="PHI"):
        lab.analyze_dna_sequence(
            "ATGTATTAA",
            reference_seq="ATGTTTTAA",
            sequence_origin="synthetic",
            reference_sequence_origin="reference",
            reference_source_manifest=eligible_manifest(contains_phi=True),
        )
    result = lab.analyze_dna_sequence(
        "ATGTATTAA",
        reference_seq="ATGTTTTAA",
        sequence_origin="synthetic",
        reference_sequence_origin="reference",
        reference_source_manifest=eligible_manifest(source_id="APPROVED-REFERENCE-BASELINE"),
    )
    assert result.reference_sequence_origin == "reference"
    assert result.reference_source_id == "APPROVED-REFERENCE-BASELINE"
    assert result.sequence_origin == "synthetic"
    assert result.mutations_detected[0]["position"] == "5"


def test_both_sequence_origins_must_be_explicit(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(ValueError, match="sequence_origin must be explicitly"):
        lab.analyze_dna_sequence("ATGTTTTAA")
    with pytest.raises(ValueError, match="reference_sequence_origin must be explicitly"):
        lab.analyze_dna_sequence(
            "ATGTATTAA",
            reference_seq="ATGTTTTAA",
            sequence_origin="synthetic",
        )


def test_fasta_whitespace_is_normalized(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    compact = lab.analyze_dna_sequence("ATGTTTTAA", sequence_origin="synthetic")
    wrapped = lab.analyze_dna_sequence("ATG\nTTT TAA", sequence_origin="synthetic")
    assert compact == wrapped


def test_curriculum_is_registered_but_not_routed_or_published_before_review():
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "config/buddy-course-track-registry.json").read_text())
    track = next(item for item in registry["tracks"] if item["id"] == "biomedical-genomics")
    syllabus = json.loads((root / track["source"]).read_text())
    lessons = _rows(track, syllabus, root)

    assert {lesson["id"] for lesson in lessons} == {"BIO-101", "BIO-201", "MED-301", "LAB-401"}
    assert all(lesson["learner_visible"] is False for lesson in lessons)
    assert all(lesson["review_status"] == "review_required" for lesson in lessons)
    assert all(lesson["division_targets"] == [] for lesson in lessons)
    assert all("no_patient_data" in lesson["training_eligibility"] for lesson in lessons)
