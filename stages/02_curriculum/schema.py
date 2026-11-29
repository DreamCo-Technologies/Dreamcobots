"""Validated, provenance-first curriculum records for DreamCo's 65 divisions.

This schema stores concise solution rationales, not private chain-of-thought.
Commercial training permission is enforced by Stage 01 at ingestion time.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class KnowledgePillar(str, Enum):
    MEDICAL_CLINICAL = "medical_clinical"
    STEM_SCIENCES = "stem_sciences"
    SOFTWARE_SYSTEMS = "software_systems"
    ML_MULTIMODAL = "ml_multimodal"
    ONET_WORKFORCE = "onet_workforce"
    GENERAL_TEXTBOOKS = "general_textbooks"
    LAW_FINANCE = "law_finance"
    SELF_REPAIR_REASONING = "self_repair_reasoning"


class ModalityType(str, Enum):
    TEXT = "text"
    CODE = "code"
    TOOL_CALL_JSON = "tool_call_json"
    VISION_ROUTE = "vision_route"
    AUDIO_ROUTE = "audio_route"
    TABULAR = "tabular"


class VerificationMethod(str, Enum):
    UNIT_TEST_SANDBOX = "unit_test_sandbox"
    MATH_SYMBOLIC_CHECK = "math_symbolic_check"
    JSON_SCHEMA_GATE = "json_schema_gate"
    CLINICAL_RUBRIC_GATE = "clinical_rubric_gate"
    ONET_SOP_RUBRIC = "onet_sop_rubric"
    CITATION_GROUNDING = "citation_grounding"
    HUMAN_REVIEW = "human_review"


HEX64 = re.compile(r"^[a-f0-9]{64}$")


@dataclass(frozen=True)
class ProvenanceRecord:
    source_id: str
    source_url: str
    source_revision: str
    license_spdx: str
    license_evidence_ref: str
    license_evidence_sha256: str
    policy_decision_id: str
    policy_tier: str
    attribution_required: bool = False

    def validate(self) -> None:
        required = (
            self.source_id, self.source_url, self.source_revision,
            self.license_spdx, self.license_evidence_ref, self.policy_decision_id,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            raise ValueError("provenance fields must be non-empty strings")
        if not self.source_url.startswith("https://"):
            raise ValueError("source_url must use HTTPS")
        if not HEX64.fullmatch(self.license_evidence_sha256.lower()):
            raise ValueError("license evidence must include a SHA-256 digest")
        if self.policy_tier not in {"PUBLIC_DOMAIN", "PERMISSIVE_COMMERCIAL"}:
            raise ValueError("commercial training requires an explicitly approved policy tier")


@dataclass
class SafetyAndCompliance:
    requires_medical_review: bool = False
    requires_legal_financial_review: bool = False
    pii_scrubbed: bool = False
    safety_review_status: str = "pending"


@dataclass
class CurriculumRecord:
    record_id: str
    pillar: KnowledgePillar
    division_id: int
    subdomain: str
    difficulty: int
    modality: ModalityType
    prompt: str
    target_response: str
    solution_rationale: str
    verification_method: VerificationMethod
    provenance: ProvenanceRecord
    verification_payload: dict[str, Any] = field(default_factory=dict)
    onet_task_codes: list[str] = field(default_factory=list)
    hf_task_tags: list[str] = field(default_factory=list)
    safety: SafetyAndCompliance = field(default_factory=SafetyAndCompliance)
    rejected_response: str | None = None

    def validate(self) -> None:
        if not isinstance(self.division_id, int) or isinstance(self.division_id, bool) or not 1 <= self.division_id <= 65:
            raise ValueError("division_id must be an integer from 1 through 65")
        if not 1 <= self.difficulty <= 5:
            raise ValueError("difficulty must be from 1 through 5")
        for name in ("record_id", "subdomain", "prompt", "target_response", "solution_rationale"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if len(self.record_id) > 200:
            raise ValueError("record_id is too long")
        if not isinstance(self.verification_payload, dict):
            raise ValueError("verification_payload must be an object")
        if not isinstance(self.onet_task_codes, list) or not all(isinstance(x, str) and x.strip() for x in self.onet_task_codes):
            raise ValueError("onet_task_codes must be a list of non-empty strings")
        if not isinstance(self.hf_task_tags, list) or not all(isinstance(x, str) and x.strip() for x in self.hf_task_tags):
            raise ValueError("hf_task_tags must be a list of non-empty strings")
        self.provenance.validate()
        if self.pillar == KnowledgePillar.MEDICAL_CLINICAL:
            self.safety.requires_medical_review = True
        if self.pillar == KnowledgePillar.LAW_FINANCE:
            self.safety.requires_legal_financial_review = True
        if self.safety.pii_scrubbed is not True:
            raise ValueError("PII scrub must be explicitly verified before training")
        if self.safety.safety_review_status not in {"approved", "not_required"}:
            raise ValueError("safety review must be approved before training")

    def content_hash(self) -> str:
        payload = {
            "pillar": self.pillar.value,
            "division_id": self.division_id,
            "prompt": self.prompt.strip(),
            "target_response": self.target_response.strip(),
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def to_training_dict(self) -> dict[str, Any]:
        self.validate()
        row = asdict(self)
        row["pillar"] = self.pillar.value
        row["modality"] = self.modality.value
        row["verification_method"] = self.verification_method.value
        row["id"] = self.record_id
        row["sha256"] = self.content_hash()
        row["messages"] = [
            {"role": "user", "content": self.prompt},
            {"role": "assistant", "content": self.target_response},
        ]
        return row

    def to_jsonl(self) -> str:
        return json.dumps(self.to_training_dict(), ensure_ascii=False, sort_keys=True)
