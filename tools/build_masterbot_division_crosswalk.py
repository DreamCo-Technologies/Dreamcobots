#!/usr/bin/env python3
"""Build the owner-aware crosswalk for 65 MasterBots and 55 domain profiles.

Without an approval record, synthetic/test inputs remain conservative proposals.
The real repository build applies only the explicit, identity-attested owner
decisions in config/review/division-owner-conversation-approval.json.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MASTERBOTS = ROOT / "config/masterbot-65-registry.json"
DOMAIN_SOURCE = ROOT / "shared/division-production-contract.ts"
APPROVALS = ROOT / "config/review/division-owner-conversation-approval.json"
OUTPUT = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def load_domain_names(source: str) -> list[str]:
    pattern = re.compile(r"^  ([A-Za-z][A-Za-z0-9]+): \{\n([\s\S]*?)^  \},?$", re.MULTILINE)
    names = []
    for match in pattern.finditer(source):
        body = match.group(2)
        if "purpose:" in body and "focusAreas:" in body:
            names.append(match.group(1))
    if len(names) != 55:
        raise ValueError(f"Expected 55 domain profiles in {DOMAIN_SOURCE}; found {len(names)}")
    if len({normalize(name) for name in names}) != len(names):
        raise ValueError("Domain profile names are not unique after normalization")
    return names


def build_crosswalk(masterbot_doc: dict[str, Any], domain_names: list[str],
                    approvals: dict[str, Any] | None = None) -> dict[str, Any]:
    bots = masterbot_doc.get("divisions", [])
    if masterbot_doc.get("canonical_count") != 65 or len(bots) != 65:
        raise ValueError(f"Expected 65 canonical MasterBots; found {len(bots)}")
    ids = [str(bot.get("id", "")) for bot in bots]
    names = [str(bot.get("name", "")) for bot in bots]
    if any(not value for value in ids + names):
        raise ValueError("MasterBot IDs and names must be non-empty")
    if len(set(ids)) != 65 or len({normalize(name) for name in names}) != 65:
        raise ValueError("MasterBot IDs and normalized names must be unique")

    domain_by_key = {normalize(name): name for name in domain_names}
    bot_by_key = {normalize(name): bot for name, bot in zip(names, bots)}
    approval_ready = bool(
        approvals
        and approvals.get("status") == "user_approved_github_identity_attested"
        and approvals.get("github_attestation", {}).get("approver_github_login")
        and approvals.get("github_attestation", {}).get("repository_permission") == "admin"
    )
    attestation = approvals.get("github_attestation") if approval_ready else None
    supplemental = {
        row["domain_id"]: row
        for row in (approvals or {}).get("supplemental_collaborators", [])
    } if approval_ready else {}
    approved_primary = {
        normalize(row["domain_name"]): row
        for row in (approvals or {}).get("exact_name_matches", [])
    } if approval_ready else {}

    domains = []
    for domain in domain_names:
        key = normalize(domain)
        bot = bot_by_key.get(key)
        if approval_ready and bot and key in approved_primary:
            status = "approved_exact_name_match"
            collaborators = []
            review_required = False
            owner_approval = attestation
        elif approval_ready and key in supplemental:
            proposal = supplemental[key]
            collaborator = next((x for x in bots if int(x["id"]) == int(proposal["proposed_collaborator_masterbot_id"])), None)
            if not collaborator:
                raise ValueError(f"Approved collaborator MasterBot missing for {domain}")
            status = "approved_collaborator_mapping"
            collaborators = [{"masterbot_id": collaborator["id"], "masterbot_name": collaborator["name"]}]
            review_required = False
            owner_approval = attestation
        else:
            status = "proposed_exact_name_match" if bot else "unresolved"
            collaborators = []
            review_required = True
            owner_approval = None
        domains.append({
            "domain_id": key, "domain_name": domain,
            "masterbot_id": bot.get("id") if bot else None,
            "masterbot_name": bot.get("name") if bot else None,
            "mapping_status": status,
            "collaborator_masterbot_ids": [x["masterbot_id"] for x in collaborators],
            "collaborator_masterbot_names": [x["masterbot_name"] for x in collaborators],
            "related_primary_domain": supplemental.get(key, {}).get("related_domain"),
            "evidence": ["shared/division-production-contract.ts"],
            "review_required": review_required,
            "owner_approval": owner_approval,
        })

    masterbot_rows = []
    for bot in bots:
        bot_id = int(bot["id"])
        domain = domain_by_key.get(normalize(str(bot["name"])))
        collaborator_domains = [
            row["domain_id"] for row in (approvals or {}).get("supplemental_collaborators", [])
            if approval_ready and int(row["proposed_collaborator_masterbot_id"]) == bot_id
        ]
        platform = approval_ready and 46 <= bot_id <= 65
        primary_approved = approval_ready and domain is not None and normalize(domain) in approved_primary
        masterbot_rows.append({
            "masterbot_id": bot["id"], "masterbot_name": bot["name"],
            "primary_domain_id": normalize(domain) if domain else None,
            "primary_domain_name": domain,
            "mapping_status": (
                "approved_shared_platform_service" if platform else
                "approved_primary_domain_owner" if primary_approved else
                "proposed_exact_name_match" if domain else "unresolved"
            ),
            "collaborator_domain_ids": collaborator_domains,
            "shared_platform_service": bool(platform),
            "available_to_all_domain_divisions": bool(platform),
            "review_required": not (platform or primary_approved),
            "owner_approval": attestation if (platform or primary_approved) else None,
        })

    if approval_ready:
        unresolved_domains = sum(x["review_required"] for x in domains)
        unresolved_bots = sum(x["review_required"] for x in masterbot_rows)
        counts = {
            "masterbots": len(masterbot_rows), "domain_divisions": len(domains),
            "approved_primary_domain_mappings": sum(x["mapping_status"] == "approved_exact_name_match" for x in domains),
            "approved_collaborator_mappings": sum(x["mapping_status"] == "approved_collaborator_mapping" for x in domains),
            "approved_shared_platform_services": sum(x["mapping_status"] == "approved_shared_platform_service" for x in masterbot_rows),
            "unresolved_domain_divisions": unresolved_domains,
            "unresolved_masterbots": unresolved_bots,
            "domains_without_primary_owner": sum(x["masterbot_id"] is None for x in domains),
        }
        status = "owner_approved_github_identity_attested" if not unresolved_domains and not unresolved_bots else "partially_owner_approved"
        rules = [
            "Forty-five exact-name MasterBot/domain relationships are approved primary mappings.",
            "Ten supplemental domains retain their own identities and approved collaborator links; no new MasterBot IDs are invented.",
            "MasterBots 46-65 are shared-platform services available to all 55 domains and have no primary domain owner.",
            "Each of the first 45 MasterBots has at most one primary domain; collaborator relationships are separate.",
            "Mapping approval does not imply training, runtime integration, evaluation, or production readiness.",
            "Domain division numbers are a separate namespace from MasterBot numeric IDs; the user-authorized biomedical IDs do not reassign MasterBot identities.",
            "DreamHealth domain division 48 and DreamScience domain division 47 retain MasterBot primary mappings 25 and 30; MasterBot IDs 47 and 48 remain DreamBenchmark and DreamKnowledge.",
        ]
    else:
        counts = {
            "masterbots": len(masterbot_rows), "domain_divisions": len(domains),
            "proposed_exact_name_matches": sum(x["masterbot_id"] is not None for x in domains),
            "unresolved_domain_divisions": sum(x["masterbot_id"] is None for x in domains),
            "unresolved_masterbots": sum(x["primary_domain_id"] is None for x in masterbot_rows),
        }
        status = "proposed_requires_owner_review"
        rules = [
            "Exact normalized name equality creates a proposed match only, never automatic ownership approval.",
            "Fuzzy, keyword, and semantic matches are not assigned; they remain unresolved for owner review.",
            "Each MasterBot has at most one primary domain; collaboration links require explicit review.",
            "Do not train, route privileged work, or claim domain mastery from an unapproved proposed mapping.",
        ]

    return {
        "schema": "dreamco.masterbot_domain_crosswalk.v1",
        "status": status,
        "source_refs": [
            "config/masterbot-65-registry.json",
            "shared/division-production-contract.ts",
            "config/review/division-owner-conversation-approval.json",
        ] if approval_ready else ["config/masterbot-65-registry.json", "shared/division-production-contract.ts"],
        "counts": counts, "rules": rules, "domains": domains, "masterbots": masterbot_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    masterbot_doc = json.loads(MASTERBOTS.read_text(encoding="utf-8"))
    domains = load_domain_names(DOMAIN_SOURCE.read_text(encoding="utf-8"))
    approvals = json.loads(APPROVALS.read_text(encoding="utf-8")) if APPROVALS.exists() else None
    rendered = json.dumps(build_crosswalk(masterbot_doc, domains, approvals), indent=2) + "\n"
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != rendered:
            raise SystemExit("MasterBot/domain crosswalk is stale; regenerate and review it")
        print("MasterBot/domain crosswalk is current")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(rendered, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
