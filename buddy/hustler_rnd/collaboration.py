"""Buddy-first task allocation and consent-gated multi-user revenue collaboration."""
from __future__ import annotations
from copy import deepcopy
from hashlib import sha256
import json
from typing import Any, Callable

HUMAN_REQUIRED_REASONS = frozenset({
    "identity_or_ownership_verification", "legal_signature_or_filing",
    "financial_account_authorization", "purchase_or_capital_commitment",
    "physical_inspection_or_delivery", "regulated_professional_judgment",
    "customer_relationship_or_negotiation", "final_publication_or_release_approval",
    "subjective_acceptance_or_brand_approval", "in_person_access_or_consent",
})

def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

def _digest(value: Any) -> str:
    return sha256(_canonical(value)).hexdigest()

def _text(value: Any, field: str, limit: int = 500) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{field} must be a non-empty string of at most {limit} characters")
    return value.strip()

def _basis_points(shares: dict[str, int], participant_ids: set[str]) -> dict[str, int]:
    if not participant_ids or not isinstance(shares, dict) or set(shares) != participant_ids:
        raise ValueError("revenue shares must name every human participant exactly once")
    result = {}
    for participant_id, value in shares.items():
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10_000:
            raise ValueError("each revenue share must be integer basis points from 0 to 10000")
        result[participant_id] = value
    if sum(result.values()) != 10_000:
        raise ValueError("human participant revenue shares must total exactly 10000 basis points")
    return result

