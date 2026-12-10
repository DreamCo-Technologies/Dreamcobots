"""Clean-room biomedical education and synthetic/reference DNA sandbox.

This module is educational software, not a clinical decision-support system.
It never accepts patient records or identifiable human genomic data.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


APPROVED_BIOMED_LICENSES = {
    "CC0-1.0", "CC-BY-4.0", "MIT", "Apache-2.0"
}
MAX_SEQUENCE_BP = 1_000_000
MAX_SEQUENCE_FILE_BYTES = 16 * 1024 * 1024
MAX_SEQUENCE_RECORDS = 10_000
DNA_ALPHABET = frozenset("ACGT")

CODON_TABLE: Dict[str, str] = {
    "UUU":"F","UUC":"F","UUA":"L","UUG":"L","UCU":"S","UCC":"S","UCA":"S","UCG":"S",
    "UAU":"Y","UAC":"Y","UAA":"*","UAG":"*","UGU":"C","UGC":"C","UGA":"*","UGG":"W",
    "CUU":"L","CUC":"L","CUA":"L","CUG":"L","CCU":"P","CCC":"P","CCA":"P","CCG":"P",
    "CAU":"H","CAC":"H","CAA":"Q","CAG":"Q","CGU":"R","CGC":"R","CGA":"R","CGG":"R",
    "AUG":"M","AUU":"I","AUC":"I","AUA":"I","ACU":"T","ACC":"T","ACA":"T","ACG":"T",
    "AAU":"N","AAC":"N","AAA":"K","AAG":"K","AGU":"S","AGC":"S","AGA":"R","AGG":"R",
    "GUU":"V","GUC":"V","GUA":"V","GUG":"V","GCU":"A","GCC":"A","GCA":"A","GCG":"A",
    "GAU":"D","GAC":"D","GAA":"E","GAG":"E","GGU":"G","GGC":"G","GGA":"G","GGG":"G",
}


class BiomedComplianceError(Exception):
    """Raised when a source fails rights, privacy, provenance, or safety gates."""


@dataclass(frozen=True)
class BiomedSourceManifest:
    source_id: str
    title: str
    domain: str
    license_spdx: str
    contains_phi: bool
    educational_only: bool
    division_owner: str = "unassigned_biomedical"
    identifiable_human_genomic_data: bool = False
    provenance_verified: bool = False
    rights_review_id: str = ""
    license_url: str = ""
    asset_version: str = ""


@dataclass
class DNAAnalysisResult:
    sequence_sha256: str
    length_bp: int
    gc_content_pct: float
    complement: str
    reverse_complement: str
    mrna_transcript: str
    amino_acid_chain: str
    sequence_origin: str = "synthetic"
    reference_sequence_origin: Optional[str] = None
    reference_source_id: Optional[str] = None
    mutations_detected: List[Dict[str, str]] = field(default_factory=list)
    interpretation_boundary: str = (
        "Educational computation only; not a clinical interpretation or health-risk result."
    )


class BiomedGenomicsLab:
    """Fail-closed educational sandbox; accepts synthetic or approved reference sequences only."""

    def __init__(self, evidence_db_path: str = "artifacts/telemetry/buddy_evidence.db") -> None:
        self.evidence_db_path = Path(evidence_db_path)
        self.evidence_db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.evidence_db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS biomed_study_receipts (
                    receipt_id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    division_owner TEXT NOT NULL,
                    task_type TEXT NOT NULL,
                    passed INTEGER NOT NULL,
                    evidence_sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_biomed_receipts_source "
                "ON biomed_study_receipts(source_id, created_at)"
            )

    def verify_source_eligibility(self, manifest: BiomedSourceManifest) -> None:
        """Require verified, item-level rights and reject all identifiable human data."""
        reason = None
        if manifest.domain not in {"genomics", "bioinformatics", "medicine", "pharmacology", "protein_structure"}:
            reason = f"Unsupported biomedical source domain '{manifest.domain}'."
        elif manifest.division_owner not in {"DreamHealth", "DreamScience", "DreamBiotech", "unassigned_biomedical"}:
            reason = f"Unsupported division owner '{manifest.division_owner}'."
        elif manifest.contains_phi or manifest.identifiable_human_genomic_data:
            reason = "PHI or identifiable human genomic data is forbidden."
        elif manifest.license_spdx not in APPROVED_BIOMED_LICENSES:
            reason = f"License '{manifest.license_spdx}' is not cleared for commercial DreamCo training."
        elif not manifest.educational_only:
            reason = "Source must be educational_only=True; clinical decision-making is prohibited."
        elif not manifest.provenance_verified:
            reason = "Item-level provenance must be verified before use."
        elif not manifest.rights_review_id.strip() or not manifest.license_url.strip():
            reason = "A recorded rights review ID and license URL are required."
        elif not manifest.asset_version.strip():
            reason = "An immutable asset version or release identifier is required."

        if reason:
            payload_hash = hashlib.sha256(
                json.dumps(asdict(manifest), sort_keys=True).encode("utf-8")
            ).hexdigest()
            self._log_receipt(
                manifest.source_id, manifest.division_owner, "source_eligibility", False, payload_hash
            )
            raise BiomedComplianceError(f"BLOCKED [{manifest.source_id}]: {reason}")

        payload_hash = hashlib.sha256(
            json.dumps(asdict(manifest), sort_keys=True).encode("utf-8")
        ).hexdigest()
        self._log_receipt(
            manifest.source_id, manifest.division_owner, "source_eligibility", True, payload_hash
        )

    @staticmethod
    def _clean_dna(sequence: str, label: str) -> str:
        if not isinstance(sequence, str):
            raise TypeError(f"{label} must be a string.")
        clean = re.sub(r"\s+", "", sequence).upper()
        if not clean or len(clean) > MAX_SEQUENCE_BP or any(base not in DNA_ALPHABET for base in clean):
            raise ValueError(
                f"Invalid {label}: expected 1..{MAX_SEQUENCE_BP} DNA bases using only A, T, C, and G."
            )
        return clean

    def _validate_sequence_origin(
        self,
        sequence_origin: str,
        source_manifest: Optional[BiomedSourceManifest],
        synthetic_source_id: str,
    ) -> tuple[str, str]:
        if sequence_origin not in {"synthetic", "reference"}:
            raise ValueError("sequence_origin must be explicitly set to 'synthetic' or 'reference'.")
        if sequence_origin == "reference":
            if source_manifest is None:
                raise BiomedComplianceError(
                    "BLOCKED: reference sequence input requires a verified item-level source manifest."
                )
            self.verify_source_eligibility(source_manifest)
            return source_manifest.source_id, source_manifest.division_owner
        if source_manifest is not None:
            raise BiomedComplianceError(
                "BLOCKED: synthetic sequence input cannot be paired with a reference-source manifest."
            )
        if not isinstance(synthetic_source_id, str) or not synthetic_source_id.strip():
            raise ValueError("synthetic_source_id must be a non-empty string.")
        return synthetic_source_id, "unassigned_biomedical"

    @staticmethod
    def _bounded_sequence_text(text: str, label: str) -> list[str]:
        if not isinstance(text, str):
            raise TypeError(f"{label} input must be text.")
        if not text or len(text.encode("utf-8")) > MAX_SEQUENCE_FILE_BYTES:
            raise ValueError(f"{label} input must be non-empty and at most {MAX_SEQUENCE_FILE_BYTES} bytes.")
        return text.replace("\\r\\n", "\\n").replace("\\r", "\\n").split("\\n")

    def parse_fasta_text(
        self,
        text: str,
        *,
        sequence_origin: str,
        source_manifest: Optional[BiomedSourceManifest] = None,
        synthetic_source_id: str = "SYNTHETIC-FASTA-001",
    ) -> list[dict[str, object]]:
        """Parse strict FASTA records; persist only hashes and metadata, never sequences."""
        source_id, owner = self._validate_sequence_origin(
            sequence_origin, source_manifest, synthetic_source_id
        )
        lines = self._bounded_sequence_text(text, "FASTA")
        records: list[dict[str, object]] = []
        record_id: Optional[str] = None
        chunks: list[str] = []
        seen: set[str] = set()

        def finish_record() -> None:
            nonlocal record_id, chunks
            if record_id is None:
                return
            sequence = self._clean_dna("".join(chunks), f"FASTA record {record_id}")
            digest = hashlib.sha256(sequence.encode("ascii")).hexdigest()
            records.append({
                "record_id": record_id,
                "sequence": sequence,
                "length_bp": len(sequence),
                "sequence_sha256": digest,
            })
            if len(records) > MAX_SEQUENCE_RECORDS:
                raise ValueError(f"FASTA exceeds {MAX_SEQUENCE_RECORDS} records.")
            record_id, chunks = None, []

        for line_number, raw_line in enumerate(lines, start=1):
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith(">"):
                finish_record()
                record_id = line[1:].strip().split(maxsplit=1)[0] if line[1:].strip() else ""
                if not record_id:
                    raise ValueError(f"FASTA header on line {line_number} has no record identifier.")
                if record_id in seen:
                    raise ValueError(f"Duplicate FASTA record identifier: {record_id}")
                seen.add(record_id)
            else:
                if record_id is None:
                    raise ValueError(f"FASTA sequence appears before a header on line {line_number}.")
                chunks.append(re.sub(r"\\s+", "", line))
        finish_record()
        if not records:
            raise ValueError("FASTA input contains no sequence records.")

        evidence = [{
            "record_id": row["record_id"],
            "length_bp": row["length_bp"],
            "sequence_sha256": row["sequence_sha256"],
        } for row in records]
        payload_hash = hashlib.sha256(
            json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self._log_receipt(source_id, owner, "fasta_parse", True, payload_hash)
        return records

    def parse_fastq_text(
        self,
        text: str,
        *,
        sequence_origin: str,
        source_manifest: Optional[BiomedSourceManifest] = None,
        synthetic_source_id: str = "SYNTHETIC-FASTQ-001",
        minimum_phred: int = 0,
    ) -> list[dict[str, object]]:
        """Parse strict four-line FASTQ records with bounded Phred+33 quality checks."""
        source_id, owner = self._validate_sequence_origin(
            sequence_origin, source_manifest, synthetic_source_id
        )
        if type(minimum_phred) is not int or not 0 <= minimum_phred <= 93:
            raise ValueError("minimum_phred must be an integer from 0 through 93.")
        lines = self._bounded_sequence_text(text, "FASTQ")
        if len(lines) % 4:
            raise ValueError("FASTQ input must contain complete four-line records.")
        records: list[dict[str, object]] = []
        seen: set[str] = set()
        for offset in range(0, len(lines), 4):
            header, sequence_line, plus, quality = lines[offset:offset + 4]
            if not header.startswith("@") or not header[1:].strip():
                raise ValueError(f"FASTQ record {offset // 4 + 1} has an invalid @header.")
            record_id = header[1:].strip().split(maxsplit=1)[0]
            if record_id in seen:
                raise ValueError(f"Duplicate FASTQ record identifier: {record_id}")
            seen.add(record_id)
            if not plus.startswith("+"):
                raise ValueError(f"FASTQ record {record_id} is missing its + separator.")
            plus_id = plus[1:].strip().split(maxsplit=1)[0] if plus[1:].strip() else ""
            if plus_id and plus_id != record_id:
                raise ValueError(f"FASTQ record {record_id} has a mismatched + identifier.")
            sequence = self._clean_dna(sequence_line, f"FASTQ record {record_id}")
            if len(sequence) != len(quality):
                raise ValueError(f"FASTQ record {record_id} sequence and quality lengths differ.")
            if any(ord(char) < 33 or ord(char) > 126 for char in quality):
                raise ValueError(f"FASTQ record {record_id} contains invalid Phred+33 quality characters.")
            scores = [ord(char) - 33 for char in quality]
            minimum = min(scores)
            mean = round(sum(scores) / len(scores), 3)
            if minimum < minimum_phred:
                raise ValueError(
                    f"FASTQ record {record_id} minimum Phred score {minimum} is below {minimum_phred}."
                )
            sequence_hash = hashlib.sha256(sequence.encode("ascii")).hexdigest()
            quality_hash = hashlib.sha256(quality.encode("ascii")).hexdigest()
            records.append({
                "record_id": record_id,
                "sequence": sequence,
                "length_bp": len(sequence),
                "sequence_sha256": sequence_hash,
                "quality_min_phred": minimum,
                "quality_mean_phred": mean,
                "quality_sha256": quality_hash,
            })
            if len(records) > MAX_SEQUENCE_RECORDS:
                raise ValueError(f"FASTQ exceeds {MAX_SEQUENCE_RECORDS} records.")
        if not records:
            raise ValueError("FASTQ input contains no sequence records.")

        evidence = [{
            "record_id": row["record_id"],
            "length_bp": row["length_bp"],
            "sequence_sha256": row["sequence_sha256"],
            "quality_sha256": row["quality_sha256"],
            "quality_min_phred": row["quality_min_phred"],
            "quality_mean_phred": row["quality_mean_phred"],
        } for row in records]
        payload_hash = hashlib.sha256(
            json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self._log_receipt(source_id, owner, "fastq_parse_quality_check", True, payload_hash)
        return records

    def analyze_dna_sequence(
        self,
        dna_seq: str,
        reference_seq: Optional[str] = None,
        source_id: str = "SYNTHETIC-LAB-001",
        reading_frame: int = 0,
        sequence_origin: Optional[str] = None,
        source_manifest: Optional[BiomedSourceManifest] = None,
        reference_sequence_origin: Optional[str] = None,
        reference_source_manifest: Optional[BiomedSourceManifest] = None,
    ) -> DNAAnalysisResult:
        """Compute basic properties on a synthetic/reference coding strand.

        SNV comparison is deliberately limited to equal-length pre-aligned sequences.
        Indels and unaligned sequences require a validated alignment/variant caller.
        """
        if sequence_origin not in {"synthetic", "reference"}:
            raise ValueError("sequence_origin must be explicitly set to 'synthetic' or 'reference'.")
        if sequence_origin == "reference":
            if source_manifest is None:
                raise BiomedComplianceError(
                    "BLOCKED: reference query sequences require a verified item-level source manifest."
                )
            self.verify_source_eligibility(source_manifest)
            source_id = source_manifest.source_id
        elif source_manifest is not None:
            raise BiomedComplianceError(
                "BLOCKED: synthetic query sequences cannot be paired with a reference-source manifest."
            )

        if reference_seq is None:
            if reference_sequence_origin is not None or reference_source_manifest is not None:
                raise ValueError("reference sequence provenance was supplied without a reference sequence.")
            verified_reference_source_id = None
        else:
            if reference_sequence_origin not in {"synthetic", "reference"}:
                raise ValueError("reference_sequence_origin must be explicitly set to 'synthetic' or 'reference'.")
            if reference_sequence_origin == "reference":
                if reference_source_manifest is None:
                    raise BiomedComplianceError(
                        "BLOCKED: reference baselines require their own verified item-level source manifest."
                    )
                self.verify_source_eligibility(reference_source_manifest)
                verified_reference_source_id = reference_source_manifest.source_id
            else:
                if reference_source_manifest is not None:
                    raise BiomedComplianceError(
                        "BLOCKED: synthetic reference baselines cannot be paired with a reference-source manifest."
                    )
                verified_reference_source_id = None

        # The synthetic flag is an explicit caller assertion, not a genomic identity detector.
        # Production adapters must prevent patient-data ingress before calling this method.
        clean_seq = self._clean_dna(dna_seq, "DNA sequence")
        if reading_frame not in (0, 1, 2):
            raise ValueError("reading_frame must be 0, 1, or 2.")

        comp_map = str.maketrans({"A": "T", "T": "A", "C": "G", "G": "C"})
        complement = clean_seq.translate(comp_map)
        reverse_complement = complement[::-1]
        mrna = clean_seq.replace("T", "U")
        amino_acids: List[str] = []
        for i in range(reading_frame, len(mrna) - 2, 3):
            aa = CODON_TABLE[mrna[i:i + 3]]
            if aa == "*":
                break
            amino_acids.append(aa)

        gc_count = clean_seq.count("G") + clean_seq.count("C")
        mutations: List[Dict[str, str]] = []
        if reference_seq is not None:
            ref_clean = self._clean_dna(reference_seq, "reference sequence")
            if len(clean_seq) != len(ref_clean):
                raise ValueError(
                    "Reference and query lengths differ; align sequences with a validated aligner "
                    "before variant comparison. This sandbox does not call indels."
                )
            for idx, (ref_base, alt_base) in enumerate(zip(ref_clean, clean_seq)):
                if ref_base != alt_base:
                    mutations.append({
                        "position": str(idx + 1),
                        "ref_base": ref_base,
                        "alt_base": alt_base,
                        "variant_type": "SNV",
                    })

        seq_hash = hashlib.sha256(clean_seq.encode("ascii")).hexdigest()
        result = DNAAnalysisResult(
            sequence_sha256=seq_hash,
            length_bp=len(clean_seq),
            sequence_origin=sequence_origin,
            reference_sequence_origin=reference_sequence_origin,
            reference_source_id=verified_reference_source_id,
            gc_content_pct=round((gc_count / len(clean_seq)) * 100.0, 2),
            complement=complement,
            reverse_complement=reverse_complement,
            mrna_transcript=mrna,
            amino_acid_chain="".join(amino_acids),
            mutations_detected=mutations,
        )
        evidence_hash = hashlib.sha256(
            json.dumps(asdict(result), sort_keys=True).encode("utf-8")
        ).hexdigest()
        self._log_receipt(source_id, source_manifest.division_owner if source_manifest else "unassigned_biomedical", "dna_sandbox_analysis", True, evidence_hash)
        return result

    def _log_receipt(
        self,
        source_id: str,
        division_owner: str,
        task_type: str,
        passed: bool,
        payload_hash: str,
    ) -> str:
        # Stable receipt identity makes reruns of identical evidence idempotent.
        stable = f"{source_id}:{division_owner}:{task_type}:{int(passed)}:{payload_hash}"
        receipt_id = hashlib.sha256(stable.encode("utf-8")).hexdigest()[:24]
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self.evidence_db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO biomed_study_receipts
                (receipt_id, source_id, division_owner, task_type, passed, evidence_sha256, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (receipt_id, source_id, division_owner, task_type, int(passed), payload_hash, now),
            )
        return receipt_id
