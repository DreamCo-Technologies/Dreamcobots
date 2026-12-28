"""FastAPI endpoints for Buddy's evidence-gated AI law policy catalogue."""
from __future__ import annotations
from datetime import date
from typing import Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from buddy.compliance.ai_law_compliance_engine import BuddyAILawComplianceEngine

router=APIRouter(prefix="/api/buddy/ai-laws",tags=["buddy-ai-law-compliance"])
# No trusted ConsentVault verifier is installed here; cloning stays blocked until
# the canonical host injects a verifier that checks subject, scope, expiry, revocation.
engine=BuddyAILawComplianceEngine()

class MonetizationAuditRequest(BaseModel):
    business_model: str=Field(min_length=3,max_length=500)
    jurisdiction: str=Field(default="US",min_length=2,max_length=100)
    uses_voice_or_face_cloning: bool=False
    consent_evidence_id: str|None=Field(default=None,max_length=256)
    creates_or_distributes_synthetic_intimate_content: bool=False
    uses_synthetic_reviews: bool=False
    outbound_ai_voice_calls: bool=False
    outbound_ai_telemarketing: bool=False
    call_consent_evidence_id: str|None=Field(default=None,max_length=256)
    telemarketing_consent_evidence_id: str|None=Field(default=None,max_length=256)
    targets_wisconsin_real_estate_ads: bool=False
    alters_property_representation: bool=False
    creates_misleading_property_impression: bool=False
    targets_hiring_or_credit: bool=False
    targets_eu_users: bool=False
    targets_texas_users: bool=False
    uses_high_impact_or_sensitive_decisioning: bool=False
    is_covered_user_content_platform: bool=False
    today: date|None=None

@router.get("/statutes")
def get_statutes(jurisdiction: str="all")->dict[str,Any]:
    return {"jurisdiction_filter":jurisdiction,"statutes":engine.list_all_laws(jurisdiction),"as_of":"2026-12-16"}

@router.get("/playbooks")
def get_legal_monetization_playbooks()->dict[str,Any]:
    return {"playbooks":list(engine.LEGAL_MONETIZATION_PLAYBOOKS)}

@router.post("/audit")
def audit_monetization(req: MonetizationAuditRequest)->dict[str,Any]:
    try:
        return engine.audit_monetization_plan(**req.model_dump())
    except (TypeError,ValueError) as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