def create_collaboration_plan(*, opportunity_id: str, owner_id: str, tasks: list[dict[str, Any]],
                              collaborators: list[dict[str, Any]] | None = None,
                              revenue_share_bps: dict[str, int] | None = None,
                              scope_authorizer: Callable[[str, str], bool] | None = None) -> dict[str, Any]:
    """Assign safe work to Buddy first; reserve only genuinely human tasks for people."""
    opportunity_id = _text(opportunity_id, "opportunity_id", 128)
    owner_id = _text(owner_id, "owner_id", 128)
    if owner_id.casefold() == "buddy":
        raise ValueError("owner_id cannot use the reserved buddy participant ID")
    if not isinstance(tasks, list) or not tasks or len(tasks) > 100:
        raise ValueError("tasks must contain 1 to 100 work items")
    if collaborators is None:
        collaborators = []
    if not isinstance(collaborators, list) or len(collaborators) > 20:
        raise ValueError("collaborators must be a list of at most 20 people")
    people = [{"participant_id": owner_id, "role": "owner", "expertise": [], "data_scopes": []}]
    seen = {owner_id}
    for person in collaborators:
        if not isinstance(person, dict):
            raise ValueError("each collaborator must be an object")
        participant_id = _text(person.get("participant_id"), "collaborator participant_id", 128)
        if participant_id in seen or participant_id.casefold() == "buddy":
            raise ValueError("participant IDs must be unique and cannot use the reserved buddy ID")
        seen.add(participant_id)
        expertise, scopes = person.get("expertise", []), person.get("approved_data_scopes", [])
        if not isinstance(expertise, list) or any(not isinstance(x, str) or not x.strip() for x in expertise):
            raise ValueError("collaborator expertise must be a list of non-empty strings")
        if not isinstance(scopes, list) or any(not isinstance(x, str) or not x.strip() for x in scopes):
            raise ValueError("approved_data_scopes must be a list of non-empty strings")
        normalized_scopes = sorted(set(x.strip() for x in scopes))
        if normalized_scopes and (scope_authorizer is None or any(
            scope_authorizer(participant_id, scope) is not True for scope in normalized_scopes
        )):
            raise PermissionError("collaborator data scopes require trusted host authorization")
        people.append({"participant_id": participant_id, "role": "collaborator",
                       "expertise": sorted(set(x.strip().lower() for x in expertise)),
                       "data_scopes": normalized_scopes})
    shares = _basis_points(revenue_share_bps, seen) if revenue_share_bps is not None else None
    for person in people:
        person["revenue_share_bps"] = shares[person["participant_id"]] if shares is not None else None
    allocated = []
    task_ids = set()
    for index, source in enumerate(tasks):
        if not isinstance(source, dict):
            raise ValueError("each work item must be an object")
        task_id = _text(source.get("task_id", f"task-{index + 1}"), "task_id", 128)
        if task_id in task_ids:
            raise ValueError("task IDs must be unique")
        task_ids.add(task_id)
        title = _text(source.get("title"), "task title", 500)
        automation_safe = source.get("automation_safe", True)
        if not isinstance(automation_safe, bool):
            raise ValueError("automation_safe must be boolean")
        reason = source.get("human_required_reason")
        if reason is not None and (not isinstance(reason, str) or reason not in HUMAN_REQUIRED_REASONS):
            raise ValueError("human_required_reason is not an approved reason")
        required_expertise = source.get("required_expertise")
        if required_expertise is not None:
            required_expertise = _text(required_expertise, "required_expertise", 100).lower()
        scopes = source.get("required_data_scopes", [])
        if not isinstance(scopes, list) or any(not isinstance(x, str) or not x.strip() for x in scopes):
            raise ValueError("required_data_scopes must be a list of non-empty strings")
        normalized_required_scopes = sorted(set(x.strip() for x in scopes))
        assigned_to, actor = "buddy", "buddy"
        assignment_reason = "Buddy handles the work first; human time is not required by the declared task."
        if reason or not automation_safe:
            assigned_to, actor = owner_id, "user"
            assignment_reason = reason or "The task is not safe to automate and needs owner execution."
            if required_expertise:
                matches = [p for p in people[1:] if required_expertise in p["expertise"]
                           and set(normalized_required_scopes).issubset(set(p["data_scopes"]))]
                if matches:
                    assigned_to, actor = matches[0]["participant_id"], "collaborator"
                    assignment_reason = "A collaborator with the required expertise and explicitly approved data scopes is available."
        allocated.append({"task_id": task_id, "title": title, "actor": actor, "assigned_to": assigned_to,
                          "automation_safe": automation_safe, "human_required_reason": reason,
                          "required_expertise": required_expertise, "required_data_scopes": normalized_required_scopes,
                          "assignment_reason": assignment_reason, "status": "planned"})
    assigned_collaborators = {row["assigned_to"] for row in allocated if row["actor"] == "collaborator"}
    unused_collaborators = (seen - {owner_id}) - assigned_collaborators
    if unused_collaborators:
        raise ValueError("collaborators must be assigned at least one task requiring their expertise")
    body = {
        "schema": "dreamco.revenue_collaboration_plan.v1", "opportunity_id": opportunity_id,
        "owner_id": owner_id, "participants": people, "tasks": allocated,
        "revenue_share_status": "AGREEMENT_REQUIRED" if shares is None else "PROPOSED_NOT_ACCEPTED",
        "revenue_share_bps": shares, "data_sharing": "DENY_BY_DEFAULT",
        "payment_execution": False, "external_side_effects": False,
        "status": "DRAFT_AWAITING_HUMAN_AGREEMENT",
        "policy": {"buddy_first": True, "buddy_should_complete_all_safe_preparatory_work": True,
                   "users_are_required_only_for_declared_human_gates": True,
                   "collaborators_are_invited_only_for_missing_expertise": True,
                   "all_participants_must_accept_the_same_plan_digest": True,
                   "no_private_user_data_is_shared_without_explicit_scope_consent": True,
                   "no_automatic_payouts_or_contract_signatures": True},
    }
    body["plan_digest"] = _digest(body)
    return body

