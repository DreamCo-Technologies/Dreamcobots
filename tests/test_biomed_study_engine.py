from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from buddy.bootcamp.biomed_study_engine import (
    BiomedComplianceError,
    BiomedGenomicsLab,
    BiomedSourceManifest,
)
from buddy.learning.course_track_registry import _rows


def eligible_manifest(**overrides):
    values = {
        "source_id": "OPEN-REFERENCE-01",
        "title": "Approved reference metadata",
        "domain": "genomics",
        "license_spdx": "CC-BY-4.0",
        "contains_phi": False,
        "educational_only": True,
        "provenance_verified": True,
        "rights_review_id": "LEGAL-REVIEW-123",
        "license_url": "https://example.org/license",
        "asset_version": "release-1",
    }
    values.update(overrides)
    return BiomedSourceManifest(**values)


def test_blocks_phi_and_identifiable_genomes(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="PHI"):
        lab.verify_source_eligibility(eligible_manifest(contains_phi=True))
    with pytest.raises(BiomedComplianceError, match="identifiable human genomic"):
        lab.verify_source_eligibility(
            eligible_manifest(identifiable_human_genomic_data=True)
        )


def test_blocks_noncommercial_and_unverified_sources(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="not cleared"):
        lab.verify_source_eligibility(eligible_manifest(license_spdx="CC-BY-NC-4.0"))
    with pytest.raises(BiomedComplianceError, match="provenance"):
        lab.verify_source_eligibility(eligible_manifest(provenance_verified=False))


def test_dna_transcription_translation_and_snv_detection(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    result = lab.analyze_dna_sequence(
        "ATGTATTAA",
        reference_seq="ATGTTTTAA",
        source_id="SYNTHETIC-CASE-1",
        sequence_origin="synthetic",
        reference_sequence_origin="synthetic",
    )
    assert result.mrna_transcript == "AUGUAUUAA"
    assert result.amino_acid_chain == "MY"
    assert result.mutations_detected == [
        {
            "position": "5",
            "ref_base": "T",
            "alt_base": "A",
            "variant_type": "SNV",
        }
    ]


def test_sequence_analysis_is_deterministic_and_receipt_is_idempotent(tmp_path):
    db = tmp_path / "evidence.db"
    lab = BiomedGenomicsLab(str(db))
    first = lab.analyze_dna_sequence(
        "ATGTTTTAA", source_id="SYNTHETIC-CASE-2", sequence_origin="synthetic"
    )
    second = lab.analyze_dna_sequence(
        "ATGTTTTAA", source_id="SYNTHETIC-CASE-2", sequence_origin="synthetic"
    )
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
        lab.analyze_dna_sequence(
            "ATGTTTTAA",
            reference_seq="ATGTTTAA",
            sequence_origin="synthetic",
            reference_sequence_origin="synthetic",
        )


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
    with pytest.raises(
        BiomedComplianceError, match="reference baselines require their own"
    ):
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
        reference_source_manifest=eligible_manifest(
            source_id="APPROVED-REFERENCE-BASELINE"
        ),
    )
    assert result.reference_sequence_origin == "reference"
    assert result.reference_source_id == "APPROVED-REFERENCE-BASELINE"
    assert result.sequence_origin == "synthetic"
    assert result.mutations_detected[0]["position"] == "5"


