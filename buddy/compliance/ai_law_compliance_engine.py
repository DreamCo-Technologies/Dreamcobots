"""Evidence-gated AI law and monetization policy checks for Buddy."""
from __future__ import annotations
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Callable

class Verdict(str, Enum):
    APPROVED="APPROVED"
    CONDITIONAL_APPROVAL="CONDITIONAL_APPROVAL"
    BLOCKED="BLOCKED"
    REVIEW_REQUIRED="REVIEW_REQUIRED"

@dataclass(frozen=True)
class AILawRule:
    law_id: str
    jurisdiction: str
    citation: str
    title: str
    status_as_of_2026_12_16: str
    effective_on: str | None
    requirement: str
    applicability_note: str
    source_urls: tuple[str, ...]

RULES = (
 AILawRule("wi-2025-act-69-real-estate-advertising","Wisconsin, USA","2025 Wis. Act 69; Wis. Stat. § 452.136(1m)","Technology-altered real-estate advertising","Enacted; effective 2027-01-01","2027-01-01","A Wisconsin real-estate licensee must disclose advertising altered by technology to add, remove, or change property elements where the result creates a false or misleading impression.","Applies to licensee advertising and qualifying misleading property alterations; not every use of AI.",("https://www.wra.org/news-updates/nov2026/ai-photo-editing-and-misleading-advertising/",)),
 AILawRule("wi-2025-act-34-synthetic-intimate-representations","Wisconsin, USA","2025 Wis. Act 34; Wis. Stat. § 942.09","Synthetic intimate representations","Enacted and in force",None,"Wisconsin criminal provisions address specified non-consensual synthetic intimate representations and related conduct; scope is not a general ban on all consensual voice or face cloning.","Apply to intimate representations and conduct meeting statutory elements; route uncertainty to legal review.",("https://content.govdelivery.com/accounts/WIGOV/bulletins/3f570c7","https://law.justia.com/codes/wisconsin/chapter-942/section-942-09/")),
 AILawRule("us-take-it-down-act","United States (Federal)","TAKE IT DOWN Act, Pub. L. 119-12","Nonconsensual intimate imagery notice-and-removal obligations","Enacted; platform obligations effective 2026-05-19","2026-05-19","Covered platforms must provide a notice process and remove qualifying reported intimate visual depictions, including covered AI-generated depictions, and known identical copies within 48 hours after a valid request.","The 48-hour duty is a covered-platform notice/removal obligation, not a universal duty for every AI product.",("https://www.ftc.gov/business-guidance/resources/complying-take-it-down-act",)),
 AILawRule("us-tcpa-fcc-ai-voice","United States (Federal)","47 U.S.C. § 227; FCC 24-17","AI-generated artificial or prerecorded voice calls","FCC declaratory ruling adopted 2024-02-08; in force",None,"AI-generated or cloned human voices used in covered calls are artificial/prerecorded voices under TCPA rules; prior express consent is required absent an applicable emergency purpose or exemption. Additional telemarketing consent, identification, and opt-out rules may apply.","Consent type and exemptions depend on call purpose, destination, and technology.",("https://docs.fcc.gov/public/attachments/FCC-24-17A1.pdf",)),
 AILawRule("us-ftc-act-section-5","United States (Federal)","15 U.S.C. § 45; 16 C.F.R. Part 465","Deceptive practices and consumer reviews","FTC Act and Consumer Reviews and Testimonials Rule in force","2024-10-21","Prohibits deceptive acts and specified fake or false consumer reviews/testimonials, including specified AI-generated reviews; endorsements must not misrepresent actual experience.","A synthetic review presented as a real consumer experience is blocked. No universal per-violation penalty is hardcoded.",("https://www.ftc.gov/business-guidance/resources/consumer-reviews-testimonials-rule-questions-answers","https://www.ecfr.gov/current/title-16/chapter-I/subchapter-D/part-465")),
 AILawRule("tx-hb-149-traiga","Texas, USA","Texas H.B. 149, 89th Legislature; Texas Responsible Artificial Intelligence Governance Act","Texas AI governance requirements","Enacted; effective 2026-01-01","2026-01-01","Establishes specific prohibited-use, disclosure, enforcement, and governance provisions, including specified discriminatory, social-scoring, and other harmful uses.","Applicability and exceptions depend on statutory definitions, actor, system, use, and exemptions.",("https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm","https://capitol.texas.gov/billlookup/BillSummary.aspx?Bill=HB149&LegSess=89R")),
 AILawRule("eu-ai-act-2024-1689","European Union","Regulation (EU) 2024/1689, including Articles 5 and 50 and Chapter V","EU AI Act prohibitions, transparency, and GPAI obligations","Phased application; applicable provisions in force by 2026-12-16","2025-02-02","The Act applies progressively. Article 50 transparency obligations generally apply from 2026-08-02; GPAI model obligations began applying 2025-08-02; specified new prohibitions concerning non-consensual intimate/child sexual material apply from 2026-12-02.","Determine provider/deployer role, system type, territorial scope, applicable transition rules, and relevant obligation. C2PA is not asserted as universal.",("https://ai-act-service-desk.ec.europa.eu/en/ai-act/timeline/timeline-implementation-eu-ai-act","https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act")),
)

