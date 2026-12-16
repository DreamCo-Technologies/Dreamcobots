"""Buddy-first task allocation and host-verified multi-user revenue collaboration."""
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
    if not isinstance(shares, dict) or set(shares) != participant_ids:
        raise ValueError("revenue shares must name every human participant exactly once")
    result = {}
    for participant_id, value in shares.items():
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10_000:
            raise ValueError("each revenue share must be integer basis points from 0 to 10000")
        result[participant_id] = value
    if sum(result.values()) != 10_000:
        raise ValueError("human participant revenue shares must total exactly 10000 basis points")
    return result


def create_collaboration_plan(
    *,
    opportunity_id: str,
    owner_id: str,
    tasks: list[dict[str, Any]],
    collaborators: list[dict[str, Any]] | None = None,
    revenue_share_bps: dict[str, int] | None = None,
    participant_verifier: Callable[[dict[str, Any]], bool] | None = None,
    scope_verifier: Callable[[str, str], bool] | None = None,
) -> dict[str, Any]:
    """Assign safe work to Buddy first; collaborators need trusted identity/expertise checks."""
    opportunity_id = _text(opportunity_id, "opportunity_id", 128)
    owner_id = _text(owner_id, "owner_id", 128)
    if not isinstance(tasks, list) or not tasks or len(tasks) > 100:
        raise ValueError("tasks must contain 1 to 100 work items")
    collaborators = collaborators or []
    if not isinstance(collaborators, list) or len(collaborators) > 20:
        raise ValueError("collaborators must be a list of at most 20 people")

    people = [{"participant_id": owner_id, "role": "owner", "expertise": [],
               "data_scopes": [], "host_identity_verified": True}]
    seen = {owner_id}
    for person in collaborators:
        if not isinstance(person, dict):
            raise ValueError("each collaborator must be an object")
        participant_id = _text(person.get("participant_id"), "collaborator participant_id", 128)
        if participant_id in seen or participant_id == "buddy":
            raise ValueError("participant IDs must be unique and cannot use the reserved buddy ID")
        seen.add(participant_id)
        expertise = person.get("expertise", [])
        requested_scopes = person.get("requested_data_scopes", [])
        if not isinstance(expertise, list) or any(not isinstance(x, str) or not x.strip() for x in expertise):
            raise ValueError("collaborator expertise must be a list of non-empty strings")
        if not isinstance(requested_scopes, list) or any(not isinstance(x, str) or not x.strip() for x in requested_scopes):
            raise ValueError("requested_data_scopes must be a list of non-empty strings")
        identity_verified = False
        if callable(participant_verifier):
            try:
                identity_verified = participant_verifier(person) is True
            except Exception:
                identity_verified = False
        approved_scopes = []
        if identity_verified and callable(scope_verifier):
            for scope in sorted(set(requested_scopes)):
                try:
                    if scope_verifier(participant_id, scope) is True:
                        approved_scopes.append(scope)
                except Exception:
                    continue
        people.append({
            "participant_id": participant_id, "role": "collaborator",
            "expertise": sorted(set(x.strip().lower() for x in expertise)),
            "data_scopes": approved_scopes,
            "host_identity_verified": identity_verified,
        })

    shares = _basis_points(revenue_share_bps, seen) if revenue_share_bps is not None else None
    for person in people:
        person["revenue_share_bps"] = shares[person["participant_id"]] if shares is not None else None

    allocated = []
    for index, source in enumerate(tasks):
        if not isinstance(source, dict):
            raise ValueError("each work item must be an object")
        task_id = _text(source.get("task_id", f"task-{index + 1}"), "task_id", 128)
        title = _text(source.get("title"), "task title", 500)
        automation_safe = source.get("automation_safe", True)
        if not isinstance(automation_safe, bool):
            raise ValueError("automation_safe must be boolean")
        reason = source.get("human_required_reason")
        if reason is not None and reason not in HUMAN_REQUIRED_REASONS:
            raise ValueError("human_required_reason is not an approved reason")
        required_expertise = source.get("required_expertise")
        if required_expertise is not None:
            required_expertise = _text(required_expertise, "required_expertise", 100).lower()
        scopes = source.get("required_data_scopes", [])
        if not isinstance(scopes, list) or any(not isinstance(x, str) or not x.strip() for x in scopes):
            raise ValueError("required_data_scopes must be a list of non-empty strings")

        assigned_to, actor = "buddy", "buddy"
        assignment_reason = "Buddy handles the work first; human time is not required by the declared task."
        if reason or not automation_safe:
            assigned_to, actor = owner_id, "user"
            assignment_reason = reason or "The task is not safe to automate and needs owner execution."
            if required_expertise:
                matches = [
                    p for p in people[1:]
                    if p["host_identity_verified"]
                    and required_expertise in p["expertise"]
                    and set(scopes).issubset(set(p["data_scopes"]))
                ]
                if matches:
                    assigned_to, actor = matches[0]["participant_id"], "collaborator"
                    assignment_reason = "Host-verified collaborator expertise and explicit data scopes match this task."
        allocated.append({
            "task_id": task_id, "title": title, "actor": actor, "assigned_to": assigned_to,
            "automation_safe": automation_safe, "human_required_reason": reason,
            "required_expertise": required_expertise, "required_data_scopes": sorted(set(scopes)),
            "assignment_reason": assignment_reason, "status": "planned",
        })

    body = {
        "schema": "dreamco.revenue_collaboration_plan.v1",
        "opportunity_id": opportunity_id, "owner_id": owner_id, "participants": people,
        "tasks": allocated,
        "revenue_share_status": "AGREEMENT_REQUIRED" if shares is None else "PROPOSED_NOT_ACCEPTED",
        "revenue_share_bps": shares, "data_sharing": "DENY_BY_DEFAULT",
        "payment_execution": False, "external_side_effects": False,
        "status": "DRAFT_AWAITING_HUMAN_AGREEMENT",
        "policy": {
            "buddy_first": True,
            "buddy_should_complete_all_safe_preparatory_work": True,
            "users_are_required_only_for_declared_human_gates": True,
            "collaborators_require_host_verified_identity_and_expertise": True,
            "data_scopes_require_host_verified_explicit_consent": True,
            "all_participants_must_accept_the_same_plan_digest": True,
            "written_agreement_requires_host_verification": True,
            "no_private_user_data_is_shared_without_explicit_scope_consent": True,
            "no_automatic_payouts_or_contract_signatures": True,
        },
    }
    body["plan_digest"] = _digest(body)
    return body


