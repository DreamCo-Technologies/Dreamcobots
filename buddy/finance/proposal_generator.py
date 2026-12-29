"""Evidence-bound grant, loan and contract proposal draft generation.

Only caller-supplied facts are used. Missing facts block the draft; this module
does not infer eligibility, fabricate evidence or submit applications or bids.
"""

from __future__ import annotations

import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

REQUIRED_FIELDS = {
    "grant": (
        "organization_name",
        "applicant_type",
        "jurisdiction",
        "program_name",
        "project_title",
        "problem_statement",
        "target_population",
        "activities",
        "outcomes",
        "evaluation_method",
        "timeline",
        "requested_amount_usd",
        "budget_items",
        "sustainability",
        "evidence_refs",
    ),
    "sba_loan": (
        "organization_name",
        "applicant_type",
        "jurisdiction",
        "project_title",
        "requested_amount_usd",
        "use_of_funds",
        "repayment_source",
        "monthly_revenue_usd",
        "monthly_net_cash_flow_usd",
        "monthly_debt_service_usd",
        "collateral_description",
        "owner_injection_usd",
        "business_history",
        "evidence_refs",
    ),
    "b2b_sow": (
        "buyer_name",
        "provider_name",
        "jurisdiction",
        "project_title",
        "scope",
        "deliverables",
        "acceptance_criteria",
        "timeline",
        "price_usd",
        "payment_milestones",
        "assumptions",
        "exclusions",
        "change_control",
        "evidence_refs",
    ),
    "govcon_sow": (
        "buyer_name",
        "provider_name",
        "jurisdiction",
        "project_title",
        "solicitation_or_award_id",
        "contract_vehicle",
        "scope",
        "deliverables",
        "acceptance_criteria",
        "timeline",
        "price_usd",
        "payment_milestones",
        "assumptions",
        "exclusions",
        "change_control",
        "evidence_refs",
    ),
}


def _present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict, set)):
        return bool(value)
    return True


def _money(value: Any, field: str) -> Decimal:
    if isinstance(value, bool):
        # ValueError is the documented contract; routes map it to 422.
        raise ValueError(f"{field} must be a non-negative amount")  # noqa: TRY004
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a valid amount") from exc
    if not amount.is_finite() or amount < 0 or amount > Decimal(1000000000000):
        raise ValueError(
            f"{field} must be finite, non-negative and at most 1 trillion USD"
        )
    try:
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(
            f"{field} is outside the supported monetary precision"
        ) from exc


def _signed_money(value: Any, field: str) -> Decimal:
    if isinstance(value, bool):
        # ValueError is the documented contract; routes map it to 422.
        raise ValueError(f"{field} must be a finite monetary amount")  # noqa: TRY004
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a valid amount") from exc
    if not amount.is_finite() or abs(amount) > Decimal(1000000000000):
        raise ValueError(f"{field} must be finite and within +/- 1 trillion USD")
    try:
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(
            f"{field} is outside the supported monetary precision"
        ) from exc


def _currency(value: Decimal) -> str:
    return f"USD {value:,.2f}"