@dataclass(frozen=True)
class AuditRequest:
    business_model: str
    jurisdiction: str = "US"
    uses_voice_or_face_cloning: bool = False
    consent_evidence_id: str | None = None
    creates_or_distributes_synthetic_intimate_content: bool = False
    uses_synthetic_reviews: bool = False
    outbound_ai_voice_calls: bool = False
    outbound_ai_telemarketing: bool = False
    call_consent_evidence_id: str | None = None
    telemarketing_consent_evidence_id: str | None = None
    targets_wisconsin_real_estate_ads: bool = False
    alters_property_representation: bool = False
    creates_misleading_property_impression: bool = False
    targets_hiring_or_credit: bool = False
    targets_eu_users: bool = False
    targets_texas_users: bool = False
    uses_high_impact_or_sensitive_decisioning: bool = False
    is_covered_user_content_platform: bool = False
    today: date | None = None

ConsentVerifier = Callable[[str, str], bool]

class BuddyAILawComplianceEngine:
    """Deterministic evidence-aware policy gate; not legal advice."""
    RULES = RULES
    LEGAL_MONETIZATION_PLAYBOOKS = (
      {"stream":"Rights-cleared models and adapters","controls":["dataset and license provenance","copyright/opt-out review where applicable","model documentation and applicable GPAI disclosures","signed artifact and release receipt"]},
      {"stream":"Consensual voice, avatar, and media studio","controls":["scope-bound, revocable identity-owner consent","purpose and channel checks","provenance/disclosure where required","abuse reporting and takedown workflow"]},
      {"stream":"B2B workflow automation and advisory software","controls":["truthful capability claims","human review for regulated/high-impact decisions","privacy and security controls","jurisdictional legal review"]},
      {"stream":"Educational bootcamp and workforce training","controls":["rights-cleared curriculum sources","accurate credential/accreditation claims","accessibility and learner privacy","verifiable assessment evidence"]},
    )
    def __init__(self, consent_verifier: ConsentVerifier | None = None):
        self._consent_verifier = consent_verifier

    def _verify_consent(self, evidence_id: str | None, scope: str) -> bool:
        """Treat missing, invalid, revoked, or failing consent verification as denial."""
        if not evidence_id or not self._consent_verifier:
            return False
        try:
            return self._consent_verifier(evidence_id, scope) is True
        except Exception:
            return False

    def list_all_laws(self, jurisdiction_filter: str | None = None) -> list[dict[str, Any]]:
        rules=self.RULES
        if jurisdiction_filter and jurisdiction_filter.lower() not in {"all","*"}:
            key=jurisdiction_filter.casefold()
            rules=tuple(r for r in rules if key in r.jurisdiction.casefold())
        return [asdict(r) for r in rules]

    def audit_monetization_plan(self, business_model: str, *, jurisdiction: str="US",
        uses_voice_or_face_cloning: bool=False, consent_evidence_id: str|None=None,
        creates_or_distributes_synthetic_intimate_content: bool=False, uses_synthetic_reviews: bool=False,
        outbound_ai_voice_calls: bool=False, outbound_ai_telemarketing: bool=False,
        call_consent_evidence_id: str|None=None, telemarketing_consent_evidence_id: str|None=None,
        targets_wisconsin_real_estate_ads: bool=False, alters_property_representation: bool=False,
        creates_misleading_property_impression: bool=False, targets_hiring_or_credit: bool=False,
        targets_eu_users: bool=False, targets_texas_users: bool=False, uses_high_impact_or_sensitive_decisioning: bool=False,
        is_covered_user_content_platform: bool=False, today: date|None=None) -> dict[str, Any]:
        if not isinstance(business_model,str) or len(business_model.strip())<3:
            raise ValueError("business_model must contain at least 3 non-whitespace characters")
        req=AuditRequest(business_model=business_model.strip(),jurisdiction=jurisdiction,
          uses_voice_or_face_cloning=uses_voice_or_face_cloning,consent_evidence_id=consent_evidence_id,
          creates_or_distributes_synthetic_intimate_content=creates_or_distributes_synthetic_intimate_content,
          uses_synthetic_reviews=uses_synthetic_reviews,outbound_ai_voice_calls=outbound_ai_voice_calls,
          outbound_ai_telemarketing=outbound_ai_telemarketing,call_consent_evidence_id=call_consent_evidence_id,
          telemarketing_consent_evidence_id=telemarketing_consent_evidence_id,
          targets_wisconsin_real_estate_ads=targets_wisconsin_real_estate_ads,
          alters_property_representation=alters_property_representation,
          creates_misleading_property_impression=creates_misleading_property_impression,
          targets_hiring_or_credit=targets_hiring_or_credit,targets_eu_users=targets_eu_users,targets_texas_users=targets_texas_users,
          uses_high_impact_or_sensitive_decisioning=uses_high_impact_or_sensitive_decisioning,
          is_covered_user_content_platform=is_covered_user_content_platform,
          today=today or datetime.now(timezone.utc).date())
        blockers = []
        conditions = []
        reviews = []
        if req.uses_voice_or_face_cloning:
            verified=self._verify_consent(req.consent_evidence_id,"identity_clone")
            if not verified:
                blockers.append({"law_or_policy":"DreamCo identity-consent policy / applicable publicity, privacy, and biometric laws",
                  "reason":"No independently verified, scope-bound consent evidence was supplied.",
                  "required_action":"Obtain and verify the identity owner's consent for this specific modality, purpose, and distribution scope."})
        if req.creates_or_distributes_synthetic_intimate_content:
            blockers.append({"law_or_policy":"Wis. Stat. § 942.09; TAKE IT DOWN Act; applicable state and EU laws",
              "reason":"Synthetic intimate content is a prohibited high-risk product use unless qualified legal review establishes a narrow lawful basis; this gate does not authorize it.",
              "required_action":"Do not generate or distribute. Route reports/removal requests to the safety and takedown process."})
        if req.uses_synthetic_reviews:
            blockers.append({"law_or_policy":"FTC Act § 5; 16 C.F.R. Part 465",
              "reason":"Fake or false consumer reviews/testimonials presented as genuine are prohibited.",
              "required_action":"Remove fabricated reviews; use authentic feedback with required disclosures."})
        call_consent_verified=self._verify_consent(req.call_consent_evidence_id,"tcpa_prior_express")
        if req.outbound_ai_voice_calls and not call_consent_verified:
            blockers.append({"law_or_policy":"TCPA, 47 U.S.C. § 227; FCC 24-17",
              "reason":"No prior express consent or documented applicable exemption was established for the AI-voice call.",
              "required_action":"Verify recipient-specific prior express consent and applicable calling-rule requirements before dialing."})
        telemarketing_consent_verified=self._verify_consent(req.telemarketing_consent_evidence_id,"tcpa_prior_express_written_telemarketing")
        if req.outbound_ai_telemarketing and not telemarketing_consent_verified:
            blockers.append({"law_or_policy":"TCPA/FCC telemarketing rules",
              "reason":"Required prior express written consent for covered telemarketing has not been established.",
              "required_action":"Collect and retain compliant written consent before covered telemarketing calls."})
        if req.targets_wisconsin_real_estate_ads and req.alters_property_representation and req.creates_misleading_property_impression:
            if req.today>=date(2027,1,1):
                requirement="Include the required disclosure in Wisconsin licensee advertising altered by technology to create a false or misleading impression of the property."
            else:
                requirement="Prepare the required disclosure workflow before its 2027-01-01 effective date; existing false/deceptive/misleading advertising restrictions apply now."
            conditions.append({"law":"2025 Wis. Act 69; Wis. Stat. § 452.136(1m)","requirement":requirement})
        if req.targets_texas_users:
            reviews.append({"topic":"Texas Responsible Artificial Intelligence Governance Act",
              "reason":"Texas H.B. 149 is effective 2026-01-01, but the applicable provisions, actors, exceptions, and covered uses require a use-specific determination.",
              "required_action":"Complete a Texas TRAIGA applicability review against the deployed system and use case before launch."})
        if req.targets_hiring_or_credit or req.uses_high_impact_or_sensitive_decisioning:
            reviews.append({"topic":"Employment, credit, housing, insurance, and other consequential decisions",
              "reason":"Applicable federal, state, local, sectoral, and anti-discrimination requirements vary by decision type and jurisdiction.",
              "required_action":"Require jurisdiction-specific legal review, impact/bias testing where required, notice, explanation, human review/appeal, and data-protection assessment before launch."})
        if req.targets_eu_users:
            conditions.append({"law":"Regulation (EU) 2024/1689 (EU AI Act)",
              "requirement":"Complete provider/deployer role, territorial-scope, risk-classification, Article 50 transparency, and applicable GPAI obligations assessment; implement only obligations applicable to this system and transition date."})
        if req.is_covered_user_content_platform:
            conditions.append({"law":"TAKE IT DOWN Act",
              "requirement":"Confirm covered-platform status and implement accessible valid-notice intake, identity/authority verification, 48-hour removal SLA, known-identical-copy handling, audit trail, and appeal/error controls."})
        verdict=Verdict.BLOCKED if blockers else Verdict.REVIEW_REQUIRED if reviews else Verdict.CONDITIONAL_APPROVAL if conditions else Verdict.APPROVED
        canonical={"request":asdict(req),"verdict":verdict.value,"blockers":blockers,"mandatory_conditions":conditions,"review_items":reviews}
        canonical["request"]["today"]=req.today.isoformat() if req.today else None
        digest=hashlib.sha256(json.dumps(canonical,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        return {"audit_id":f"law-audit-{digest[:20]}","timestamp":datetime.now(timezone.utc).isoformat(),
          "business_model":req.business_model,"verdict":verdict.value,"blockers":blockers,
          "mandatory_conditions":conditions,"review_items":reviews,"rules_considered":[r.law_id for r in self.RULES],
          "legal_monetization_playbooks":list(self.LEGAL_MONETIZATION_PLAYBOOKS),
          "disclaimer":"Automated software policy screening only; not legal advice, legal representation, or a guarantee of compliance. Obtain qualified counsel for launch decisions."}
