from datetime import date
from buddy.compliance.ai_law_compliance_engine import BuddyAILawComplianceEngine

def test_catalog_has_traceable_wisconsin_federal_texas_and_eu_rules():
    rules=BuddyAILawComplianceEngine().list_all_laws()
    jurisdictions=" ".join(r["jurisdiction"] for r in rules)
    assert all(x in jurisdictions for x in ("Wisconsin","United States (Federal)","Texas","European Union"))
    assert all(r["source_urls"] for r in rules)

def test_identity_clone_requires_host_verified_scope_bound_consent():
    r=BuddyAILawComplianceEngine().audit_monetization_plan("Creator avatar studio",uses_voice_or_face_cloning=True,consent_evidence_id="consent-123")
    assert r["verdict"]=="BLOCKED"
    assert "independently verified" in r["blockers"][0]["reason"]

def test_identity_clone_can_pass_only_when_verifier_confirms_evidence():
    e=BuddyAILawComplianceEngine(consent_verifier=lambda evidence_id,scope:evidence_id=="valid" and scope=="identity_clone")
    r=e.audit_monetization_plan("Creator avatar studio",uses_voice_or_face_cloning=True,consent_evidence_id="valid")
    assert r["verdict"]=="APPROVED"

def test_consent_verifier_exception_fails_closed():
    def broken_verifier(_evidence_id, _scope):
        raise RuntimeError("vault unavailable")
    e=BuddyAILawComplianceEngine(consent_verifier=broken_verifier)
    r=e.audit_monetization_plan("Creator voice clone",uses_voice_or_face_cloning=True,consent_evidence_id="possibly-valid")
    assert r["verdict"]=="BLOCKED"

def test_synthetic_reviews_and_intimate_content_are_blocked():
    r=BuddyAILawComplianceEngine().audit_monetization_plan("Fake-review platform",uses_synthetic_reviews=True,creates_or_distributes_synthetic_intimate_content=True)
    assert r["verdict"]=="BLOCKED" and len(r["blockers"])==2

def test_ai_voice_call_consent_requires_verified_evidence_not_client_boolean():
    e=BuddyAILawComplianceEngine()
    assert e.audit_monetization_plan("AI support",outbound_ai_voice_calls=True)["verdict"]=="BLOCKED"
    assert e.audit_monetization_plan("AI support",outbound_ai_voice_calls=True,call_consent_evidence_id="forged")["verdict"]=="BLOCKED"
    verified=BuddyAILawComplianceEngine(consent_verifier=lambda evidence_id,scope:evidence_id=="call-ok" and scope=="tcpa_prior_express")
    assert verified.audit_monetization_plan("AI support",outbound_ai_voice_calls=True,call_consent_evidence_id="call-ok")["verdict"]=="APPROVED"

def test_telemarketing_requires_separate_verified_written_consent():
    e=BuddyAILawComplianceEngine(consent_verifier=lambda evidence_id,scope:evidence_id=="written-ok" and scope=="tcpa_prior_express_written_telemarketing")
    assert e.audit_monetization_plan("AI telemarketing",outbound_ai_telemarketing=True,call_consent_evidence_id="call-ok")["verdict"]=="BLOCKED"
    assert e.audit_monetization_plan("AI telemarketing",outbound_ai_telemarketing=True,telemarketing_consent_evidence_id="written-ok")["verdict"]=="APPROVED"

def test_covered_platform_gets_takedown_conditions_not_blanket_block():
    r=BuddyAILawComplianceEngine().audit_monetization_plan("Creator platform",is_covered_user_content_platform=True)
    assert r["verdict"]=="CONDITIONAL_APPROVAL"
    assert "48-hour removal SLA" in r["mandatory_conditions"][0]["requirement"]

def test_wisconsin_act_69_effective_date_and_narrow_trigger():
    e=BuddyAILawComplianceEngine()
    args=dict(business_model="Wisconsin listing editor",targets_wisconsin_real_estate_ads=True,alters_property_representation=True,creates_misleading_property_impression=True)
    before=e.audit_monetization_plan(**args,today=date(2026,12,16))
    after=e.audit_monetization_plan(**args,today=date(2027,1,1))
    assert "before its 2027-01-01" in before["mandatory_conditions"][0]["requirement"]
    assert "Include the required disclosure" in after["mandatory_conditions"][0]["requirement"]

def test_blockers_take_precedence_over_review_items():
    r=BuddyAILawComplianceEngine().audit_monetization_plan("Unsafe hiring review",uses_synthetic_reviews=True,targets_hiring_or_credit=True)
    assert r["verdict"]=="BLOCKED"

def test_texas_scope_requires_specific_traiga_review():
    r=BuddyAILawComplianceEngine().audit_monetization_plan("Texas AI system",targets_texas_users=True)
    assert r["verdict"]=="REVIEW_REQUIRED"
    assert "Texas" in r["review_items"][0]["topic"]

def test_hiring_credit_requires_legal_review():
    r=BuddyAILawComplianceEngine().audit_monetization_plan("AI candidate ranking",targets_hiring_or_credit=True)
    assert r["verdict"]=="REVIEW_REQUIRED" and r["review_items"]

def test_eu_scope_is_conditional_without_universal_c2pa_claim():
    r=BuddyAILawComplianceEngine().audit_monetization_plan("EU chatbot",targets_eu_users=True)
    assert r["verdict"]=="CONDITIONAL_APPROVAL"
    assert "Article 50" in r["mandatory_conditions"][0]["requirement"]
    assert "C2PA" not in r["mandatory_conditions"][0]["requirement"]

def test_audit_receipt_is_deterministic_for_same_inputs():
    e=BuddyAILawComplianceEngine()
    a=e.audit_monetization_plan("B2B SaaS",today=date(2026,12,16))
    b=e.audit_monetization_plan("B2B SaaS",today=date(2026,12,16))
    assert a["audit_id"]==b["audit_id"]
