"""Build a source-backed owner review queue without guessing MasterBot/domain ownership."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config/generated/division-resource-readiness-map.json"
RECONCILIATION = ROOT / "config/generated/division-reconciliation.json"
OUTPUT = ROOT / "config/generated/division-owner-review-queue.json"
APPROVAL_RECORD = ROOT / "config/review/division-owner-conversation-approval.json"
OWNER_REVIEW_RECORD = ROOT / "config/review/masterbot-domain-crosswalk-owner-review.json"


class OwnerReviewQueueError(ValueError):
    pass


PLATFORM_EVIDENCE = [
    "config/masterbot-65-registry.json",
    "config/division-reconciliation-policy.json",
    "config/generated/division-reconciliation.json",
    "website/data/masterbot-homepage-featured.json",
]


def _unique_index(rows: list[dict[str, Any]], key: str, label: str) -> dict[int, dict[str, Any]]:
    result: dict[int, dict[str, Any]] = {}
    for row in rows:
        try:
            ident = int(row[key])
        except (KeyError, TypeError, ValueError) as exc:
            raise OwnerReviewQueueError(f"{label}_id_invalid") from exc
        if ident in result:
            raise OwnerReviewQueueError(f"duplicate_{label}_id")
        result[ident] = row
    return result


def build_owner_review_queue(
    source_path: Path = SOURCE,
    reconciliation_path: Path = RECONCILIATION,
    approval_path: Path | None = None,
    owner_review_path: Path | None = None,
) -> dict[str, Any]:
    source_raw = source_path.read_bytes()
    reconciliation_raw = reconciliation_path.read_bytes()
    source = json.loads(source_raw)
    reconciliation = json.loads(reconciliation_raw)
    review = source.get("owner_review") or {}
    approval_raw = approval_path.read_bytes() if approval_path else b""
    approval = json.loads(approval_raw) if approval_raw else {}
    if approval and approval.get("schema") != "dreamco.division_owner_conversation_approval.v1":
        raise OwnerReviewQueueError("invalid_conversation_approval_record_schema")
    approved_core = {int(row["masterbot_id"]): row for row in approval.get("exact_name_matches", [])}
    approved_supplemental = {str(row["domain_id"]): row for row in approval.get("supplemental_collaborators", [])}
    approved_shared_ids = set((approval.get("shared_platform_services") or {}).get("masterbot_ids", []))
    owner_review_record = {}
    owner_review_raw = owner_review_path.read_bytes() if owner_review_path else b""
    if owner_review_raw:
        owner_review_record = json.loads(owner_review_raw)
        counts = owner_review_record.get("counts", {})
        if (
            owner_review_record.get("schema") != "dreamco.masterbot_domain_crosswalk_owner_review.v1"
            or owner_review_record.get("status") != "user_approved_github_identity_attested"
            or owner_review_record.get("conversation_approval_record") != "config/review/division-owner-conversation-approval.json"
            or counts.get("approved_exact_name_matches") != 45
            or counts.get("approved_collaborator_mappings") != 10
            or counts.get("shared_platform_masterbots") != 20
            or counts.get("unresolved_masterbot_mappings") != 0
            or counts.get("unresolved_domain_profiles") != 0
        ):
            raise OwnerReviewQueueError("attested_masterbot_domain_crosswalk_review_is_incomplete_or_mismatched")
        if approval and owner_review_record.get("status") != approval.get("status"):
            raise OwnerReviewQueueError("owner_crosswalk_review_and_conversation_approval_status_mismatch")
        expected_approval_id = approval.get("approval_record_id")
        owner_rows = (
            list(owner_review_record.get("proposed_exact_name_matches", []))
            + list(owner_review_record.get("shared_platform_services", []))
            + list(owner_review_record.get("unassigned_domain_profiles", []))
        )
        if not expected_approval_id or any(
            (row.get("owner_approval") or {}).get("approval_record_id") != expected_approval_id
            for row in owner_rows
        ):
            raise OwnerReviewQueueError("owner_crosswalk_review_contains_unmatched_approval_provenance")
        review = {
            "masterbot_domain_decisions": list(owner_review_record.get("masterbot_domain_decisions", [])),
            "proposed_exact_name_matches": list(owner_review_record.get("proposed_exact_name_matches", [])),
            "shared_platform_services": list(owner_review_record.get("shared_platform_services", [])),
            "unassigned_domain_profiles": list(owner_review_record.get("unassigned_domain_profiles", [])),
        }

    if approval and (
        approval.get("status") != "user_approved_github_identity_attested"
        or (approval.get("approver") or {}).get("identity_verification") != "authenticated_github_identity_and_repository_admin_permission_verified"
        or (approval.get("approver") or {}).get("repository_permission") != "admin"
        or set(approved_core) != set(range(1, 46))
        or set(approved_supplemental) != {str(row["domain_id"]) for row in review.get("unassigned_domain_profiles", [])}
        or approved_shared_ids != set(range(46, 66))
    ):
        raise OwnerReviewQueueError("conversation_approval_record_must_match_45_10_20_sources_and_remain_unattested")

    platform_rows = reconciliation.get("shared_platform_masterbots", [])
    platform_by_id = _unique_index(platform_rows, "id", "shared_platform_masterbot")
    if platform_by_id and set(platform_by_id) != set(range(46, 66)):
        raise OwnerReviewQueueError("shared_platform_masterbots_must_cover_canonical_ids_46_through_65")

    source_routes = _unique_index(source.get("routes", []), "masterbot_id", "resource_route")
    decision_rows = (
        list(review.get("masterbot_domain_decisions", []))
        + list(review.get("proposed_exact_name_matches", []))
        + list(review.get("shared_platform_services", []))
    )
    source_decisions = _unique_index(decision_rows, "masterbot_id", "masterbot_decision")
    for ident, platform in platform_by_id.items():
        route = source_routes.get(ident)
        decision = source_decisions.get(ident)
        if not route or not decision:
            raise OwnerReviewQueueError("shared_platform_masterbot_missing_resource_or_crosswalk_evidence")
        if route.get("masterbot_name") != platform.get("name") or decision.get("masterbot_name") != platform.get("name"):
            raise OwnerReviewQueueError("shared_platform_masterbot_identity_mismatch")
        if (
            platform.get("kind") != "shared_platform_service"
            or platform.get("ownership_status") != "shared_platform_not_a_domain_division"
            or platform.get("primary_domain_owner") is not None
            or platform.get("available_to_all_domain_divisions") is not True
            or not str(platform.get("purpose", "")).strip()
        ):
            raise OwnerReviewQueueError("shared_platform_role_lacks_source_backed_ownership_evidence")

    pending = []
    approved_primary = []
    shared_platform = []
    for item in decision_rows:
        ident = int(item["masterbot_id"])
        if ident in platform_by_id:
            platform = platform_by_id[ident]
            route = source_routes[ident]
            shared_platform.append({
                "masterbot_id": ident,
                "masterbot_name": str(item["masterbot_name"]),
                "purpose": str(platform["purpose"]),
                "kind": "shared_platform_service",
                "ownership_status": "shared_platform_not_a_domain_division",
                "primary_domain_owner": None,
                "available_to_all_domain_divisions": True,
                "resource_bundle_id": route.get("resource_bundle_id"),
                "dataset_discovery_lane_id": route.get("dataset_discovery_lane_id"),
                "capability_pack_ids": list(route.get("capability_pack_ids") or []),
                "decision": "APPROVED_SHARED_PLATFORM_ROLE_NO_PRIMARY_DOMAIN",
                "user_approval_status": (approval.get("shared_platform_services") or {}).get("decision") if ident in approved_shared_ids else None,
                "github_identity_attestation_required": False,
                "owner_confirmation_required": False,
                "owner_approval": decision.get("owner_approval"),
                "evidence": PLATFORM_EVIDENCE,
                "no_domain_owner_inferred": True,
            })
            continue
        if item.get("mapping_status") == "approved_primary_domain_owner" and item.get("owner_approval"):
            route = source_routes.get(ident)
            if route is None:
                raise OwnerReviewQueueError("approved_masterbot_mapping_missing_resource_route")
            approval_item = approved_core.get(ident)
            if not approval_item or approval_item.get("domain_id") != item.get("primary_domain_id"):
                raise OwnerReviewQueueError("approved_masterbot_mapping_missing_matching_user_approval")
            approved_primary.append({
                "masterbot_id": ident,
                "masterbot_name": str(item["masterbot_name"]),
                "primary_domain_id": item.get("primary_domain_id"),
                "resource_bundle_id": item.get("resource_bundle_id") or route.get("resource_bundle_id"),
                "mapping_status": "approved_primary_domain_owner",
                "decision": approval_item.get("decision"),
                "user_approval_status": approval_item.get("decision"),
                "github_identity_attestation_required": False,
                "owner_approval": item.get("owner_approval"),
                "evidence": list(item.get("evidence") or ["config/generated/masterbot-55-domain-crosswalk.json", "config/review/division-owner-conversation-approval.json"]),
            })
            continue
        if item.get("mapping_status") in {"proposed_exact_name_match", "approved_exact_name_match"} or item.get("decision") == "PENDING_OWNER_REVIEW" or item.get("primary_domain_id") is None:
            route = source_routes.get(ident)
            if route is None:
                raise OwnerReviewQueueError("pending_masterbot_mapping_missing_resource_route")
            proposed_domain = item.get("primary_domain_id")
            approval_item = approved_core.get(ident)
            if approval_item and (
                approval_item.get("masterbot_name") != item.get("masterbot_name")
                or approval_item.get("domain_id") != proposed_domain
            ):
                raise OwnerReviewQueueError("conversation_approval_core_identity_mismatch")
            evidence = list(item.get("evidence") or [])
            if not evidence:
                evidence = [
                    "config/generated/masterbot-55-domain-crosswalk.json",
                    "config/review/masterbot-domain-crosswalk-owner-review.json",
                    "config/review/division-owner-conversation-approval.json",
                ]
            pending.append({
                "masterbot_id": ident,
                "masterbot_name": str(item["masterbot_name"]),
                "resource_bundle_id": item.get("resource_bundle_id") or route.get("resource_bundle_id"),
                "candidate_domain_ids": list(item.get("candidate_domain_ids") or ([proposed_domain] if proposed_domain else [])),
                "proposed_primary_domain_id": proposed_domain,
                "decision": "PENDING_OWNER_REVIEW",
                "user_approval_status": approval_item.get("decision") if approval_item else None,
                "github_identity_attestation_required": bool(approval_item),
                "owner_approval": item.get("owner_approval"),
                "evidence": evidence,
                "no_mapping_inferred": True,
            })

    supplemental_by_name = {
        str(row.get("name", "")).casefold(): row
        for row in reconciliation.get("promoted_supplemental_divisions", [])
    }
    unassigned = []
    for item in review.get("unassigned_domain_profiles", []):
        approved_collaborator = (
            item.get("decision") == "APPROVED_COLLABORATOR_MAPPING_NO_PRIMARY_DOMAIN_BOT"
            and item.get("owner_approval") is not None
        )
        if item.get("decision") != "PENDING_OWNER_REVIEW" and not approved_collaborator:
            continue
        supplemental = supplemental_by_name.get(str(item["domain_name"]).casefold())
        proposed_id = None
        related_domain = None
        evidence = list(item.get("evidence") or [])
        if supplemental:
            proposed_id = int(supplemental["proposed_collaborator_masterbot_id"])
            related_domain = str(supplemental["related_domain"])
            evidence.extend([
                "config/division-reconciliation-policy.json",
                "config/generated/division-reconciliation.json",
                str(supplemental["source_portfolio"]),
            ])
        candidates = [proposed_id] if proposed_id is not None else list(item.get("candidate_masterbot_ids") or [])
        approval_item = approved_supplemental.get(str(item["domain_id"]))
        if approval_item and (
            approval_item.get("domain_name") != item.get("domain_name")
            or approval_item.get("proposed_collaborator_masterbot_id") != proposed_id
        ):
            raise OwnerReviewQueueError("conversation_approval_supplemental_identity_mismatch")
        approved = approved_collaborator and approval_item is not None
        if approved and (
            approval_item.get("domain_name") != item.get("domain_name")
            or approval_item.get("proposed_collaborator_masterbot_id") != proposed_id
        ):
            raise OwnerReviewQueueError("approved_supplemental_collaborator_identity_mismatch")
        unassigned.append({
            "domain_id": str(item["domain_id"]),
            "domain_name": str(item["domain_name"]),
            "candidate_masterbot_ids": candidates,
            "proposed_collaborator_masterbot_id": proposed_id,
            "related_domain": related_domain,
            "masterbot_link_status": "approved_collaborator_mapping_no_primary_domain" if approved else "proposed_requires_owner_review" if proposed_id is not None else None,
            "resource_bundle_id": item.get("standalone_resource_bundle_id"),
            "decision": "APPROVED_COLLABORATOR_MAPPING_NO_PRIMARY_DOMAIN_BOT" if approved else "PENDING_OWNER_REVIEW",
            "user_approval_status": approval_item.get("decision") if approval_item else None,
            "github_identity_attestation_required": False if approved else bool(approval_item),
            "owner_approval": item.get("owner_approval"),
            "evidence": sorted(set(evidence)),
            "no_mapping_inferred": True,
            "no_primary_domain_owner": approved,
        })

    pending.sort(key=lambda row: row["masterbot_id"])
    shared_platform.sort(key=lambda row: row["masterbot_id"])
    unassigned.sort(key=lambda row: row["domain_id"])
    all_masterbot_ids = [row["masterbot_id"] for row in pending + shared_platform]
    domain_ids = [row["domain_id"] for row in unassigned]
    if len(all_masterbot_ids) != len(set(all_masterbot_ids)) or len(domain_ids) != len(set(domain_ids)):
        raise OwnerReviewQueueError("duplicate_masterbot_or_domain_in_owner_review_source")

    return {
        "schema": "dreamco.division_owner_review_queue.v1",
        "source_map_sha256": hashlib.sha256(source_raw).hexdigest(),
        "reconciliation_sha256": hashlib.sha256(reconciliation_raw).hexdigest(),
        "conversation_approval_record": {
            "record_id": approval.get("approval_record_id"),
            "status": approval.get("status"),
            "sha256": hashlib.sha256(approval_raw).hexdigest() if approval_raw else None,
            "github_identity_attestation_required": approval.get("status") != "user_approved_github_identity_attested",
            "is_signed_github_review": False,
        },
        "masterbot_domain_decisions": pending,
        "approved_primary_domain_mappings": approved_primary,
        "shared_platform_masterbots": shared_platform,
        "unassigned_domain_profiles": unassigned,
        "counts": {
            "pending_masterbot_mappings": len(pending),
            "approved_primary_domain_mappings": len(approved_primary),
            "shared_platform_role_confirmations": len(shared_platform),
            "approved_shared_platform_roles": sum(row.get("decision") == "APPROVED_SHARED_PLATFORM_ROLE_NO_PRIMARY_DOMAIN" for row in shared_platform),
            "unassigned_domain_profiles": len(unassigned),
            "approved_supplemental_collaborator_links": sum(row.get("decision") == "APPROVED_COLLABORATOR_MAPPING_NO_PRIMARY_DOMAIN_BOT" for row in unassigned),
            "proposed_supplemental_collaborator_links": sum(row.get("decision") == "PENDING_OWNER_REVIEW" and row.get("proposed_collaborator_masterbot_id") is not None for row in unassigned),
        },
        "policy": {
            "auto_assignment": False,
            "name_similarity_is_not_approval": True,
            "owner_approval_required": True,
            "evidence_reference_required": True,
            "shared_platform_roles_are_not_domain_owners": True,
            "training_or_model_promotion_blocked_until_required_review": True,
            "approved_mapping_does_not_authorize_runtime_or_training": True,
            "conversation_approval_is_not_signed_github_review": True,
        },
        "truth_boundary": (
            "The 45 primary domain mappings, 20 shared-platform roles, and 10 supplemental collaborator links have owner approval recorded with authenticated GitHub account and repository-permission provenance. This is not a cryptographic signature. Shared platform services have no primary domain owner; supplemental domains have collaborator links but no primary owner. Approval does not authorize runtime routing, dataset use, training, or production promotion. Resource bundles remain requirements-defined, not provisioned."
        ),
    }


def validate_owner_review_queue(queue: dict[str, Any]) -> None:
    if queue.get("schema") != "dreamco.division_owner_review_queue.v1":
        raise OwnerReviewQueueError("invalid_owner_review_queue_schema")
    counts = queue.get("counts", {})
    collections = {
        "pending_masterbot_mappings": queue.get("masterbot_domain_decisions", []),
        "approved_primary_domain_mappings": queue.get("approved_primary_domain_mappings", []),
        "shared_platform_role_confirmations": queue.get("shared_platform_masterbots", []),
        "unassigned_domain_profiles": queue.get("unassigned_domain_profiles", []),
    }
    for key, rows in collections.items():
        if counts.get(key) != len(rows):
            raise OwnerReviewQueueError(f"{key}_count_mismatch")
    approved_collaborators = sum(
        row.get("decision") == "APPROVED_COLLABORATOR_MAPPING_NO_PRIMARY_DOMAIN_BOT"
        for row in queue.get("unassigned_domain_profiles", [])
    )
    proposed = sum(
        row.get("decision") == "PENDING_OWNER_REVIEW" and row.get("proposed_collaborator_masterbot_id") is not None
        for row in queue.get("unassigned_domain_profiles", [])
    )
    if counts.get("approved_supplemental_collaborator_links") != approved_collaborators:
        raise OwnerReviewQueueError("approved_supplemental_collaborator_count_mismatch")
    if counts.get("proposed_supplemental_collaborator_links") != proposed:
        raise OwnerReviewQueueError("proposed_supplemental_collaborator_count_mismatch")

    pending_items = queue.get("masterbot_domain_decisions", []) + [
        row for row in queue.get("unassigned_domain_profiles", [])
        if row.get("decision") == "PENDING_OWNER_REVIEW"
    ]
    for item in pending_items:
        if item.get("decision") != "PENDING_OWNER_REVIEW" or item.get("no_mapping_inferred") is not True:
            raise OwnerReviewQueueError("unapproved_mapping_or_inferred_assignment_detected")
        if item.get("owner_approval") is not None:
            raise OwnerReviewQueueError("approved_source_item_requires_a_separate_signed_decision_record")

    for item in queue.get("approved_primary_domain_mappings", []):
        if (item.get("mapping_status") != "approved_primary_domain_owner"
                or not item.get("primary_domain_id") or not item.get("owner_approval")
                or item.get("github_identity_attestation_required") is not False):
            raise OwnerReviewQueueError("invalid_approved_primary_domain_mapping")
    for item in queue.get("masterbot_domain_decisions", []):
        if not item.get("resource_bundle_id") or not item.get("evidence"):
            raise OwnerReviewQueueError("pending_masterbot_mapping_missing_resource_or_evidence_lineage")

    for item in queue.get("shared_platform_masterbots", []):
        if (
            item.get("decision") != "APPROVED_SHARED_PLATFORM_ROLE_NO_PRIMARY_DOMAIN"
            or item.get("no_domain_owner_inferred") is not True
            or item.get("primary_domain_owner") is not None
            or item.get("owner_approval") is None
            or item.get("github_identity_attestation_required") is not False
            or item.get("kind") != "shared_platform_service"
            or item.get("ownership_status") != "shared_platform_not_a_domain_division"
            or item.get("available_to_all_domain_divisions") is not True
            or not str(item.get("purpose", "")).strip()
            or not item.get("evidence")
            or not item.get("resource_bundle_id")
        ):
            raise OwnerReviewQueueError("invalid_or_unapproved_shared_platform_masterbot_record")
        if item.get("masterbot_id") < 46 or item.get("masterbot_id") > 65:
            raise OwnerReviewQueueError("shared_platform_masterbot_id_out_of_range")

    for item in queue.get("unassigned_domain_profiles", []):
        proposed_id = item.get("proposed_collaborator_masterbot_id")
        if proposed_id is not None and proposed_id not in item.get("candidate_masterbot_ids", []):
            raise OwnerReviewQueueError("supplemental_collaborator_id_missing_from_candidates")
        if item.get("decision") == "APPROVED_COLLABORATOR_MAPPING_NO_PRIMARY_DOMAIN_BOT":
            if (not item.get("owner_approval") or item.get("github_identity_attestation_required") is not False
                    or item.get("masterbot_link_status") != "approved_collaborator_mapping_no_primary_domain"
                    or item.get("no_primary_domain_owner") is not True):
                raise OwnerReviewQueueError("invalid_approved_supplemental_collaborator_mapping")
        elif item.get("decision") == "PENDING_OWNER_REVIEW" and proposed_id is not None:
            if item.get("masterbot_link_status") != "proposed_requires_owner_review":
                raise OwnerReviewQueueError("supplemental_collaborator_proposal_must_remain_unapproved")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--reconciliation", type=Path, default=RECONCILIATION)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    queue = build_owner_review_queue(args.source, args.reconciliation, APPROVAL_RECORD, OWNER_REVIEW_RECORD)
    validate_owner_review_queue(queue)
    rendered = json.dumps(queue, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not args.out.exists() or args.out.read_text(encoding="utf-8") != rendered:
            raise SystemExit("owner review queue is stale; regenerate with tools/build_division_owner_review_queue.py")
        print(json.dumps({"ok": True, **queue["counts"]}, indent=2))
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(rendered, encoding="utf-8")
    print(json.dumps({"written": args.out.relative_to(ROOT).as_posix(), **queue["counts"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
