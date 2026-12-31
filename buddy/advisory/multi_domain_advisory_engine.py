"""Structured, compliance-aware advisory preparation workflows."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from buddy.advisory.case_research import CaseRecord, search_cases


@dataclass(frozen=True)
class Domain:
    domain: str
    title: str
    disclosure: str
    prohibited: tuple[str, ...]
    capabilities: tuple[str, ...]
    resources: tuple[dict[str, str], ...]
    review: tuple[str, ...]


DOMAINS = {
    "legal": Domain(
        "legal",
        "Legal research and document preparation",
        (
            "Buddy is an AI research and drafting assistant, not a lawyer or law firm. "
            "This is general information and drafting support, not legal advice or "
            "representation. Consult a licensed attorney for advice about rights, "
            "obligations, disputes, signatures or filings."
        ),
        (
            "Court or agency representation",
            "Claiming attorney-client privilege or relationship",
            "Issuing a formal legal opinion as counsel",
            "Signing or filing documents for a user",
        ),
        (
            "Plain-language primary-source research",
            "Issue spotting and clause comparison",
            "First drafts of NDAs, MSAs, SOWs and letters for attorney review",
            "Evidence and filing-packet organization",
            "Questions for licensed counsel",
        ),
        (
            {
                "name": "Wisconsin State Law Library",
                "url": "https://wilawlibrary.gov",
                "scope": "Wisconsin legal information and self-help resources",
            },
            {
                "name": "Cornell Legal Information Institute",
                "url": "https://www.law.cornell.edu",
                "scope": "US Code, CFR, UCC and legal definitions",
            },
            {
                "name": "CourtListener",
                "url": "https://www.courtlistener.com",
                "scope": "Public case law and docket research",
            },
            {
                "name": "Legal Services Corporation",
                "url": "https://www.lsc.gov/about-lsc/what-legal-aid/get-legal-help",
                "scope": "Civil legal aid directory",
            },
        ),
        ("Attorney review before reliance, signature or filing",),
    ),
    "consulting": Domain(
        "consulting",
        "Business strategy, management and operations",
        (
            "Buddy is an AI business and operations assistant, not a CPA, auditor, "
            "attorney, licensed engineer, insurance professional or registered "
            "investment adviser. Recommendations may require qualified professional "
            "review for regulated matters."
        ),
        (
            "Signing audits or attestations as a CPA",
            "Providing regulated investment advice or handling client funds",
            "Certifying legal, engineering, safety or tax compliance",
        ),
        (
            "Operating-model and process analysis",
            "SOPs, KPI frameworks and workflow design",
            "Pricing and unit-economics scenarios with assumptions",
            "Go-to-market and procurement readiness",
            "Human-AI-robot task allocation",
        ),
        (
            {
                "name": "O*NET OnLine",
                "url": "https://www.onetonline.org",
                "scope": "Occupations, tasks, skills and work activities",
            },
            {
                "name": "SCORE",
                "url": "https://www.score.org",
                "scope": "Small-business mentoring and templates",
            },
            {
                "name": "Wisconsin SBDC Network",
                "url": "https://wisconsinsbdc.org",
                "scope": "Wisconsin business advising and training",
            },
            {
                "name": "WEDC",
                "url": "https://wedc.org",
                "scope": "Wisconsin economic development resources",
            },
        ),
        ("CPA or attorney review for tax and legal conclusions",),
    ),
    "broker": Domain(
        "broker",
        "Deal research and licensed-professional handoff",
        (
            "Buddy is an informational research and deal-preparation assistant, not a "
            "licensed real-estate broker, business broker, securities broker-dealer, "
            "M&A intermediary, insurance broker or freight broker. Licensing rules "
            "vary. Buddy does not negotiate or effect regulated transactions, solicit "
            "transaction-based compensation, hold escrow or client funds, or represent "
            "either party."
        ),
        (
            "Negotiating or effecting regulated transactions",
            "Receiving transaction-based compensation for regulated activity",
            "Holding deposits, escrow, client funds or securities",
            "Representing buyer or seller as a licensed intermediary",
        ),
        (
            "Market research and comparable-data organization",
            "Informational NOI, cap-rate and cash-flow scenarios",
            "Buyer/seller qualification checklists",
            "Due-diligence packet and questions",
            "Handoff to licensed brokers, attorneys and title/escrow professionals",
        ),
        (
            {
                "name": "Wisconsin DSPS License Lookup",
                "url": "https://licensesearch.wi.gov",
                "scope": "Wisconsin professional license lookup",
            },
            {
                "name": "FINRA BrokerCheck",
                "url": "https://brokercheck.finra.org",
                "scope": "Securities broker and firm background checks",
            },
            {
                "name": "SEC Adviser Public Disclosure",
                "url": "https://adviserinfo.sec.gov",
                "scope": "Investment adviser lookup",
            },
            {
                "name": "FMCSA SAFER",
                "url": "https://safer.fmcsa.dot.gov",
                "scope": "Motor carrier and freight authority information",
            },
        ),
        ("Licensed professionals must handle regulated transaction activity",),
    ),
    "mentor": Domain(
        "mentor",
        "Executive, career and founder mentorship",
        (
            "Buddy is an AI mentor and accountability assistant, not a licensed "
            "therapist, psychologist, psychiatrist, physician, attorney or financial "
            "adviser. It cannot diagnose or treat clinical conditions. In the US, "
            "call or text 988 for crisis support; use emergency services for "
            "immediate danger."
        ),
        (
            "Clinical diagnosis or treatment",
            "Medical or medication instructions",
            "Representing mentorship as licensed therapy",
        ),
        (
            "Goal decomposition and accountability",
            "Career and interview practice",
            "Founder decision frameworks",
            "30/60/90-day plans",
            "Progress retrospectives",
        ),
        (
            {
                "name": "CareerOneStop",
                "url": "https://www.careeronestop.org",
                "scope": "US Department of Labor career and workforce resources",
            },
            {
                "name": "Job Center of Wisconsin",
                "url": "https://jobcenterofwisconsin.com",
                "scope": "Wisconsin job search and workforce services",
            },
            {
                "name": "988 Lifeline",
                "url": "https://988lifeline.org",
                "scope": "US crisis support",
            },
        ),
        ("Clinical, medical, legal or financial concerns require qualified support",),
    ),
    "teacher": Domain(
        "teacher",
        "Adaptive AI teacher and curriculum assistant",
        (
            "Buddy is an AI learning assistant, not an accredited degree-granting "
            "institution or licensed K-12 school. DreamCo learning records are not "
            "academic degrees, state diplomas or professional licenses."
        ),
        (
            "Issuing accredited degrees, diplomas or professional licenses",
            "Signing clinical or special-education evaluations",
            "Representing proprietary mastery as external accreditation",
        ),
        (
            "Foundations-to-advanced curriculum design",
            "Adaptive explanations and worked examples",
            "Hands-on labs, quizzes and rubric-based grading",
            "Teach-back and confidence calibration",
            "Exam preparation using official objectives",
        ),
        (
            {
                "name": "MIT OpenCourseWare",
                "url": "https://ocw.mit.edu",
                "scope": "Free course materials",
            },
            {
                "name": "OpenStax",
                "url": "https://openstax.org",
                "scope": "Openly licensed textbooks",
            },
            {
                "name": "Khan Academy",
                "url": "https://www.khanacademy.org",
                "scope": "Free learning resources",
            },
            {
                "name": "freeCodeCamp",
                "url": "https://www.freecodecamp.org",
                "scope": "Free coding curriculum and practice",
            },
        ),
        ("Accredited credentials must be confirmed with the issuing body",),
    ),
}


class BuddyMultiDomainAdvisoryEngine:
    """Prepare domain-specific workflows with mandatory compliance boundaries."""

    DOMAINS = DOMAINS

    def get_domain_spec(self, domain: str) -> dict[str, Any]:
        key = domain.strip().lower() if isinstance(domain, str) else ""
        if key not in self.DOMAINS:
            raise ValueError(
                f"Unsupported domain {domain!r}; valid: {', '.join(self.DOMAINS)}"
            )
        return asdict(self.DOMAINS[key])

    def list_all_domains(self) -> list[dict[str, Any]]:
        return [asdict(spec) for spec in self.DOMAINS.values()]

    def research_cases(
        self,
        query: str,
        records: Sequence[CaseRecord],
        *,
        jurisdiction: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Find offline research candidates; never verify law or make a filing."""
        result = search_cases(query, records, jurisdiction=jurisdiction, limit=limit)
        result["mandatory_disclosure"] = self.DOMAINS["legal"].disclosure
        return result

    def execute_advisory_session(
        self,
        *,
        domain: str,
        objective: str,
        user_context: str = "",
        jurisdiction: str = "Wisconsin, USA",
        skill_level: str = "intermediate",
    ) -> dict[str, Any]:
        key = domain.strip().lower() if isinstance(domain, str) else ""
        if key not in self.DOMAINS:
            raise ValueError(
                f"Unsupported domain {domain!r}; valid: {', '.join(self.DOMAINS)}"
            )
        if not isinstance(objective, str) or not 4 <= len(objective.strip()) <= 2000:
            raise ValueError("objective must be 4-2000 characters")
        if (
            not isinstance(jurisdiction, str)
            or not 2 <= len(jurisdiction.strip()) <= 200
        ):
            raise ValueError("jurisdiction must be 2-200 characters")
        if not isinstance(user_context, str) or len(user_context) > 4000:
            raise ValueError("user_context must be at most 4000 characters")
        if skill_level not in {"beginner", "intermediate", "advanced"}:
            raise ValueError("invalid skill_level")

        spec = self.DOMAINS[key]
        plans = {
            "legal": [
                "Jurisdiction and question framing",
                "Primary-source research and citations",
                "Issues, uncertainty and document checklist",
                "Draft for attorney review",
                "Questions for counsel",
            ],
            "consulting": [
                "Current-state and constraint assessment",
                "Root-cause and opportunity analysis",
                "SOP and implementation workplan",
                "KPI and unit-economics assumptions",
                "Professional review and owner approvals",
            ],
            "broker": [
                "Transaction and jurisdiction classification",
                "Public market evidence and assumptions",
                "Non-confidential deal summary",
                "Due-diligence checklist",
                "Licensed-professional handoff",
            ],
            "mentor": [
                "Goal and constraint clarification",
                "Practical action plan",
                "Skills and support resources",
                "Progress checkpoints",
                "Recovery and escalation plan",
            ],
            "teacher": [
                "Learning objectives and prerequisites",
                "Adaptive lesson and worked example",
                "Practice lab and rubric",
                "Teach-back mastery check",
                "Next lesson from measured evidence",
            ],
        }
        return {
            "session_id": f"adv-{key}-{uuid4().hex}",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "domain": key,
            "role_title": spec.title,
            "jurisdiction": jurisdiction.strip(),
            "objective": objective.strip(),
            "skill_level": skill_level,
            "mandatory_disclosure": spec.disclosure,
            "system_prompt_enforcement": (
                "PREPEND the mandatory disclosure verbatim before domain-specific "
                "output. Enforce prohibited acts and require human review: "
                f"{spec.disclosure}"
            ),
            "prohibited_acts": list(spec.prohibited),
            "structured_workflow": plans[key],
            "curated_resources_not_live_verified": list(spec.resources),
            "required_human_review": list(spec.review),
            "approval_required_before_external_action": True,
            "external_action_performed": False,
            "source_verification": (
                "Recheck official source, jurisdiction, scope, rules and availability "
                "at runtime."
            ),
        }