def activate_collaboration_plan(plan: dict[str, Any], acceptances: dict[str, Any], *,
                                acceptance_verifier: Callable[[str, str, Any, dict[str, Any]], bool] | None = None) -> dict[str, Any]:
    """Activate only when every human participant accepts the exact same plan digest."""
    if not isinstance(plan, dict) or plan.get("schema") != "dreamco.revenue_collaboration_plan.v1":
        raise ValueError("a valid collaboration plan is required")
    candidate = deepcopy(plan)
    expected = candidate.pop("plan_digest", None)
    if not isinstance(expected, str) or _digest(candidate) != expected:
        raise ValueError("collaboration plan digest mismatch")
    participants = candidate.get("participants")
    if not isinstance(participants, list) or not participants or any(
        not isinstance(row, dict) or not isinstance(row.get("participant_id"), str)
        or not row["participant_id"].strip() or row["participant_id"].casefold() == "buddy"
        for row in participants
    ):
        raise ValueError("collaboration plan participant records are invalid")
    participant_ids = {row["participant_id"] for row in participants}
    owner_id = candidate.get("owner_id")
    if len(participant_ids) != len(participants) or owner_id not in participant_ids:
        raise ValueError("collaboration plan participants must be unique and include the owner")
    if sum(1 for row in participants if row["participant_id"] == owner_id and row.get("role") == "owner") != 1:
        raise ValueError("collaboration plan must contain exactly one owner participant")
    if any(row.get("role") not in {"owner", "collaborator"} for row in participants):
        raise ValueError("collaboration participant role is invalid")
    if candidate.get("data_sharing") != "DENY_BY_DEFAULT" or candidate.get("payment_execution") is not False or candidate.get("external_side_effects") is not False:
        raise ValueError("collaboration plan contains an unauthorized data or payment side effect")
    if candidate.get("status") != "DRAFT_AWAITING_HUMAN_AGREEMENT":
        raise ValueError("only an unactivated draft collaboration plan can be activated")
    if candidate.get("revenue_share_bps") is None:
        raise PermissionError("revenue shares must be agreed before a joint revenue plan can activate")
    shares = _basis_points(candidate.get("revenue_share_bps"), participant_ids)
    if any(row.get("revenue_share_bps") != shares[row["participant_id"]] for row in participants):
        raise ValueError("participant revenue shares do not match the plan allocation")
    if not isinstance(acceptances, dict) or set(acceptances) != participant_ids:
        raise PermissionError("every participant must explicitly accept the plan")
    if acceptance_verifier is None:
        raise PermissionError("trusted participant identity and signature verification is required")
    for participant_id, acceptance in acceptances.items():
        try:
            verified = acceptance_verifier(participant_id, expected, acceptance, candidate) is True
        except Exception:
            verified = False
        if not verified:
            raise PermissionError("participant acceptance verification failed")
    candidate.update(status="ACTIVE_WITHIN_APPROVED_SCOPE", participant_acceptances=sorted(participant_ids),
                     plan_digest=expected, payment_execution=False, external_side_effects=False)
    return candidate

def calculate_net_distribution(*, gross_receipts_cents: int, refunds_cents: int,
                                platform_fees_cents: int, approved_expenses_cents: int,
                                revenue_share_bps: dict[str, int]) -> dict[str, Any]:
    """Calculate a proposed net split; this function never initiates a payment."""
    amounts = {"gross_receipts_cents": gross_receipts_cents, "refunds_cents": refunds_cents,
               "platform_fees_cents": platform_fees_cents, "approved_expenses_cents": approved_expenses_cents}
    for name, value in amounts.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer number of cents")
    if not isinstance(revenue_share_bps, dict):
        raise ValueError("revenue_share_bps must be an object")
    if any(not isinstance(person, str) or person.casefold() == "buddy" for person in revenue_share_bps):
        raise ValueError("Buddy is not a human revenue-share participant")
    shares = _basis_points(revenue_share_bps, set(revenue_share_bps))
    net = gross_receipts_cents - refunds_cents - platform_fees_cents - approved_expenses_cents
    distributable = max(0, net)
    allocations = {person: distributable * bps // 10_000 for person, bps in shares.items()}
    remainder = distributable - sum(allocations.values())
    ranked = sorted(shares, key=lambda person: (-(distributable * shares[person] % 10_000), person))
    for person in ranked[:remainder]:
        allocations[person] += 1
    return {**amounts, "net_before_floor_cents": net, "distributable_cents": distributable,
            "unrecovered_loss_cents": max(0, -net), "allocations_cents": allocations,
            "allocations_sum_cents": sum(allocations.values()), "payment_execution": False,
            "taxes_and_legal_obligations_assessed": False, "status": "PROPOSED_ACCOUNTING_ONLY"}
