"""Thin Buddy entry point for universal assistance and governed opportunity planning.

This adapter deliberately reuses the existing Money Hustle ranking catalog and
Watchtower evidence/approval router. It does not create a second scheduler,
opportunity engine, connector, or execution authority.
"""
from __future__ import annotations

from dataclasses import asdict
from functools import lru_cache
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "config" / "buddy" / "universal-assistance-catalog.json"
HUSTLE_ROUTER_PATH = ROOT / "stages" / "09_watchtower" / "hustle_router.py"


@lru_cache(maxsize=1)
def _catalog() -> dict[str, Any]:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if data.get("schema_version") != "1.0.0":
        raise ValueError("unsupported_universal_assistance_catalog_version")
    domains = data.get("domains")
    if not isinstance(domains, list) or not domains:
        raise ValueError("universal_assistance_domains_missing")
    ids = [item.get("id") for item in domains if isinstance(item, dict)]
    if len(ids) != len(domains) or len(ids) != len(set(ids)):
        raise ValueError("universal_assistance_domain_ids_invalid")
    return data


@lru_cache(maxsize=1)
def _hustle_router_module():
    spec = importlib.util.spec_from_file_location(
        "dreamco_existing_watchtower_hustle_router", HUSTLE_ROUTER_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("existing_watchtower_hustle_router_unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def route_request(*, domain_id: str, audience: str, goal: str) -> dict[str, Any]:
    """Resolve a request to the governed catalog; do not dispatch external work."""
    if not all(isinstance(value, str) and value.strip()
               for value in (domain_id, audience, goal)):
        raise ValueError("domain_id_audience_and_goal_are_required")
    data = _catalog()
    if audience not in data["audiences"]:
        raise ValueError("unsupported_audience")
    domain = next((item for item in data["domains"] if item["id"] == domain_id), None)
    if domain is None:
        raise ValueError("unknown_assistance_domain")
    return {
        "schema": "dreamco.buddy_universal_assistance_route.v1",
        "status": "catalog_route_ready",
        "catalog_status": data["status"],
        "domain_id": domain_id,
        "domain_label": domain["label"],
        "audience": audience,
        "goal": goal.strip(),
        "topics": list(domain["topics"]),
        "guardrails": list(domain["guardrails"]),
        "required_output_fields": list(data["recommendation_policy"]["required_output_fields"]),
        "approval_gates": list(data["approval_gates"]["always_require_human_approval"]),
        "execution_started": False,
        "external_actions_enabled": False,
        "live_service_verified": False,
    }


def rank_money_opportunities(profile: Any, *, limit: int = 10) -> list[dict[str, Any]]:
    """Rank existing catalog templates, explicitly not live demand or earnings evidence."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10:
        raise ValueError("limit_must_be_an_integer_between_1_and_10")
    from money.buddy_hustle_engine import HustleProfile, rank

    if not isinstance(profile, HustleProfile):
        raise TypeError("profile_must_be_a_money_hustle_HustleProfile")
    results = rank(profile, limit=limit)
    return [
        {
            **item,
            "score_kind": "heuristic_profile_fit_not_probability",
            "evidence_status": "catalog_template_not_live_market_evidence",
            "demand_verified": False,
            "earnings_verified": False,
            "next_gate": "verify_current_demand_sources_unit_economics_rights_and_terms",
        }
        for item in results
    ]


def build_opportunity_review_plan(**inputs: Any) -> dict[str, Any]:
    """Delegate evidence screening and actor allocation to the existing Watchtower router."""
    module = _hustle_router_module()
    plan = module.BuddyHustleRouter().build_execution_plan(**inputs)
    result = asdict(plan)
    result.update({
        "schema": "dreamco.buddy_universal_opportunity_review.v1",
        "execution_performed": False,
        "promotion_eligible": False,
        "next_gate": (
            "human_review_required" if plan.status == "review_required"
            else "resolve_evidence_or_policy_blockers"
        ),
    })
    return result