def test_both_sequence_origins_must_be_explicit(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(ValueError, match="sequence_origin must be explicitly"):
        lab.analyze_dna_sequence("ATGTTTTAA")
    with pytest.raises(
        ValueError, match="reference_sequence_origin must be explicitly"
    ):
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


def test_fasta_parser_accepts_multiline_synthetic_records_and_logs_hash_only(tmp_path):
    db = tmp_path / "evidence.db"
    lab = BiomedGenomicsLab(str(db))
    records = lab.parse_fasta_text(
        ">sample-1 educational fixture\nATGT\nTTTAA\n>sample-2\nCCGG\n",
        sequence_origin="synthetic",
        synthetic_source_id="SYNTHETIC-FASTA-TEST",
    )
    assert [row["record_id"] for row in records] == ["sample-1", "sample-2"]
    assert records[0]["sequence"] == "ATGTTTTAA"
    assert records[0]["length_bp"] == 9
    with sqlite3.connect(db) as conn:
        row = conn.execute(
            "SELECT task_type, passed, evidence_sha256 FROM biomed_study_receipts "
            "WHERE source_id='SYNTHETIC-FASTA-TEST'"
        ).fetchone()
    assert row[0:2] == ("fasta_parse", 1)
    assert len(row[2]) == 64
    assert "ATGTTTTAA" not in row[2]


def test_fasta_parser_rejects_missing_headers_duplicate_ids_and_invalid_bases(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(ValueError, match="before a header"):
        lab.parse_fasta_text("ATGC", sequence_origin="synthetic")
    with pytest.raises(ValueError, match="Duplicate FASTA"):
        lab.parse_fasta_text(">same\nATGC\n>same\nTTTT", sequence_origin="synthetic")
    with pytest.raises(ValueError, match="Invalid FASTA"):
        lab.parse_fasta_text(">bad\nATGN", sequence_origin="synthetic")


def test_fastq_parser_checks_four_line_structure_and_phred33_quality(tmp_path):
    db = tmp_path / "evidence.db"
    lab = BiomedGenomicsLab(str(db))
    records = lab.parse_fastq_text(
        "@read-1 educational fixture\nACGT\n+read-1\nIIII\n",
        sequence_origin="synthetic",
        synthetic_source_id="SYNTHETIC-FASTQ-TEST",
        minimum_phred=40,
    )
    assert records[0]["sequence"] == "ACGT"
    assert records[0]["quality_min_phred"] == 40
    assert records[0]["quality_mean_phred"] == 40.0
    with sqlite3.connect(db) as conn:
        row = conn.execute(
            "SELECT task_type, passed FROM biomed_study_receipts "
            "WHERE source_id='SYNTHETIC-FASTQ-TEST'"
        ).fetchone()
    assert row == ("fastq_parse_quality_check", 1)


def test_fastq_parser_rejects_truncated_mismatched_and_low_quality_records(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(ValueError, match="four-line"):
        lab.parse_fastq_text("@read\nACGT\n+\n", sequence_origin="synthetic")
    with pytest.raises(ValueError, match="lengths differ"):
        lab.parse_fastq_text("@read\nACGT\n+\nIII", sequence_origin="synthetic")
    with pytest.raises(ValueError, match="mismatched"):
        lab.parse_fastq_text("@read\nACGT\n+other\nIIII", sequence_origin="synthetic")
    with pytest.raises(ValueError, match="below"):
        lab.parse_fastq_text(
            "@read\nACGT\n+\n!!!!", sequence_origin="synthetic", minimum_phred=20
        )


def test_reference_fasta_requires_item_level_rights_and_provenance(tmp_path):
    lab = BiomedGenomicsLab(str(tmp_path / "evidence.db"))
    with pytest.raises(BiomedComplianceError, match="verified item-level"):
        lab.parse_fasta_text(">reference\nACGT", sequence_origin="reference")
    manifest = eligible_manifest(source_id="APPROVED-FASTA-REFERENCE")
    records = lab.parse_fasta_text(
        ">reference\nACGT",
        sequence_origin="reference",
        source_manifest=manifest,
    )
    assert records[0]["sequence_sha256"] == hashlib.sha256(b"ACGT").hexdigest()


def test_requested_biomedical_division_ids_are_authorized_in_separate_domain_namespace():
    root = Path(__file__).resolve().parents[1]
    masterbots = json.loads((root / "config/masterbot-65-registry.json").read_text())
    owners = {row["name"]: row["id"] for row in masterbots["divisions"]}
    assert owners["DreamLegal"] == 23
    assert owners["DreamBenchmark"] == 47
    assert owners["DreamKnowledge"] == 48

    domains = json.loads((root / "config/domain-55-training-registry.json").read_text())
    assert domains["canonical_count"] == 55
    by_name = {row["domain_name"]: row for row in domains["domains"]}
    assert by_name["DreamHealth"]["division_number"] == 48
    assert by_name["DreamScience"]["division_number"] == 47
    assert all(
        by_name[name]["parameter_count_target"] == 54342144
        for name in ("DreamHealth", "DreamScience")
    )
    assert all(
        by_name[name]["model_status"] == "SPECIFIED_NOT_TRAINED"
        for name in ("DreamHealth", "DreamScience")
    )

    categories = json.loads(
        (root / "config/biomed-45m-specialist-category-registry.json").read_text()
    )
    biotech = next(
        row
        for row in categories["categories"]
        if row["division_name"] == "DreamBiotech"
    )
    assert biotech["division_id"] == 23
    assert biotech["model_id"] == "dreamco/category/dreambiotech-54342144"
    assert biotech["target_type"] == "45m_specialist_model_category"
    assert biotech["training_status"] == "SPECIFIED_NOT_TRAINED"

    tracks = json.loads(
        (root / "data/bootcamp/biomed_genomics_tracks.json").read_text()
    )
    requested = {
        row["division"]: row["division_id"] for row in tracks["division_ownership"]
    }
    assert requested == {"DreamHealth": 48, "DreamScience": 47, "DreamBiotech": 23}
    assert tracks["division_mapping"]["status"] == "owner_approved_domain_namespace"
    assert (
        tracks["division_mapping"]["runtime_routing_status"]
        == "NOT_ENABLED_PENDING_DATA_RIGHTS_SCIENTIFIC_REVIEW_AND_RUNTIME_CONTRACT_TESTS"
    )


def test_curriculum_is_registered_but_not_routed_or_published_before_review():
    root = Path(__file__).resolve().parents[1]
    registry = json.loads(
        (root / "config/buddy-course-track-registry.json").read_text()
    )
    track = next(
        item for item in registry["tracks"] if item["id"] == "biomedical-genomics"
    )
    syllabus = json.loads((root / track["source"]).read_text())
    lessons = _rows(track, syllabus, root)

    assert {lesson["id"] for lesson in lessons} == {
        "BIO-101",
        "BIO-201",
        "MED-301",
        "LAB-401",
    }
    assert all(lesson["learner_visible"] is False for lesson in lessons)
    assert all(lesson["review_status"] == "review_required" for lesson in lessons)
    assert all(lesson["division_targets"] == [] for lesson in lessons)
    assert all(
        "no_patient_data" in lesson["training_eligibility"] for lesson in lessons
    )
