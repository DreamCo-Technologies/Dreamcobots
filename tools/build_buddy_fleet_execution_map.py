#!/usr/bin/env python3
"""Build Buddy's full-fleet division, specialist-portfolio and opportunity execution map."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "config/bots/bot-manifests.generated.json"
DOMAIN_SOURCE = ROOT / "shared/division-production-contract.ts"
MASTERBOTS = ROOT / "config/masterbot-65-registry.json"
CROSSWALK = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
DOMAIN_MODELS = ROOT / "config/domain-55-training-registry.json"
CHARTERS = ROOT / "config/supplemental-portfolio-capability-charters.json"
TEAMMATE_CROSSWALK = ROOT / "config/bots/teammate-lane-division-crosswalk.json"
MONEY_REGISTRY = ROOT / "money_os/config/bot_registry.json"
REVENUE_LANES = ROOT / "money_os/config/revenue_lanes_expanded.json"
OPPORTUNITY_SOURCES = ROOT / "money_os/data/opportunity_sources.json"
MONETIZATION = ROOT / "money_os/config/monetization_matrix.json"
OUT = ROOT / "config/generated/buddy-fleet-execution-map.json"

def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())

def slug_norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value).casefold()).strip("-")

def domain_names(source: str, canonical_domain_keys: set[str] | None = None) -> list[str]:
    pattern = re.compile(r"^  ([A-Za-z][A-Za-z0-9]+): \{\n([\s\S]*?)^  \},?$", re.MULTILINE)
    parsed = [m.group(1) for m in pattern.finditer(source)
              if "purpose:" in m.group(2) and "focusAreas:" in m.group(2)]
    names = [name for name in parsed if canonical_domain_keys is None or norm(name) in canonical_domain_keys]
    if len(names) != 45 or len({norm(x) for x in names}) != 45:
        raise ValueError(f"Expected exactly 45 unique canonical domains, found {len(names)}")
    if canonical_domain_keys is not None and {norm(name) for name in names} != canonical_domain_keys:
        raise ValueError("Canonical 45-domain crosswalk and production-contract source do not match")
    return names
def load_source_bots() -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in sorted((ROOT / "App_bots").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        division = data.get("division") or path.stem
        for bot in data.get("bots", []):
            slug = str(bot.get("slug", "")).strip()
            if slug:
                result[slug].append({
                    **bot, "_source_division": division,
                    "_source_path": path.relative_to(ROOT).as_posix(),
                })
    return result

def load_teammate_lanes() -> dict[str, dict[str, Any]]:
    path = ROOT / "config/bots/teammate-lanes.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("division") != "GrokTeammates":
        raise ValueError("Expected GrokTeammates shared workforce source")
    lanes = {row["slug"]: row for row in data.get("lanes", [])}
    if len(lanes) != 112:
        raise ValueError(f"Expected 112 Grok teammate lanes, found {len(lanes)}")
    return lanes

def teammate_masterbot_route(lane: dict[str, Any]) -> tuple[int, str]:
    text = " ".join(str(lane.get(k, "")) for k in ("slug", "name", "description")).casefold()
    rules = [
        (("security", "trust", "privacy", "permission", "safety"), 56, "security_and_trust"),
        (("benchmark", "bench", "eval", "scorecard", "vs500"), 47, "benchmark_and_evaluation"),
        (("teacher", "curriculum", "education", "bootcamp", "tutor", "study", "learning", "mastery"), 48, "learning_and_curriculum"),
        (("model", "distill", "lora", "adapter", "training", "multimodal", "weights"), 49, "model_evolution"),
        (("code", "debug", "regression", "github", "integration", "api", "tool-use", "tooluse"), 50, "integration_and_tooling"),
        (("reasoning", "logic", "proof", "metacog"), 51, "reasoning"),
        (("world", "global", "country", "commerce"), 52, "world_and_global"),
        (("vision", "pages", "demo", "camera", "visual"), 53, "vision_and_interfaces"),
        (("voice", "audio", "av", "speech"), 54, "voice_and_audio"),
        (("human", "workforce", "career", "job", "people"), 55, "human_workforce"),
        (("product", "merchant", "package", "marketplace", "monetiz"), 57, "product_and_commerce"),
        (("operations", "scheduler", "workflow", "runtime", "queue", "issues", "pull request"), 58, "operations"),
        (("strategy", "architect", "roadmap", "competitor"), 59, "strategy"),
        (("experiment", "sandbox", "trial", "ablation"), 60, "experimentation"),
        (("simulation", "simulator", "digital twin"), 61, "simulation"),
        (("research", "source discovery", "study source"), 46, "research"),
        (("quality", "production gate", "gap closure", "release"), 63, "quality_and_release"),
        (("resource", "dataset", "huggingface", "hf-", "catalog", "oer"), 64, "resources_and_datasets"),
        (("future", "foresight"), 65, "future"),
    ]
    for terms, masterbot_id, route_name in rules:
        if any(term in text for term in terms):
            return masterbot_id, route_name
    return 62, "discovery_fallback"

def load_lane_index(lanes: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["id"]: row for row in lanes.get("lanes", [])}

REVENUE_TERMS = (
    "revenue", "money", "income", "affiliate", "lead", "sales", "deal", "coupon",
    "price", "resale", "grant", "contract", "real-estate", "property", "foreclosure",
    "settlement", "unclaimed", "fiverr", "freelance", "job", "ecommerce", "shopify",
    "amazon", "store", "marketplace", "subscription", "saas", "sponsor", "creator",
    "monetiz", "funding", "procurement", "rfp", "tax", "rebate", "savings", "bill",
    "invoice", "receivable", "parts", "equipment", "vehicle", "insurance", "royalty",
    "licensing", "digital-product", "business-acquisition", "wealth", "arbitrage",
    "investing", "merchant", "checkout", "payout", "commission", "pricing",
)
PORTFOLIO_REVENUE_ROUTES = {
    "DreamAffiliate": ("affiliate_partnerships", "affiliate_offers"),
    "DreamAgency": ("freelance_bid_intel", "professional_services"),
    "DreamFoundry": ("ai_model_services", "ai_model_services"),
    "DreamFranchise": ("franchise_growth", "franchise_opportunities"),
    "DreamIntegrations": ("enterprise_automation", "software_partners"),
    "DreamLicensing": ("licensing_marketplace", "licensing_rights"),
    "DreamRobotics": ("equipment_arbitrage", "equipment_supply"),
    "DreamSaaS": ("micro_saas", "software_partners"),
    "DreamStreaming": ("creator_sponsorship", "creator_marketplaces"),
    "DreamTravel": ("travel_booking", "travel_suppliers"),
    "Dream3D": ("enterprise_automation", "software_partners"),
}
REGISTRY_LANE_MAP = {
    "services": ("freelance_bid_intel", "professional_services"),
    "grants_contracts": ("rfp_matcher", "grants_contracts"),
    "real_estate": ("business_acquisition", "property_opportunities"),
    "settlements_claims": ("warranty_recall", "settlements"),
    "lead_generation": ("local_service_leads", "professional_services"),
    "revenue_orchestration": ("enterprise_automation", "software_partners"),
    "software_services": ("enterprise_automation", "software_partners"),
    "jobs": ("freelance_bid_intel", "jobs_gigs"),
    "wealth_opportunities": ("business_acquisition", "business_marketplaces"),
    "compute_or_digital_assets": ("digital_asset_scout", "licensed_data"),
    "orchestration": ("enterprise_automation", "software_partners"),
    "unclaimed_money": ("unclaimed_property", "unclaimed_money"),
}
REVENUE_EVENT_MAP = {
    "affiliate": "commission_confirmed_by_network",
    "lead_fee": "lead_accepted_or_qualified_by_buyer",
    "qualified_lead": "lead_accepted_or_qualified_by_buyer",
    "permitted_lead_fee": "lead_accepted_or_qualified_by_buyer",
    "subscription": "successful_billing_event",
    "monthly_fee": "successful_billing_event",
    "service_fee": "invoice_paid",
    "proposal_service": "invoice_paid",
    "audit_fee": "invoice_paid",
    "setup_fee": "invoice_paid",
    "marketplace_fee": "completed_transaction_minus_refunds",
    "brokerage_fee": "completed_transaction_minus_refunds",
    "referral": "commission_confirmed_by_network",
    "usage_fee": "metered_usage_billed",
    "data_license": "licensed_delivery_paid",
    "savings_share": "contractually_verified_savings_event",
    "b2b_fee": "lead_accepted_or_qualified_by_buyer",
    "professional_referral": "permitted_referral_fee_confirmed",
}
LANE_RULES = [
    (("affiliate", "partner", "commission"), "affiliate_partnerships", "affiliate_offers"),
    (("rfp", "procurement", "government-contract", "grant"), "rfp_matcher", "grants_contracts"),
    (("settlement", "unclaimed", "claim"), "warranty_recall", "settlements"),
    (("real-estate", "foreclosure", "property", "home-buyer"), "business_acquisition", "property_opportunities"),
    (("coupon", "deal", "price-drop", "clearance"), "affiliate_partnerships", "price_drops"),
    (("vehicle", "auto", "car"), "auto_opportunities", "auto_opportunities"),
    (("equipment", "parts", "inventory"), "equipment_arbitrage", "equipment_supply"),
    (("insurance",), "insurance_leads", "insurance_opportunities"),
    (("tax", "incentive"), "tax_incentives", "grants_contracts"),
    (("rebate", "energy"), "energy_rebates", "grants_contracts"),
    (("bill", "utility", "telecom", "savings"), "bill_audit", "price_drops"),
    (("invoice", "receivable", "ar-recovery"), "ar_recovery", "grants_contracts"),
    (("freelance", "fiverr", "gig", "service", "agency"), "freelance_bid_intel", "professional_services"),
    (("job", "career", "resume", "application"), "freelance_bid_intel", "jobs_gigs"),
    (("creator", "sponsor", "stream", "video", "content"), "creator_sponsorship", "creator_marketplaces"),
    (("digital-product", "ebook", "course", "template"), "digital_products", "digital_products"),
    (("saas",), "micro_saas", "software_partners"),
    (("api", "developer-platform"), "api_marketplace", "software_partners"),
    (("automation", "workflow", "software"), "enterprise_automation", "software_partners"),
    (("data", "dataset", "analytics"), "data_quality", "licensed_data"),
    (("business", "startup", "acquisition"), "business_acquisition", "business_marketplaces"),
    (("franchise", "franchisee"), "franchise_growth", "franchise_opportunities"),
    (("licensing", "license", "royalty"), "licensing_marketplace", "licensing_rights"),
    (("travel", "trip", "itinerary", "visa", "lodging", "flight"), "travel_booking", "travel_suppliers"),
]

def revenue_route(bot: dict[str, Any], registry: dict[str, Any], lane_index: dict[str, dict[str, Any]],
                  source_categories: dict[str, Any], portfolio: str | None = None) -> dict[str, Any] | None:
    text = " ".join(str(bot.get(k, "")) for k in ("slug", "name", "category", "division", "description")).casefold()
    slug = slug_norm(bot.get("slug", ""))
    registered = []
    for row in registry.get("bots", []):
        path_slug = slug_norm(str(row.get("path", "")).split("/")[-1])
        if slug in {path_slug, path_slug.removesuffix("-bot")} or path_slug in {slug, slug + "-bot"}:
            registered.append(row)
    new_registry = [row for row in registry.get("new_money_os_bots", [])
                    if slug_norm(row.get("name", "")) == slug]
    keyword_hit = any(term in text for term in REVENUE_TERMS)
    portfolio_route = PORTFOLIO_REVENUE_ROUTES.get(portfolio or str(bot.get("division", "")))
    if not registered and not new_registry and not keyword_hit and not portfolio_route:
        return None

    registered_lane = registered[0].get("lane") if registered else None
    lane_id = registered_lane if registered_lane in lane_index else (portfolio_route[0] if portfolio_route else None)
    registry_source_group = portfolio_route[1] if portfolio_route else None
    if registered_lane and registered_lane in REGISTRY_LANE_MAP:
        lane_id, registry_source_group = REGISTRY_LANE_MAP[registered_lane]
    if lane_id not in lane_index:
        for terms, candidate, _source in LANE_RULES:
            if any(term in text for term in terms):
                lane_id = candidate
                break
    if lane_id not in lane_index:
        lane_id = "local_service_leads"
    lane = lane_index.get(lane_id, {})
    source_group = next((group for terms, _candidate, group in LANE_RULES
                         if any(term in text for term in terms)), registry_source_group or "jobs_gigs")
    approved_sources = source_categories.get("categories", {}).get(source_group, [])
    if not approved_sources:
        raise ValueError(f"No approved opportunity source category configured: {source_group} for {slug}")
    monetization = lane.get("monetization", ["subscription"])
    return {
        "candidate": True,
        "classification": "registered_money_os_bot" if registered or new_registry else "keyword_candidate_requires_review",
        "money_os_registration": registered[0] if registered else (new_registry[0] if new_registry else None),
        "revenue_lane": lane_id,
        "value_hypothesis": lane.get("value", "qualified opportunity or service outcome"),
        "monetization_options": monetization,
        "verified_revenue_event_types": sorted({REVENUE_EVENT_MAP.get(option, "verified_contractual_payment_event") for option in monetization}),
        "approved_source_category": source_group,
        "approved_source_categories": approved_sources,
        "source_policy": "Use only authorized official feeds, licensed APIs, user-supplied data or explicitly approved connectors.",
        "workflow": [
            "discover opportunity from an approved source",
            "verify source freshness, terms, eligibility and provenance",
            "score fit, expected value, cost, risk and confidence",
            "prepare a distinct offer and fulfillment plan",
            "simulate unit economics and downside before any external action",
            "request the required owner approval for outreach, contract, spend or payment",
            "execute only through approved runtime connectors and bounded permissions",
            "record the verified conversion, billing, accepted lead or paid invoice event",
            "send outcomes and failure evidence to Buddy for reviewed learning",
        ],
        "revenue_event_required": True,
        "forecast_is_not_revenue": True,
        "live_status": "plan_only",
        "live_actions_allowed": False,
        "owner_live_enable_required": True,
    }

MONEY_OS_LANE_ROUTES = {
    "services": ("freelance_bid_intel", "professional_services", "DreamProServices"),
    "grants_contracts": ("rfp_matcher", "grants_contracts", "DreamAdmin"),
    "real_estate": ("business_acquisition", "property_opportunities", "DreamRealEstate"),
    "settlements_claims": ("warranty_recall", "settlements", "DreamLegal"),
    "unclaimed_money": ("unclaimed_property", "unclaimed_money", "DreamLoans"),
    "lead_generation": ("local_service_leads", "professional_services", "DreamSalesPro"),
    "revenue_orchestration": ("enterprise_automation", "software_partners", "DreamSalesPro"),
    "software_services": ("enterprise_automation", "software_partners", "DreamCodeLab"),
    "jobs": ("freelance_bid_intel", "jobs_gigs", "DreamPersonalCare"),
    "wealth_opportunities": ("business_acquisition", "business_marketplaces", "DreamFinance"),
    "compute_or_digital_assets": ("digital_asset_scout", "digital_assets", "DreamCrypto"),
    "orchestration": ("enterprise_automation", "software_partners", "CommandCore"),
    "price_drops": ("price_drops", "price_drops", "DreamLoans"),
    "clearance_extreme_discount": ("price_drops", "price_drops", "DreamLoans"),
    "coupons": ("price_drops", "coupons", "DreamLoans"),
    "receipt_rewards": ("receipt_rewards", "receipts", "DreamPayments"),
    "resale": ("resale_arbitrage", "resale", "DreamMarket"),
    "cross_lane_scoring": ("revenue_intelligence", "software_partners", "DreamDecision"),
}
MONEY_OS_PROFILE_ALIASES = {
    "government-contract-grant-bot": "gov-contract-bot",
    "home-buyer-bot": "home-buyer-bot",
    "legal-money-bot": "legal-money-bot",
    "multi-source-lead-scraper": "lead-scraper",
    "revenue-engine-bot": "revenue-engine",
    "selenium-job-application-bot": "job-application-bot",
    "mining-bot": "mining-monitor",
    "deal-hunter": "deal-intelligence",
    "penny-deal": "coupon-aggregator",
    "coupon-stack": "coupon-aggregator",
    "receipt-match": "receipt-scanner",
    "settlement-finder": "legal-money-bot",
    "profit-ranker": "revenue-impact-prioritizer",
}

def build_money_os_catalog(registry: dict[str, Any], lane_index: dict[str, dict[str, Any]],
                           source_categories: dict[str, Any], master_by_domain: dict[str, int | None],
                           domain_by_key: dict[str, str]) -> list[dict[str, Any]]:
    """Retain every Money OS registry entry, including code modules without manifest aliases."""
    catalog = []
    entries = [
        ("registered_money_os_bot", row, str(row.get("path", "")).split("/")[-1])
        for row in registry.get("bots", [])
    ] + [
        ("new_money_os_bot", row, str(row.get("name", "")))
        for row in registry.get("new_money_os_bots", [])
    ]
    seen = set()
    for kind, row, raw_name in entries:
        slug = slug_norm(raw_name)
        if not slug or slug in seen:
            raise ValueError(f"Missing or duplicate Money OS registry identity: {raw_name}")
        seen.add(slug)
        lane_key = str(row.get("lane", ""))
        route = MONEY_OS_LANE_ROUTES.get(lane_key)
        if not route:
            raise ValueError(f"Money OS lane has no canonical route: {lane_key} ({slug})")
        lane_id, source_group, owner = route
        if norm(owner) not in domain_by_key:
            raise ValueError(f"Money OS route owner is not a canonical division: {owner}")
        lane = lane_index.get(lane_id)
        if not lane:
            raise ValueError(f"Money OS revenue lane is missing: {lane_id}")
        approved_sources = source_categories.get("categories", {}).get(source_group, [])
        if not approved_sources:
            raise ValueError(f"Money OS source group is not configured: {source_group}")
        monetization = lane.get("monetization", ["subscription"])
        related_slug = MONEY_OS_PROFILE_ALIASES.get(slug)
        # Ownership proposals must come from the registry; never infer an owner.
        proposed_owner = row.get("proposed_owner_division")
        catalog.append({
            "slug": slug,
            "name": raw_name,
            "registry_kind": kind,
            "registry_path": row.get("path"),
            "registry_lane": lane_key,
            "related_manifest_bot_slug": related_slug,
            "profile_link_status": "linked_to_existing_manifest_profile" if related_slug else "registry_only_profile_link_review_required",
            "canonical_owner_division": owner if owner != "UNASSIGNED" else None,
            "proposed_owner_division": proposed_owner,
            "proposed_owner_division": proposed_owner,
            "primary_masterbot_id": master_by_domain.get(norm(owner)),
            "buddy_orchestrator": "Buddy",
            "buddy_queue": "dependency_aware_governed_task_queue",
            "learning_route": "evidence_backed_reviewed_learning",
            "benchmark_route": "money_os_lane_unit_economics_and_conversion_holdouts",
            "revenue_plan": {
                "revenue_lane": lane_id,
                "value_hypothesis": lane.get("value", "verified customer opportunity or service outcome"),
                "monetization_options": monetization,
                "verified_revenue_event_types": sorted({REVENUE_EVENT_MAP.get(option, "verified_contractual_payment_event") for option in monetization}),
                "approved_source_category": source_group,
                "approved_source_types": approved_sources,
                "workflow": [
                    "discover from an authorized source",
                    "verify rights, freshness, eligibility and source provenance",
                    "score expected value, cost, margin, risk and confidence",
                    "prepare a customer-specific offer and fulfillment plan",
                    "simulate unit economics and downside",
                    "obtain required owner approval before outreach, spend, contract or payment",
                    "execute only through an approved connector with bounded permissions",
                    "record accepted lead, paid invoice, commission, subscription or completed transaction evidence",
                    "send outcome and failure evidence to Buddy for reviewed learning",
                ],
                "forecast_is_not_revenue": True,
                "live_status": "plan_only",
                "live_actions_allowed": False,
                "owner_live_enable_required": True,
            },
        })
    return catalog

def build() -> dict[str, Any]:
    manifests = json.loads(MANIFESTS.read_text(encoding="utf-8"))
    if manifests.get("summary", {}).get("bots") != len(manifests.get("bots", [])):
        raise ValueError("Bot manifest summary count does not match its profile list")
    crosswalk = json.loads(CROSSWALK.read_text(encoding="utf-8"))
    counts = crosswalk.get("counts", {})
    expected = {"masterbots": 65, "domain_divisions": 55, "approved_primary_domain_mappings": 45,
                "approved_collaborator_mappings": 10, "approved_shared_platform_services": 20,
                "unresolved_domain_divisions": 0, "unresolved_masterbots": 0}
    if crosswalk.get("status") != "owner_approved_github_identity_attested" or any(counts.get(k) != v for k, v in expected.items()):
        raise ValueError("Expected owner-approved 45/10/20 crosswalk with zero unresolved mappings")
    if len(crosswalk.get("domains", [])) != 55:
        raise ValueError("Expected all 55 independent domain crosswalk rows")
    canonical_domain_keys = {norm(row["domain_name"]) for row in crosswalk.get("domains", [])}
    domains = domain_names(DOMAIN_SOURCE.read_text(encoding="utf-8"), canonical_domain_keys)
    domain_by_key = {norm(x): x for x in domains}
    master = json.loads(MASTERBOTS.read_text(encoding="utf-8"))
    if master.get("canonical_count") != 65 or len(master.get("divisions", [])) != 65:
        raise ValueError("Expected the 65-entry MasterBot registry")
    master_by_domain = {norm(row["domain_name"]): row.get("masterbot_id")
                        for row in crosswalk.get("domains", [])
                        if row.get("mapping_status") == "approved_exact_name_match"}
    collaborator_by_domain = {norm(row["domain_name"]): list(row.get("collaborator_masterbot_ids") or [])
                              for row in crosswalk.get("domains", [])
                              if row.get("mapping_status") == "approved_collaborator_mapping"}
    domain_models = json.loads(DOMAIN_MODELS.read_text(encoding="utf-8"))
    domain_model_by_domain = {norm(row["domain_name"]): row for row in domain_models.get("domains", [])}
    if len(domain_model_by_domain) != 55 or len({row["model_id"] for row in domain_model_by_domain.values()}) != 55:
        raise ValueError("Expected 55 independent domain model identities")
    charters = json.loads(CHARTERS.read_text(encoding="utf-8"))
    portfolio_by_name = {row["portfolio"]: row for row in charters.get("portfolios", [])}
    if len(portfolio_by_name) != 11:
        raise ValueError("Expected ten original supplemental portfolios plus Dream3D")
    teammate_crosswalk = json.loads(TEAMMATE_CROSSWALK.read_text(encoding="utf-8"))
    teammate_owner_by_slug = {row["lane_slug"]: row["canonical_owner_division"] for row in teammate_crosswalk.get("lanes", [])}
    if teammate_crosswalk.get("lane_count") != 112 or len(teammate_owner_by_slug) != 112:
        raise ValueError("Expected all 112 Grok teammate lanes in the division crosswalk")
    if any(norm(owner) not in domain_by_key for owner in teammate_owner_by_slug.values()):
        raise ValueError("Teammate crosswalk contains an unknown canonical division")
    source_bots = load_source_bots()
    teammate_lanes = load_teammate_lanes()
    canonical_owner_capabilities: dict[str, set[str]] = defaultdict(set)
    for source_rows_for_slug in source_bots.values():
        for source_row in source_rows_for_slug:
            source_owner = str(source_row.get("_source_division", ""))
            if norm(source_owner) in domain_by_key:
                canonical_owner = domain_by_key[norm(source_owner)]
                canonical_owner_capabilities[canonical_owner].update(
                    norm(capability) for capability in source_row.get("capabilities", []) if str(capability).strip()
                )
    registry = json.loads(MONEY_REGISTRY.read_text(encoding="utf-8"))
    lanes = load_lane_index(json.loads(REVENUE_LANES.read_text(encoding="utf-8")))
    sources = json.loads(OPPORTUNITY_SOURCES.read_text(encoding="utf-8"))
    money_os_catalog = build_money_os_catalog(registry, lanes, sources, master_by_domain, domain_by_key)
    monetization = json.loads(MONETIZATION.read_text(encoding="utf-8"))
    shared_ids = list(range(46, 66))
    records = []
    division_counts = Counter()
    status_counts = Counter()
    revenue_lanes_count = Counter()
    duplicate_groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    seen_slugs: set[str] = set()

    for bot in sorted(manifests["bots"], key=lambda x: x.get("slug", "")):
        slug = str(bot.get("slug", "")).strip()
        if not slug:
            raise ValueError("Manifest contains a bot without a slug")
        source_rows = source_bots.get(slug, [])
        source = source_rows[0] if source_rows else {}
        source_division = str(bot.get("source_division") or source.get("_source_division") or bot.get("division") or "").strip()
        source_portfolio = bot.get("supplemental_portfolio") or (source_division if source_division in portfolio_by_name else ("Dream3D" if slug.startswith("threejs-") else None))
        charter = portfolio_by_name.get(source_portfolio) if source_portfolio else None
        is_teammate = bot.get("shared_workforce_group") == "GrokTeammates" or source_division == "GrokTeammates"
        teammate = teammate_lanes.get(slug) if is_teammate else None
        if is_teammate and teammate is None:
            raise ValueError(f"Grok teammate {slug} has no source lane record")
        proposed_owner = None
        owner_for_capabilities = None
        if charter:
            related_domain = charter["owner"]
            owner_for_capabilities = related_domain
            specialist = next((item for item in charter["bots"] if item[0] == slug), None)
            if specialist is None:
                raise ValueError(f"Supplemental bot {slug} has no specialist capability charter")
            exact_overlap = [cap for cap in specialist[2] if norm(cap) in canonical_owner_capabilities[owner_for_capabilities]]
            if exact_overlap:
                raise ValueError(f"Specialist scope duplicates canonical owner capabilities for {slug}: {exact_overlap}")
            if charter.get("classification") == "supplemental_domain_profile":
                owner = source_portfolio
                proposed_owner = None
            else:
                owner = related_domain
                proposed_owner = related_domain
        elif is_teammate:
            owner = teammate_owner_by_slug.get(slug, "DreamDiscovery")
            owner_for_capabilities = owner
            specialist = None
        elif norm(bot.get("primary_domain_owner") or bot.get("division", "")) in domain_by_key:
            owner = domain_by_key[norm(bot.get("primary_domain_owner") or bot.get("division", ""))]
            owner_for_capabilities = owner
            specialist = None
        else:
            owner = "DreamDiscovery"
            owner_for_capabilities = owner
            specialist = None

        if is_teammate:
            shared_teammate_masterbot_id, teammate_route = teammate_masterbot_route(teammate)
            masterbot_id = master_by_domain.get(norm(owner)) if owner != "DreamDiscovery" else None
            proposed_masterbot_id = None
            route_status = "approved_primary_domain_model_route_not_trained" if masterbot_id else "discovery_review_required"
        elif charter and charter.get("classification") == "supplemental_domain_profile":
            shared_teammate_masterbot_id = None
            teammate_route = None
            masterbot_id = None
            proposed_masterbot_id = None
            route_status = "approved_collaborator_domain_model_route_not_trained" if collaborator_by_domain.get(norm(owner)) else "blocked_missing_approved_collaborator_link"
        else:
            shared_teammate_masterbot_id = None
            teammate_route = None
            masterbot_id = master_by_domain.get(norm(owner)) if owner != "DreamDiscovery" else None
            proposed_masterbot_id = None
            route_status = (
                "proposed_specialist_subportfolio_route_pending_owner_review"
                if charter and charter.get("portfolio") == "Dream3D" and masterbot_id
                else "approved_primary_domain_model_route_not_trained"
                if owner != "DreamDiscovery" and masterbot_id
                else "discovery_review_required"
            )
        flags = list(bot.get("flags", []))
        if len(source_rows) > 1 or "duplicate_profile" in flags or slug in seen_slugs:
            duplicate_status = "duplicate_or_conflicting_profile_review"
        else:
            duplicate_status = "unique_profile_candidate"
        seen_slugs.add(slug)

        if is_teammate or not source.get("capabilities"):
            signature_parts = [slug]
        else:
            signature_parts = [str(source.get("category") or bot.get("category") or "")]
            signature_parts.extend(str(x) for x in (source.get("capabilities") or []))
        signature = "|".join(sorted(norm(x) for x in signature_parts if x))
        duplicate_groups[(norm(owner_for_capabilities or owner), signature)].append(slug)

        revenue_input = {**bot, "division": source_division, "description": (teammate or {}).get("description", source.get("description", ""))}
        revenue = None if is_teammate else revenue_route(revenue_input, registry, lanes, sources, source_portfolio)
        if revenue:
            revenue_lanes_count[revenue["revenue_lane"]] += 1
        capabilities = specialist[2] if specialist else [str(x) for x in source.get("capabilities", [])]
        if not capabilities:
            capabilities = [f"needs_capability_discovery:{bot.get('category') or 'unclassified'}"]

        suggested_divisions = (
            ["DreamCodeLab", "DreamArts"]
            if slug.startswith("threejs-") and owner == "DreamDiscovery"
            else []
        )
        record = {
            "slug": slug,
            "name": bot.get("name") or slug,
            "source_division": source_division or bot.get("source_division") or bot.get("division"),
            "execution_division": bot.get("division"),
            "canonical_owner_division": owner if owner != "UNASSIGNED" else None,
            "proposed_owner_division": proposed_owner,
            "shared_workforce_group": "GrokTeammates" if is_teammate else None,
            "teammate_lane_route": {"shared_masterbot_id": shared_teammate_masterbot_id, "route": teammate_route, "description": teammate.get("description")} if is_teammate else None,
            "supplemental_portfolio": source_portfolio,
            "specialist_capability_domain": charter["unique_domain"] if charter else None,
            "specialist_mission": charter["mission"] if charter else None,
            "specialist_bot_scope": {
                "purpose": specialist[1],
                "capabilities_to_implement_and_test": specialist[2],
                "approved_source_types": specialist[3],
                "monetization_options": specialist[4],
                "verified_revenue_event": specialist[5],
                "exact_capability_overlap_with_canonical_owner": [],
                "scope_differentiation": "Specialist-only capability lane; canonical owner retains general domain responsibility.",
            } if specialist else None,
            "capabilities": capabilities,
            "source_paths": bot.get("sources", []),
            "declared_integrations": bot.get("api", []),
            "engine": bot.get("engine"),
            "execution_ceiling": bot.get("ceiling"),
            "existing_run_policy": bot.get("run"),
            "profile_flags": flags,
            "division_review": {
                "required": route_status not in {"approved_primary_domain_model_route_not_trained", "approved_collaborator_domain_model_route_not_trained"},
                "suggested_domains_for_owner_review": suggested_divisions,
                "suggestion_reason": "Three.js library component profiles appear to be developer tooling with 3D/visualization collaboration; placeholder descriptions prevent automatic primary ownership." if suggested_divisions else None,
                "owner_approval_required": route_status not in {"approved_primary_domain_model_route_not_trained", "approved_collaborator_domain_model_route_not_trained"},
            },
            "duplicate_review_status": duplicate_status,
            "division_route": {
                "status": route_status,
                "route_scope": "non_privileged_planning_only_until_training_evidence" if route_status in {"approved_primary_domain_model_route_not_trained", "approved_collaborator_domain_model_route_not_trained"} else "non_privileged_planning_only_until_owner_approval" if route_status == "proposed_specialist_subportfolio_route_pending_owner_review" else "discovery_only",
                "primary_masterbot_id": masterbot_id,
                "primary_masterbot_name": master["divisions"][masterbot_id - 1]["name"] if masterbot_id else None,
                "proposed_primary_masterbot_id": proposed_masterbot_id if masterbot_id is None else None,
                "execution_division": bot.get("division"),
                "primary_domain_owner": owner if owner != "UNASSIGNED" else None,
                "proposed_domain_owner": proposed_owner,
                "collaborating_masterbot_ids": list(collaborator_by_domain.get(norm(owner), [])) + ([shared_teammate_masterbot_id] if shared_teammate_masterbot_id and shared_teammate_masterbot_id not in collaborator_by_domain.get(norm(owner), []) else []),
                "model_route_type": "independent_full_weight_domain_model" if norm(owner) in domain_model_by_domain else "unassigned",
                "domain_model_id": domain_model_by_domain.get(norm(owner), {}).get("model_id"),
                "domain_model_artifact_root": (domain_model_by_domain.get(norm(owner), {}).get("artifacts") or {}).get("root"),
                "domain_model_status": domain_model_by_domain.get(norm(owner), {}).get("model_status"),
                "domain_model_route_valid": route_status in {"approved_primary_domain_model_route_not_trained", "approved_collaborator_domain_model_route_not_trained"} and norm(owner) in domain_model_by_domain,
                "domain_model_inference_enabled": False,
                "domain_model_training_enabled": False,
                "shared_workforce_group": "GrokTeammates" if is_teammate else None,
                "teammate_route_rule": teammate_route,
                "shared_teammate_masterbot_id": shared_teammate_masterbot_id,
                "shared_platform_masterbot_ids": shared_ids,
                "unresolved_owner_goes_to": "DreamDiscovery" if route_status == "discovery_review_required" else None,
                "owner_approval_required_for_remap": route_status not in {"approved_primary_domain_model_route_not_trained", "approved_collaborator_domain_model_route_not_trained"},
                "owner_approval_required_for_privileged_work": True,
                "privileged_execution_enabled": False,
            },
            "buddy_execution": {
                "orchestrator": "Buddy",
                "queue": "dependency_aware_governed_task_queue",
                "learning_route": "evidence_backed_reviewed_learning",
                "benchmark_route": "bot_capability_and_division_holdout_benchmarks",
                "progress_events": ["queued","started","blocked","completed","failed","verified","promoted"],
                "failure_recovery": "capture structured failure fingerprint, retrieve verified lessons, create bounded repair task, rerun original and regression tests",
            },
            "commercial_plan": revenue or {
                "candidate": False,
                "classification": "internal_capability_or_no_verified_commercial_signal",
                "value_hypothesis": f"Deliver a measurable internal or customer outcome for {owner}",
                "route": "Buddy routes this bot to its canonical division and dependent workflows; no direct revenue claim until a distinct buyer, offer and fulfillment route are validated.",
                "live_status": "not_applicable_or_unverified",
                "live_actions_allowed": False,
            },
            "execution_plan_status": "plan_only_not_runtime_proof",
            "learning_status": "curriculum_and_evidence_required_not_trained_by_generation",
        }
        records.append(record)
        division_counts[owner or "GrokTeammates shared workforce"] += 1
        status_counts[route_status] += 1

    duplicate_sets = [
        {"canonical_owner_division": owner, "capability_signature": signature,
         "bot_slugs": sorted(slugs), "requires_review": True}
        for (owner, signature), slugs in sorted(duplicate_groups.items())
        if len(slugs) > 1
    ]
    revenue_count = sum(1 for row in records if row["commercial_plan"].get("candidate"))
    supplemental_count = sum(1 for row in records if row["supplemental_portfolio"])
    unassigned_supplemental_domains = sorted({
        row["execution_division"] for row in records
        if row["division_route"]["status"] == "supplemental_domain_unassigned_pending_owner_review"
    })
    unassigned_supplemental_bots = status_counts["supplemental_domain_unassigned_pending_owner_review"]
    unresolved_owner_count = status_counts["discovery_review_required"] + status_counts["proposed_specialist_subportfolio_route_pending_owner_review"]
    app_bot_count = sum(1 for row in records if any(str(x).startswith("App_bots/") for x in row["source_paths"]))
    review_groups = {}
    for row in records:
        if not row["division_review"]["required"]:
            continue
        key = row["execution_division"]
        item = review_groups.setdefault(key, {
            "division_or_portfolio": key,
            "proposed_owner": row.get("proposed_owner_division") or row["division_route"].get("proposed_domain_owner"),
            "suggested_domains": row["division_review"]["suggested_domains_for_owner_review"],
            "bot_count": 0,
            "source_paths": set(),
            "route_status": row["division_route"]["status"],
        })
        item["bot_count"] += 1
        item["source_paths"].update(row["source_paths"])
    division_review_queue = [
        {**item, "source_paths": sorted(item["source_paths"])}
        for _key, item in sorted(review_groups.items())
    ]
    payload = {
        "schema": "dreamco.buddy_fleet_execution_map.v1",
        "status": "full_catalog_planned_runtime_evidence_pending",
        "counts": {
            "manifest_bot_profiles": len(records),
            "canonical_business_divisions": 55,
            "masterbot_model_records": 65,
            "domain_model_records": 55,
            "independent_training_targets": 120,
            "approved_primary_domain_model_profiles": status_counts["approved_primary_domain_model_route_not_trained"],
            "approved_collaborator_domain_model_profiles": status_counts["approved_collaborator_domain_model_route_not_trained"],
            "unresolved_domain_mappings": 0,
            "unresolved_masterbot_mappings": 0,
            "supplemental_domain_profiles": sum(1 for row in charters["portfolios"] if row.get("classification") == "supplemental_domain_profile"),
            "specialist_subportfolios": sum(1 for row in charters["portfolios"] if row.get("classification") == "supplemental_portfolio"),
            "execution_division_labels": len(set(row["execution_division"] for row in records)),
            "bots_in_supplemental_portfolios": supplemental_count,
            "profiles_with_app_bots_source": app_bot_count,
            "profiles_without_app_bots_source": len(records) - app_bot_count,
            "revenue_candidates_with_plans": revenue_count,
            "internal_or_unclassified_profiles": len(records) - revenue_count,
            "proposed_domain_masterbot_matches": status_counts["proposed_domain_masterbot_match_requires_owner_review"],
            "proposed_specialist_subportfolio_routes": status_counts["proposed_specialist_subportfolio_route_pending_owner_review"],
            "discovery_review_required": status_counts["discovery_review_required"],
            "unassigned_supplemental_domain_profiles": len(unassigned_supplemental_domains),
            "unassigned_supplemental_bot_profiles": unassigned_supplemental_bots,
            "unresolved_owner_count": unresolved_owner_count,
            "owner_review_queue_entries": len(division_review_queue),
            "shared_teammate_profiles": sum(1 for row in records if row["shared_workforce_group"] == "GrokTeammates"),
            "grok_teammate_lanes_routed_to_canonical_owners": sum(1 for row in records if row["shared_workforce_group"] == "GrokTeammates" and row["canonical_owner_division"] != "DreamDiscovery"),
            "threejs_profiles_proposed_for_dream3d": sum(1 for row in records if row["supplemental_portfolio"] == "Dream3D"),
            "duplicate_capability_groups_for_review": len(duplicate_sets),
            "shared_platform_masterbots": len(shared_ids),
            "live_enabled_bots": 0,
            "money_os_registry_entries": len(registry.get("bots", [])),
            "new_money_os_registry_entries": len(registry.get("new_money_os_bots", [])),
            "money_os_catalog_entries_with_buddy_routes": len(money_os_catalog),
        },
        "division_profile_counts": dict(sorted(division_counts.items())),
        "execution_division_profile_counts": dict(sorted(Counter(row["execution_division"] for row in records).items())),
        "revenue_lane_candidate_counts": dict(sorted(revenue_lanes_count.items())),
        "portfolio_charters": [
            {"portfolio": row["portfolio"], "proposed_canonical_owner": row["owner"],
             "classification": row.get("classification"), "unique_domain": row["unique_domain"], "bot_count": len(row["bots"]),
             "collaborators": row["collaborators"]}
            for row in charters["portfolios"]
        ],
        "monetization_truth_policy": monetization["default_rules"],
        "global_rules": [
            "All manifest profiles receive a Buddy plan record; only the 45 exact core routes and 112 teammate routes are structurally mapped, and all remain owner-review-gated.",
            "The ten supplemental domain profiles remain unassigned as primary owners; charter owner links are proposals only until identity attestation and explicit approval.",
            "GrokTeammates are a shared cross-functional workforce pool; each lane has a proposed canonical business-domain owner and one shared platform MasterBot route.",
            "Dream3D is a proposed specialist subportfolio under DreamCodeLab, not an eleventh supplemental domain; its route remains owner-review-gated.",
            "Only evidence-backed, permissioned, owner-approved execution may leave plan_only.",
            "Declared API names are integration targets, not proof that credentials or live connections exist.",
            "Duplicate capability groups are flagged for review; do not launch competing copies of the same offer.",
            "Forecasts, generated plans and simulated sales are never recorded as realized revenue.",
            "All external writes, outreach, ad spend, contracts, payments, refunds and payouts remain governed by explicit permissions.",
            "Every successful execution must write verifiable outcome evidence and a learning/benchmark event.",
        ],
        "bots": records,
        "money_os_catalog": money_os_catalog,
        "division_review_queue": division_review_queue,
        "duplicate_capability_groups": duplicate_sets,
        "truth_boundary": "This is a deterministic plan and routing map for the complete generated bot manifest. It does not prove runtime availability, integrations, customer demand, revenue, learning or production readiness.",
    }
    return payload

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build()
    rendered = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUT.is_file() or OUT.read_text(encoding="utf-8") != rendered:
            raise SystemExit("Buddy fleet execution map is stale; regenerate and review it.")
        print(json.dumps(payload["counts"], indent=2, sort_keys=True))
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(rendered, encoding="utf-8")
    print(json.dumps(payload["counts"], indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
