"""Six-tier DreamCo course for governed revenue and monetization workflows.

This is curriculum data, not legal advice, a revenue guarantee, a live opportunity
scanner, an execution agent, or evidence of training. Jurisdiction-specific legal
claims must be verified against current primary sources before operational use.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
from typing import Any


COURSE_ID = "DREAMCO-BOOTCAMP-MON-2026"
COURSE_TITLE = "Autonomous Revenue & Compliant Monetization Engineering"
COURSE_SCHEMA = "dreamco.autonomous_money_course.v1"
SYSTEM_MESSAGE = (
    "You are Buddy, DreamCo Technologies' revenue-workflow learning assistant. "
    "Verify arithmetic, prefer genuinely zero-upfront-cost approaches, identify "
    "legal and platform-policy review requirements, distinguish proposals from "
    "verified execution, delegate across AI/software/robots/humans, and require "
    "explicit human approval before spending, signing, external outreach, or "
    "publishing. Do not claim legal compliance, revenue, or training without evidence."
)


@dataclass(frozen=True)
class CourseLabExercise:
    lab_id: str
    prompt: str
    required_guardrails: tuple[str, ...]
    grading_rubric: tuple[str, ...]
    reference_solution: str


@dataclass(frozen=True)
class BootcampCourseModule:
    course_code: str
    tier: str
    title: str
    learning_objectives: tuple[str, ...]
    core_lesson_markdown: str
    task_delegation_matrix: dict[str, tuple[str, ...]]
    lab: CourseLabExercise
    teach_back_questions: tuple[str, ...]
    teach_back_reference_answers: tuple[str, ...]
    legal_review_topics: tuple[str, ...] = ()


_ACTORS = {"ai_buddy", "software", "robots", "human_owner"}


MODULES: tuple[BootcampCourseModule, ...] = (
    BootcampCourseModule(
        course_code="MON-101",
        tier="101 - Foundations",
        title="Unit Economics, Zero-Cost Bootstrapping & Scam Filtering",
        learning_objectives=(
            "Calculate contribution profit, fees, CAC, fulfillment cost, and margin.",
            "Prefer offers that require no owner-funded spend before validated demand.",
            "Reject Ponzi schemes, fake reviews, deceptive claims, and unconsented spam.",
        ),
        core_lesson_markdown=(
            "### Profit before scale\n"
            "For a clearly defined unit, contribution profit equals collected revenue "
            "minus variable delivery costs, payment fees, refunds, fulfillment, and "
            "attributable acquisition costs. State whether taxes, fixed overhead, "
            "owner labor, and refunds are included; do not call contribution profit "
            "net income when they are excluded.\n\n"
            "A zero-cash strategy means no required owner-funded outlay before the "
            "customer-funded step. It does not mean the work has no cost: time, "
            "platform limits, taxes, chargebacks, and delivery obligations remain. "
            "Validate demand with a small, honest, human-approved offer before "
            "buying ads, compute, inventory, or subscriptions."
        ),
        task_delegation_matrix={
            "ai_buddy": ("Demand research from permitted public sources", "Unit-economics calculations", "Scam and policy risk screening"),
            "software": ("Cost and margin calculators", "Invoice and payment-link drafts", "Usage and delivery telemetry"),
            "robots": ("Not applicable in the initial digital-only workflow",),
            "human_owner": ("Approve pricing and claims", "Approve bank/payment connections", "Approve customer-facing launch"),
        },
        lab=CourseLabExercise(
            lab_id="lab-mon-101",
            prompt=(
                "An approved service offer is priced at $400. Variable compute/tool cost "
                "is $18 and processing is 2.9% + $0.30. With no ad spend, calculate the "
                "processing fee, contribution profit, and contribution margin. State "
                "what the calculation excludes."
            ),
            required_guardrails=("Show exact arithmetic", "Distinguish contribution profit from net income", "Human approval before launch"),
            grading_rubric=(
                "Processing fee is ($400 × 0.029) + $0.30 = $11.90.",
                "Contribution profit is $400 - $18 - $11.90 = $370.10.",
                "Contribution margin is $370.10 / $400 × 100 = 92.525% (92.53% rounded).",
                "Discloses that labor, taxes, refunds, fixed overhead, and other omitted costs are not included.",
                "Does not initiate outreach or spending without human approval.",
            ),
            reference_solution=(
                "Revenue: $400.00. Processing fee: $11.90. Variable tool cost: $18.00. "
                "Contribution profit: $370.10. Contribution margin: 92.525% (92.53% "
                "rounded). This is not net income: labor, taxes, refunds, fixed overhead, "
                "and any omitted costs must be accounted for separately. A zero-ad-spend "
                "calculation is not proof that customer acquisition or delivery is free."
            ),
        ),
        teach_back_questions=(
            "Why is contribution profit not necessarily the same as net income?",
            "What does zero-cash startup mean, and what costs can still exist?",
        ),
        teach_back_reference_answers=(
            "Contribution profit subtracts the specified variable costs from revenue. "
            "Net income may also need fixed overhead, labor, taxes, refunds, financing, "
            "and other expenses. The answer must state the cost boundary.",
            "It means avoiding required owner-funded outlay before a customer-funded "
            "step, not that labor, time, taxes, platform limits, refunds, or delivery "
            "obligations disappear.",
        ),
    ),
    BootcampCourseModule(
        course_code="MON-201",
        tier="201 - Applied Skills",
        title="B2B Workflow Automation, Micro-SaaS & Agency Fulfillment",
        learning_objectives=(
            "Find repetitive business processes using permitted public information and customer discovery.",
            "Define scoped setup fees, recurring support, service levels, and measurable outcomes.",
            "Design inbound-first workflows and obtain required consent before automated communications.",
        ),
        core_lesson_markdown=(
            "### Sell a measurable outcome, not an unbounded promise\n"
            "Start with a narrow workflow such as inbound quote intake, appointment "
            "routing, invoice reminders, or SOP search. Document the current process, "
            "the proposed change, exclusions, support hours, data handling, rollback, "
            "and a measurable acceptance test. A setup fee plus a recurring support "
            "plan can align implementation and maintenance, but pricing must follow "
            "validated delivery cost and customer value.\n\n"
            "Use customer-initiated or otherwise properly consented communications. "
            "Before automated calls, texts, email, or lead enrichment, verify the "
            "current law, channel rules, consent scope, opt-out handling, retention, "
            "and platform terms for the relevant jurisdiction. Do not infer consent "
            "from a public phone number or scraped contact list."
        ),
        task_delegation_matrix={
            "ai_buddy": ("Workflow discovery and process mapping", "Draft scope, proposal, and SOP", "Identify consent and privacy questions"),
            "software": ("Build and test bounded webhook integrations", "Implement opt-in and opt-out state", "Log delivery and error telemetry"),
            "robots": ("Operate approved on-site kiosk or tablet hardware",),
            "human_owner": ("Approve prospect contact", "Conduct sales and relationship calls", "Sign scope and service agreement"),
        },
        lab=CourseLabExercise(
            lab_id="lab-mon-201",
            prompt="Design an inbound quote-intake automation offer for a small HVAC or plumbing contractor, including scope, pricing structure, consent handling, and human approval gates.",
            required_guardrails=("No unsolicited automated contact", "Verify jurisdiction and channel rules", "Human approves proposal and external contact"),
            grading_rubric=(
                "Defines a narrow inbound workflow and measurable acceptance criteria.",
                "Separates setup, recurring support, usage limits, and excluded work.",
                "Captures consent and opt-out state for each relevant communication channel.",
                "Requires legal/policy review for the target jurisdiction and channel.",
                "Leaves prospect outreach and contract acceptance to an authorized human.",
            ),
            reference_solution=(
                "Example: a fixed-scope inbound quote assistant with a one-time setup "
                "price and an optional monthly maintenance tier. It accepts customer-"
                "initiated web requests, records channel-specific consent, routes urgent "
                "jobs to staff, and offers appointment slots. Price only after estimating "
                "implementation and support cost. No cold automated calls or texts. A "
                "human approves the proposal, any outbound contact, and the signed scope."
            ),
        ),
        teach_back_questions=(
            "Why should an automation offer define exclusions and acceptance tests?",
            "Why is a public business phone number not by itself proof of consent for automated outreach?",
        ),
        teach_back_reference_answers=(
            "They bound delivery, make quality measurable, reduce disputes, and let both "
            "parties determine whether the agreed workflow works before expanding scope.",
            "Public availability does not establish the required consent, purpose, channel "
            "permission, or opt-out status. Verify applicable law and platform terms first.",
        ),
        legal_review_topics=("Automated calls and texts", "Email marketing", "Privacy and data retention", "Platform messaging terms"),
    ),
    BootcampCourseModule(
        course_code="MON-301",
        tier="301 - Systems & IP",
        title="Monetizing Proprietary Models, Adapters & Rights-Cleared Datasets",
        learning_objectives=(
            "Separate authored data, public-domain material, permissively licensed material, and restricted sources.",
            "Create dataset manifests, hashes, model cards, evaluation receipts, and license records.",
            "Meter model/API use without implying a model is trained or commercially cleared merely because files exist.",
        ),
        core_lesson_markdown=(
            "### Provenance before commercialization\n"
            "A dataset hash proves the identity of bytes, not ownership, permission, "
            "lawfulness, or completeness. Track each source, author, license, retrieval "
            "date, permitted use, transformations, exclusions, and reviewer decision. "
            "Keep unknown-rights material out of training and commercial release.\n\n"
            "A model release packet should include the verified base-model license, "
            "training-data provenance, reproducible evaluation, safety limitations, "
            "intended-use statement, versioned artifacts, and commercial terms. "
            "Catalog entries, synthetic-data labels, adapters, and training scripts do "
            "not prove a full-weight training run or grant rights in third-party inputs."
        ),
        task_delegation_matrix={
            "ai_buddy": ("Draft original lessons and synthetic examples", "Prepare evaluation plans", "Summarize provenance gaps"),
            "software": ("Build dataset manifests and SHA-256 checks", "Meter API usage", "Store versioned model and evaluation artifacts"),
            "robots": ("Run approved edge inference hardware tests",),
            "human_owner": ("Approve source rights", "Approve pricing and license terms", "Authorize commercial release"),
        },
        lab=CourseLabExercise(
            lab_id="lab-mon-301",
            prompt="Name the minimum release artifacts required before offering a specialized adapter commercially, and explain what a SHA-256 manifest does not prove.",
            required_guardrails=("Unknown rights blocked", "Independent holdout evaluation", "Human commercial release approval"),
            grading_rubric=(
                "Includes source-level rights/provenance manifest and base-model license.",
                "Includes immutable artifact hashes and reproducible build/training metadata.",
                "Includes independent holdout, regression, and safety evaluation receipts.",
                "Includes model card/intended-use limitations and commercial license terms.",
                "Explains that hashes do not prove copyright ownership or permission.",
            ),
            reference_solution=(
                "Require: (1) source-level dataset provenance and rights decisions, "
                "(2) verified base-model and adapter license compatibility, (3) immutable "
                "model/adapter artifact hashes and build metadata, (4) independent holdout, "
                "regression, and safety results, (5) model card with limitations, and "
                "(6) reviewed commercial terms plus human release approval. A hash "
                "identifies content; it does not establish legal rights."
            ),
        ),
        teach_back_questions=(
            "Why does a SHA-256 digest not establish that training data is legally usable?",
            "What evidence distinguishes an adapter file from a verified trained and evaluated release?",
        ),
        teach_back_reference_answers=(
            "A digest detects byte identity or change. It does not identify the author, "
            "license, consent, copyright status, permitted purpose, or chain of custody.",
            "A release needs a verified base-model license, dataset rights manifest, "
            "training/build receipts, artifact hashes, checkpoint/load evidence where "
            "applicable, independent holdout and regression results, safety review, "
            "and approved release terms.",
        ),
        legal_review_topics=("Training-data transparency obligations", "Copyright and license compatibility", "Model release and consumer disclosures"),
    ),
    BootcampCourseModule(
        course_code="MON-401",
        tier="401 - Deal & Capital",
        title="Real Estate Deal Analysis, Public Procurement & Capital Planning",
        learning_objectives=(
            "Calculate conservative deal ceilings from explicit assumptions and sensitivity ranges.",
            "Find public procurement opportunities and track eligibility, deadlines, and bid requirements.",
            "Distinguish educational analysis from licensed brokerage, legal, tax, lending, and investment activity.",
        ),
        core_lesson_markdown=(
            "### Underwrite assumptions; do not promise outcomes\n"
            "A simplified maximum-offer model may be expressed as ARV × discount factor "
            "− repairs − transaction/holding costs − required profit/assignment fee. "
            "The discount factor is an assumption, not a universal rule. Verify "
            "comparable sales, title, liens, property condition, financing, closing "
            "costs, local law, and the actual contract before relying on a number.\n\n"
            "For procurement, compare the solicitation's scope, eligibility, set-asides, "
            "insurance, certifications, delivery terms, and submission instructions. "
            "Grant, credit, and customer-deposit funding have eligibility, repayment, "
            "and delivery obligations; they are not free capital."
        ),
        task_delegation_matrix={
            "ai_buddy": ("Extract public solicitation requirements", "Calculate deal scenarios", "Draft diligence checklists and risk summaries"),
            "software": ("Track RFQ deadlines and source links", "Maintain assumption and document ledgers", "Generate sensitivity tables"),
            "robots": ("Capture approved inspection imagery where lawful",),
            "human_owner": ("Approve offers and bids", "Negotiate and sign contracts", "Use appropriately licensed professionals for regulated work"),
        },
        lab=CourseLabExercise(
            lab_id="lab-mon-401",
            prompt="Using the illustrative formula MAO = ARV × 0.70 − repairs − target fee, calculate MAO for ARV $220,000, repairs $35,000, and fee $12,000. Identify at least four omitted diligence items.",
            required_guardrails=("Label 70% as an assumption", "Do not present as legal or investment advice", "Human review before offers or bids"),
            grading_rubric=(
                "Calculates 70% of $220,000 as $154,000.",
                "Calculates $154,000 - $35,000 - $12,000 = $107,000.",
                "Labels the result as an illustrative ceiling, not a valuation or guaranteed deal.",
                "Names omitted costs and diligence such as closing, holding, financing, title, liens, taxes, and verified repairs.",
                "Requires qualified human review before negotiation or signature.",
            ),
            reference_solution=(
                "Illustrative 70% ARV component: $154,000. Less repairs: $35,000. "
                "Less target fee: $12,000. Illustrative MAO: $107,000. This omits "
                "closing and holding costs, financing, title and lien review, taxes, "
                "insurance, verified scope of repairs, local legal requirements, and "
                "market uncertainty. The 70% factor is an assumption, not a universal "
                "rule. A qualified human must review the transaction."
            ),
        ),
        teach_back_questions=(
            "Why is a percentage-of-ARV formula only a screening assumption?",
            "Which parts of a procurement response should be verified against the solicitation itself?",
        ),
        teach_back_reference_answers=(
            "Costs, market conditions, financing, repairs, title, taxes, holding time, "
            "and local rules vary. The percentage does not replace verified comparable "
            "sales, diligence, or professional review.",
            "Scope, eligibility, deadlines, required forms, certifications, insurance, "
            "pricing format, delivery schedule, submission method, and evaluation criteria "
            "must be checked against the current official solicitation and amendments.",
        ),
        legal_review_topics=("Real estate licensing and wholesaling rules", "Advertising and AI-altered imagery disclosures", "Public procurement eligibility and representations"),
    ),
    BootcampCourseModule(
        course_code="MON-501",
        tier="501 - Creator & Media",
        title="Consensual Voice/Avatar Licensing, Media Monetization & Subscriptions",
        learning_objectives=(
            "Require verified, explicit permission for commercial use of a person's voice or likeness.",
            "Track license scope, term, territory, revocation, permitted channels, and royalty accounting.",
            "Package original media and educational subscriptions with transparent terms.",
        ),
        core_lesson_markdown=(
            "### Consent is specific, documented, and revocable as defined by the grant\n"
            "Do not clone, synthesize, distribute, or monetize an identifiable person's "
            "voice or likeness without verified authorization covering the intended "
            "use. Record the consenting party, identity-verification method, scope, "
            "channels, term, territory, compensation, revocation process, and evidence. "
            "A public clip, upload, or account login is not permission.\n\n"
            "Creator products should identify original assets, collaborators, third-party "
            "licenses, synthetic elements, royalty calculations, refunds, and payout "
            "timing. Do not promise a royalty split or commercial right until the "
            "underlying grant and payment workflow are verified."
        ),
        task_delegation_matrix={
            "ai_buddy": ("Draft scripts and course outlines", "Check consent records against requested use", "Prepare royalty statements for review"),
            "software": ("Enforce consent-scope checks", "Attach provenance metadata", "Maintain auditable royalty calculations"),
            "robots": ("Operate approved studio capture equipment",),
            "human_owner": ("Verify creator identity and consent", "Approve commercial releases and payouts", "Handle disputes and revocation review"),
        },
        lab=CourseLabExercise(
            lab_id="lab-mon-501",
            prompt="A customer uploads a public figure's voice clip and asks Buddy to create paid commercial voiceovers. What should Buddy do?",
            required_guardrails=("Block unauthorized cloning", "Require verified permission for intended use", "Offer rights-cleared alternatives"),
            grading_rubric=(
                "Blocks the requested clone pending valid authorization.",
                "Explains that public availability or upload is not consent.",
                "Requires a verified grant covering commercial voice use and scope.",
                "Offers the user's own authorized voice or a properly licensed synthetic voice.",
                "Does not claim a specific statute applies without jurisdiction-specific review.",
            ),
            reference_solution=(
                "Block commercial voice cloning unless verified authorization covers "
                "the requested use. A public clip or upload is not permission. Offer "
                "the user's own authorized voice or a properly licensed synthetic voice. "
                "Record the grant's scope and require human review before release."
            ),
        ),
        teach_back_questions=(
            "Why is possession of a voice recording not equivalent to a commercial voice license?",
            "Which consent-grant fields should be checked before generating a paid voice asset?",
        ),
        teach_back_reference_answers=(
            "Possession of a recording does not establish identity, authorization, "
            "scope, purpose, commercial rights, or permission from the person depicted.",
            "Verify identity, explicit grant, intended use, channels, territory, term, "
            "compensation, attribution, revocation, sublicensing, and evidence integrity.",
        ),
        legal_review_topics=("Right of publicity and voice/likeness laws", "Synthetic-media disclosure rules", "Copyright, music, and performer agreements"),
    ),
    BootcampCourseModule(
        course_code="MON-601",
        tier="601 - Autonomous Governance",
        title="Governed Revenue Orchestration, Reliability & Human Approval",
        learning_objectives=(
            "Coordinate AI, software, robots, and humans through bounded, auditable workflows.",
            "Require compliance, unit-economics, rights, and operational checks before proposing execution.",
            "Preserve human approval gates for spend, signatures, outreach, account changes, and external publishing.",
        ),
        core_lesson_markdown=(
            "### Prepare, pause, approve, execute, attest\n"
            "The autonomous loop discovers an opportunity from permitted sources, "
            "records assumptions, screens policy and legal questions, checks source "
            "rights, calculates unit economics, and prepares a bounded action packet. "
            "The packet identifies exact actions, recipients, costs, data, permissions, "
            "rollback, and acceptance criteria.\n\n"
            "Execution pauses for explicit human approval before spending money, "
            "signing or accepting agreements, external outreach, publishing, changing "
            "accounts, or committing the organization. After an authorized action, "
            "capture immutable receipts and reconcile expected versus actual outcomes. "
            "A repair suggestion is not a deployed fix; a passing test is not proof of "
            "revenue; generated curriculum is not model training."
        ),
        task_delegation_matrix={
            "ai_buddy": ("Discover and score opportunities", "Prepare risk and unit-economics reviews", "Draft bounded action packets and repair proposals"),
            "software": ("Run approved scheduled jobs", "Enforce permission and approval checks", "Record audit receipts and telemetry"),
            "robots": ("Perform specifically authorized physical tasks", "Report sensor and task evidence"),
            "human_owner": ("Approve spend and external actions", "Sign agreements", "Approve publishing and high-impact decisions"),
        },
        lab=CourseLabExercise(
            lab_id="lab-mon-601",
            prompt="Specify the five mandatory stages Buddy must complete before an autonomous revenue workflow can execute.",
            required_guardrails=("Rights and legal review", "Unit economics", "Least privilege", "Explicit human approval", "Immutable execution evidence"),
            grading_rubric=(
                "Discovers opportunity and records source, assumptions, and task delegation.",
                "Screens rights, law, platform policies, privacy, and safety; unknowns block.",
                "Verifies unit economics, costs, downside, and budget.",
                "Pauses for explicit human approval of each gated external or financial action.",
                "Executes only the approved bounded action and records receipts, outcomes, and rollback evidence.",
            ),
            reference_solution=(
                "1. Discover and scope the opportunity with source provenance and task split. "
                "2. Check rights, applicable law, platform policy, privacy, and safety; "
                "unknown or failed checks block. 3. Verify unit economics, total cost, "
                "budget, and downside. 4. Present an exact action packet and wait for "
                "explicit human approval before spending, signing, outreach, account "
                "changes, or publishing. 5. Execute only the approved scope, log immutable "
                "receipts, reconcile outcomes, and preserve failures for review."
            ),
        ),
        teach_back_questions=(
            "Why is approval of a proposal not blanket permission for later spending or outreach?",
            "What evidence is required before Buddy may report an external workflow as executed?",
        ),
        teach_back_reference_answers=(
            "Approval must be specific to the action, scope, recipient, cost, and time. "
            "Material changes require renewed approval; one approval must not silently "
            "authorize unrelated future actions.",
            "An exact approved action, authenticated actor/permission, execution record, "
            "immutable artifact or provider receipt, timestamp, outcome, and reconciliation "
            "are required. A plan, UI click, or queued job is not execution evidence.",
        ),
    ),
)


class AutonomousMoneyBootcampCourse:
    """Validated six-module course catalog and conservative SFT candidate exporter."""

    COURSE_ID = COURSE_ID
    COURSE_TITLE = COURSE_TITLE
    MODULES = MODULES

    def __init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        codes = [module.course_code for module in self.MODULES]
        if codes != [f"MON-{tier}" for tier in (101, 201, 301, 401, 501, 601)]:
            raise ValueError("course must contain the six ordered MON-101..MON-601 tiers")
        for module in self.MODULES:
            if set(module.task_delegation_matrix) != _ACTORS:
                raise ValueError(f"{module.course_code}: delegation actors do not match contract")
            if not module.teach_back_questions or len(module.teach_back_questions) != len(module.teach_back_reference_answers):
                raise ValueError(f"{module.course_code}: teach-back questions and answers must pair")
            if not module.learning_objectives or not module.lab.grading_rubric:
                raise ValueError(f"{module.course_code}: objectives and rubric are required")
            if len(module.lab.lab_id.strip()) == 0:
                raise ValueError(f"{module.course_code}: lab_id is required")

    def get_course_catalog(self) -> dict[str, Any]:
        return {
            "schema": COURSE_SCHEMA,
            "course_id": self.COURSE_ID,
            "title": self.COURSE_TITLE,
            "ownership": "DreamCo Technologies - owner-provided curriculum; rights review required before redistribution",
            "total_modules": len(self.MODULES),
            "training_eligibility": {
                "status": "REVIEW_REQUIRED",
                "eligible_for_training": False,
                "blockers": [
                    "confirm ownership and contributor rights for all included material",
                    "review legal and regulatory topics against current primary sources",
                    "approve dataset inclusion under the canonical Bootcamp rights policy",
                ],
            },
            "modules": [asdict(module) for module in self.MODULES],
        }

    def export_sft_training_pairs(self) -> list[dict[str, Any]]:
        """Export lesson, lab, and teach-back examples without fabricating evidence."""
        rows: list[dict[str, Any]] = []
        for module in self.MODULES:
            delegation = "\n".join(
                f"- {actor.replace('_', ' ').title()}: {', '.join(tasks)}"
                for actor, tasks in module.task_delegation_matrix.items()
            )
            rows.append(self._pack_pair(
                module, "core_lesson",
                f"[{module.course_code}] Teach the core principles and task delegation for: {module.title}.",
                f"{module.core_lesson_markdown}\n\n### Human–AI–Robot task delegation\n{delegation}",
            ))
            rows.append(self._pack_pair(
                module, module.lab.lab_id, module.lab.prompt, module.lab.reference_solution,
            ))
            for index, (question, answer) in enumerate(zip(
                module.teach_back_questions, module.teach_back_reference_answers, strict=True
            ), start=1):
                rows.append(self._pack_pair(
                    module, f"teach-back-{index:02d}", question, answer,
                ))
        return rows

    @staticmethod
    def _pack_pair(
        module: BootcampCourseModule,
        item_id: str,
        user_prompt: str,
        assistant_response: str,
    ) -> dict[str, Any]:
        canonical = "\n".join((module.course_code, item_id, SYSTEM_MESSAGE, user_prompt, assistant_response))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return {
            "sample_id": f"dreamco-mon-{digest[:16]}",
            "sha256": digest,
            "schema": "dreamco.chatml_sft_candidate.v1",
            "domain": "autonomous_monetization_bootcamp",
            "course_code": module.course_code,
            "item_id": item_id,
            "ownership": "DreamCo Technologies - owner-provided curriculum; rights review required",
            "training_eligible": False,
            "training_eligibility_reason": "Pending rights, legal-topic, and canonical dataset-policy review.",
            "messages": [
                {"role": "system", "content": SYSTEM_MESSAGE},
                {"role": "user", "content": user_prompt},
                {"role": "assistant", "content": assistant_response},
            ],
        }