def _format(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return "\n".join(f"- {item}" for item in value)
    if isinstance(value, dict):
        return "\n".join(
            f"- **{key.replace('_', ' ').title()}:** {item}"
            for key, item in value.items()
        )
    return str(value).strip()


def _evidence_refs(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)) or not value:
        raise ValueError("evidence_refs must be a non-empty list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError("evidence_refs entries must be non-empty strings")
    return [item.strip() for item in value]


def _budget_items(items: Any, requested: Decimal) -> list[dict[str, Any]]:
    if not isinstance(items, list) or not items:
        raise ValueError("budget_items must be a non-empty list")
    result = []
    total = Decimal("0.00")
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            # ValueError is the documented contract; routes map it to 422.
            raise ValueError(f"budget_items[{index}] must be an object")  # noqa: TRY004
        for key in ("line_item", "amount_usd", "justification"):
            if not _present(item.get(key)):
                raise ValueError(f"budget_items[{index}].{key} is required")
        amount = _money(item["amount_usd"], f"budget_items[{index}].amount_usd")
        total += amount
        result.append(
            {
                "line_item": str(item["line_item"]).strip(),
                "amount_usd": amount,
                "justification": str(item["justification"]).strip(),
            }
        )
    if total != requested:
        raise ValueError("budget item total must equal requested_amount_usd")
    return result


def _milestones(items: Any, price: Decimal) -> list[dict[str, Any]]:
    if not isinstance(items, list) or not items:
        raise ValueError("payment_milestones must be a non-empty list")
    result = []
    total = Decimal("0.00")
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            # ValueError is the documented contract; routes map it to 422.
            message = f"payment_milestones[{index}] must be an object"
            raise ValueError(message)  # noqa: TRY004
        for key in ("name", "due_condition", "amount_usd"):
            if not _present(item.get(key)):
                raise ValueError(f"payment_milestones[{index}].{key} is required")
        amount = _money(item["amount_usd"], f"payment_milestones[{index}].amount_usd")
        total += amount
        result.append(
            {
                "name": str(item["name"]).strip(),
                "due_condition": str(item["due_condition"]).strip(),
                "amount_usd": amount,
            }
        )
    if total != price:
        raise ValueError("payment milestone total must equal price_usd")
    return result


class BuddyProposalGenerator:
    """Build reviewable proposals from complete, caller-supplied facts."""

    def generate(self, proposal_type: str, facts: dict[str, Any]) -> dict[str, Any]:
        kind = proposal_type.strip().lower() if isinstance(proposal_type, str) else ""
        if kind not in REQUIRED_FIELDS:
            raise ValueError(
                f"Unsupported proposal type {proposal_type!r}; "
                f"valid types: {', '.join(REQUIRED_FIELDS)}"
            )
        if not isinstance(facts, dict):
            # ValueError is the documented contract; routes map it to 422.
            raise ValueError("facts must be an object")  # noqa: TRY004
        missing = [
            field for field in REQUIRED_FIELDS[kind] if not _present(facts.get(field))
        ]
        if missing:
            return {
                "status": "blocked_missing_required_facts",
                "proposal_type": kind,
                "missing_fields": missing,
                "markdown": None,
                "submission_performed": False,
                "evidence_status": "not_evaluated",
            }

        evidence = _evidence_refs(facts["evidence_refs"])
        normalized: dict[str, Any] = {}
        flags = [
            "Verify every factual claim against the supplied evidence.",
            (
                "Confirm current program, solicitation and jurisdiction rules "
                "from official sources."
            ),
            "Obtain qualified legal, financial or procurement review as applicable.",
        ]
        if kind == "grant":
            amount = _money(facts["requested_amount_usd"], "requested_amount_usd")
            if amount <= 0:
                raise ValueError("requested_amount_usd must be greater than zero")
            budget = _budget_items(facts["budget_items"], amount)
            normalized["requested_amount_usd"] = float(amount)
            budget_table = "\n".join(
                [
                    "| Line item | Amount | Justification |",
                    "|---|---:|---|",
                    *[
                        (
                            f"| {row['line_item']} | {_currency(row['amount_usd'])} | "
                            f"{row['justification']} |"
                        )
                        for row in budget
                    ],
                    f"| **Total requested** | **{_currency(amount)}** | Reconciles to requested amount |",
                ]
            )
            sections = [
                (
                    "Applicant and program",
                    {
                        "Organization": facts["organization_name"],
                        "Applicant type": facts["applicant_type"],
                        "Jurisdiction": facts["jurisdiction"],
                        "Program": facts["program_name"],
                    },
                ),
                (
                    "Project overview",
                    {
                        "Project": facts["project_title"],
                        "Problem or community need": facts["problem_statement"],
                        "Target population": facts["target_population"],
                        "Activities": facts["activities"],
                    },
                ),
                (
                    "Outcomes and delivery",
                    {
                        "Outcomes": facts["outcomes"],
                        "Evaluation method": facts["evaluation_method"],
                        "Timeline": facts["timeline"],
                        "Sustainability": facts["sustainability"],
                    },
                ),
            ]
            title = "Grant Proposal Narrative — Draft for Review"
            flags.append(
                "This draft does not establish applicant eligibility "
                "or award likelihood."
            )
        elif kind == "sba_loan":
            amount = _money(facts["requested_amount_usd"], "requested_amount_usd")
            revenue = _money(facts["monthly_revenue_usd"], "monthly_revenue_usd")
            cash_flow = _signed_money(
                facts["monthly_net_cash_flow_usd"],
                "monthly_net_cash_flow_usd",
            )
            debt_service = _money(
                facts["monthly_debt_service_usd"],
                "monthly_debt_service_usd",
            )
            injection = _money(facts["owner_injection_usd"], "owner_injection_usd")
            if amount <= 0:
                raise ValueError("requested_amount_usd must be greater than zero")
            ratio = cash_flow / debt_service if debt_service > 0 else None
            normalized = {
                "requested_amount_usd": float(amount),
                "monthly_revenue_usd": float(revenue),
                "monthly_net_cash_flow_usd": float(cash_flow),
                "monthly_debt_service_usd": float(debt_service),
                "owner_injection_usd": float(injection),
                "illustrative_cash_flow_to_debt_service_ratio": (
                    round(float(ratio), 3) if ratio is not None else None
                ),
            }
            if cash_flow < 0:
                flags.append(
                    "Reported monthly net cash flow is negative; "
                    "debt affordability needs careful review."
                )
            if debt_service == 0:
                flags.append(
                    "No existing debt service was supplied; no coverage "
                    "ratio can be calculated."
                )
            sections = [
                (
                    "Applicant profile",
                    {
                        "Organization": facts["organization_name"],
                        "Applicant type": facts["applicant_type"],
                        "Jurisdiction": facts["jurisdiction"],
                        "Business history": facts["business_history"],
                    },
                ),
                (
                    "Financing request",
                    {
                        "Project": facts["project_title"],
                        "Requested amount": _currency(amount),
                        "Use of funds": facts["use_of_funds"],
                        "Repayment source": facts["repayment_source"],
                        "Owner injection": _currency(injection),
                        "Collateral": facts["collateral_description"],
                    },
                ),
                (
                    "Applicant-supplied cash flow",
                    {
                        "Monthly revenue": _currency(revenue),
                        "Monthly net cash flow": _currency(cash_flow),
                        "Monthly debt service": _currency(debt_service),
                        "Illustrative cash-flow/debt-service ratio": (
                            f"{float(ratio):.3f}"
                            if ratio is not None
                            else "Not calculated"
                        ),
                    },
                ),
            ]
            title = "Business Loan Request Summary — Draft for Lender Review"
            flags.append(
                "This is not an SBA eligibility determination, lender "
                "approval or loan offer."
            )
        else:
            price = _money(facts["price_usd"], "price_usd")
            if price <= 0:
                raise ValueError("price_usd must be greater than zero")
            milestones = _milestones(facts["payment_milestones"], price)
            normalized["price_usd"] = float(price)
            milestone_table = "\n".join(
                [
                    "| Milestone | Due condition | Amount |",
                    "|---|---|---:|",
                    *[
                        (
                            f"| {row['name']} | {row['due_condition']} | "
                            f"{_currency(row['amount_usd'])} |"
                        )
                        for row in milestones
                    ],
                ]
            )
            party_details = {
                "Buyer": facts["buyer_name"],
                "Provider": facts["provider_name"],
                "Jurisdiction": facts["jurisdiction"],
                "Project": facts["project_title"],
            }
            if kind == "govcon_sow":
                party_details["Solicitation or award ID"] = facts[
                    "solicitation_or_award_id"
                ]
                party_details["Contract vehicle"] = facts["contract_vehicle"]
            sections = [
                ("Parties and procurement context", party_details),
                (
                    "Scope and performance",
                    {
                        "Scope": facts["scope"],
                        "Deliverables": facts["deliverables"],
                        "Acceptance criteria": facts["acceptance_criteria"],
                        "Timeline": facts["timeline"],
                    },
                ),
                (
                    "Commercial terms supplied by the parties",
                    {
                        "Price": _currency(price),
                        "Payment milestones": milestone_table,
                        "Assumptions": facts["assumptions"],
                        "Exclusions": facts["exclusions"],
                        "Change control": facts["change_control"],
                    },
                ),
            ]
            title = (
                "Government Contract Statement of Work — Draft"
                if kind == "govcon_sow"
                else "B2B Statement of Work — Draft"
            )
            flags.append(
                "This is a drafting aid, not a procurement award, legal "
                "opinion or brokerage service."
            )

        markdown = [f"# {title}", ""]
        markdown.extend(
            [
                "> Draft generated only from caller-supplied facts. Verify every claim,",
                "> source, program rule and commercial term before use.",
                "",
            ]
        )
        for heading, fields in sections:
            markdown.extend([f"## {heading}", ""])
            for label, value in fields.items():
                markdown.append(f"**{label}:**")
                markdown.append(_format(value))
                markdown.append("")
        if kind == "grant":
            markdown.extend(["## Proposed budget", "", budget_table, ""])
        markdown.extend(["## Evidence references supplied", ""])
        markdown.extend(f"- {item}" for item in evidence)
        markdown.extend(["", "## Review flags", ""])
        markdown.extend(f"- {item}" for item in flags)
        markdown.extend(
            [
                "",
                (
                    "No application, bid, offer, contract, signature or external "
                    "submission has been sent."
                ),
            ]
        )
        canonical = json.dumps(
            {"proposal_type": kind, "facts": facts},
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        )
        proposal_id = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
        return {
            "status": "draft_ready_for_human_review",
            "proposal_id": f"proposal-{proposal_id}",
            "proposal_type": kind,
            "markdown": "\n".join(markdown),
            "normalized_calculations": normalized,
            "evidence_refs": evidence,
            "evidence_status": "caller_supplied_not_independently_verified",
            "review_flags": flags,
            "human_review_required": True,
            "submission_performed": False,
            "training_status": "not_training_evidence",
        }