def activate_collaboration_plan(
    plan: dict[str, Any],
    acceptances: list[dict[str, Any]],
    *,
    consent_verifier: Callable[[dict[str, Any], str, str], bool] | None = None,
    agreement_reference: str = "",
    agreement_verifier: Callable[[str, str, list[str]], bool] | None = None,
) -> dict[str, Any]:
    """Activate only with host-verified signatures and a verified written agreement reference."""
    if not isinstance(plan, dict) or plan.get("schema") != "dreamco.revenue_collaboration_plan.v1":
        raise ValueError("a valid collaboration plan is required")
    candidate = deepcopy(plan)
    expected = candidate.pop("plan_digest", None)
    if not isinstance(expected, str) or _digest(candidate) != expected:
        raise ValueError("collaboration plan digest mismatch")
    participant_ids = {row["participant_id"] for row in candidate["participants"]}
    if any(row["role"] == "collaborator" and row.get("host_identity_verified") is not True for row in candidate["participants"]):
        raise PermissionError("every collaborator requires host-verified identity and expertise before activation")
    if not isinstance(acceptances, list) or len(acceptances) != len(participant_ids):
        raise PermissionError("every participant must provide one signed acceptance")
    if not callable(consent_verifier) or not callable(agreement_verifier):
        raise PermissionError("trusted host consent and written-agreement verifiers are required")
    accepted_ids = set()
    for receipt in acceptances:
        if not isinstance(receipt, dict):
            raise PermissionError("participant acceptance receipt is invalid")
        participant_id = receipt.get("participant_id")
        if participant_id not in participant_ids or participant_id in accepted_ids:
            raise PermissionError("participant acceptance is missing, duplicated or unauthorized")
        if receipt.get("plan_digest") != expected:
            raise PermissionError("participant acceptance must match the exact plan digest")
        try:
            verified = consent_verifier(receipt, participant_id, expected) is True
        except Exception:
            verified = False
        if not verified:
            raise PermissionError("trusted participant consent verification failed")
        accepted_ids.add(participant_id)
    if accepted_ids != participant_ids:
        raise PermissionError("every participant must explicitly accept the plan")
    if candidate["revenue_share_bps"] is None:
        raise PermissionError("revenue shares must be agreed before a joint revenue plan can activate")
    if sum(candidate["revenue_share_bps"].values()) != 10_000:
        raise PermissionError("revenue shares must total 100 percent")
    agreement_reference = _text(agreement_reference, "agreement_reference", 300)
    try:
        agreement_verified = agreement_verifier(agreement_reference, expected, sorted(participant_ids)) is True
    except Exception:
        agreement_verified = False
    if not agreement_verified:
        raise PermissionError("trusted written-agreement verification failed")
    candidate.update(
        status="ACTIVE_WITHIN_APPROVED_SCOPE",
        participant_acceptances=sorted(accepted_ids),
        agreement_reference=agreement_reference,
        plan_digest=expected,
        payment_execution=False,
        external_side_effects=False,
    )
    return candidate


def calculate_net_distribution(
    *,
    gross_receipts_cents: int,
    refunds_cents: int,
    platform_fees_cents: int,
    approved_expenses_cents: int,
    revenue_share_bps: dict[str, int],
) -> dict[str, Any]:
    """Calculate a proposed net split; this function never initiates a payment."""
    amounts = {
        "gross_receipts_cents": gross_receipts_cents, "refunds_cents": refunds_cents,
        "platform_fees_cents": platform_fees_cents, "approved_expenses_cents": approved_expenses_cents,
    }
    for name, value in amounts.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer number of cents")
    shares = _basis_points(revenue_share_bps, set(revenue_share_bps))
    net = gross_receipts_cents - refunds_cents - platform_fees_cents - approved_expenses_cents
    distributable = max(0, net)
    allocations = {person: distributable * bps // 10_000 for person, bps in shares.items()}
    remainder = distributable - sum(allocations.values())
    ranked = sorted(shares, key=lambda person: (-(distributable * shares[person] % 10_000), person))
    for person in ranked[:remainder]:
        allocations[person] += 1
    return {
        **amounts, "net_before_floor_cents": net, "distributable_cents": distributable,
        "unrecovered_loss_cents": max(0, -net), "allocations_cents": allocations,
        "allocations_sum_cents": sum(allocations.values()), "payment_execution": False,
        "taxes_and_legal_obligations_assessed": False, "status": "PROPOSED_ACCOUNTING_ONLY",
    }
