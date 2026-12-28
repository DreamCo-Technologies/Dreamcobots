#!/usr/bin/env python3
"""Build a living cross-disciplinary university curriculum for every DreamCo division.

The output connects Hugging Face task tags, freeCodeCamp tracks, O*NET tasks,
and wider academic/professional domains. It records uncertain mappings instead
of pretending every topic is already covered or approved for model training.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

STOP = {"and", "or", "the", "of", "for", "to", "with", "in", "on", "a", "an", "from", "by", "when", "where", "how", "use", "using", "support", "systems", "system", "work", "operations"}
FCC_DIVISION_CROSSWALK = {
    "computer_science_and_fundamentals": ["DreamCodeLab", "DreamAIInfra", "DreamEducation"],
    "html_css_and_accessibility": ["DreamCodeLab", "DreamArts", "DreamContent"],
    "javascript_and_typescript": ["DreamCodeLab", "DreamAutomation", "DreamAIInfra"],
    "frontend_and_ui_frameworks": ["DreamCodeLab", "DreamArts", "DreamContent"],
    "backend_and_apis": ["DreamCodeLab", "DreamData", "DreamAIInfra", "DreamCyber"],
    "python_and_automation": ["DreamCodeLab", "DreamAutomation", "DreamData", "DreamAIInfra"],
    "java_and_jvm": ["DreamCodeLab", "DreamAutomation", "DreamAIInfra"],
    "c_cpp_and_systems": ["DreamCodeLab", "DreamAIInfra", "DreamRobotics", "DreamProduction"],
    "databases_and_sql": ["DreamData", "DreamCodeLab", "DreamAIInfra"],
    "data_engineering": ["DreamData", "DreamCodeLab", "DreamAIInfra"],
    "data_science_and_visualization": ["DreamData", "DreamScience", "DreamFinance", "DreamDecision"],
    "mathematics_and_statistics": ["DreamScience", "DreamFinance", "DreamData", "DreamDecision"],
    "machine_learning_and_deep_learning": ["DreamAIInfra", "DreamData", "DreamScience", "DreamRobotics"],
    "generative_ai_and_llms": ["DreamAIInfra", "DreamAgents", "DreamContent"],
    "ai_agents_and_mcp": ["DreamAgents", "DreamAIInfra", "DreamAutomation", "CommandCore"],
    "cybersecurity_and_privacy": ["DreamCyber", "DreamAIInfra", "DreamData", "DreamLegal"],
    "linux_networking_and_it": ["DreamAIInfra", "DreamCyber", "DreamAutomation", "DreamOps"],
    "cloud_devops_and_ci_cd": ["DreamAIInfra", "DreamAutomation", "DreamCodeLab", "DreamOps"],
    "mobile_and_cross_platform": ["DreamCodeLab", "DreamContent", "DreamAutomation"],
    "game_development": ["GameTitan", "DreamArts", "DreamCodeLab", "DreamProduction"],
    "career_and_interview_skills": ["DreamEducation", "DreamAdmin", "DreamSalesPro", "DreamProServices"],
    "software_architecture_and_testing": ["DreamCodeLab", "DreamAIInfra", "DreamAutomation", "DreamDecision"],
    "design_ux_and_product": ["DreamArts", "DreamContent", "DreamCodeLab", "DreamCustIntel"],
    "other_or_unclassified": ["DreamEducation", "CommandCore"],
    "a2-english-for-developers": ["DreamGlobal", "DreamEducation", "DreamProServices", "DreamContent"],
    "b1-english-for-developers": ["DreamGlobal", "DreamEducation", "DreamProServices", "DreamContent"],
    "a1-professional-spanish": ["DreamGlobal", "DreamEducation", "DreamProServices"],
    "a1-professional-chinese": ["DreamGlobal", "DreamEducation", "DreamProServices"],
    "foundational-c-sharp-with-microsoft": ["DreamCodeLab", "DreamAutomation", "DreamAIInfra"],
}
ALIASES = {
    "DreamAIInfra": {"ai", "artificial-intelligence", "machine-learning", "deep-learning", "llm", "llms", "model", "models", "inference", "training", "gpu", "transformer", "embedding", "agent", "agents", "multimodal"},
    "DreamAgents": {"agent", "agents", "autonomous", "orchestration", "tool-use", "mcp", "multi-agent"},
    "DreamCodeLab": {"code", "coding", "programming", "software", "developer", "development", "computer-science", "algorithm", "frontend", "backend", "web", "mobile", "api", "testing"},
    "DreamData": {"data", "dataset", "datasets", "database", "sql", "analytics", "statistics", "visualization", "warehouse", "etl", "bi"},
    "DreamCyber": {"cybersecurity", "security", "privacy", "cryptography", "forensics", "penetration-testing", "network"},
    "DreamEducation": {"education", "learning", "teaching", "curriculum", "assessment", "tutoring", "language-learning"},
    "DreamScience": {"science", "scientific", "physics", "chemistry", "biology", "genomics", "astronomy", "mathematics", "research"},
    "DreamHealth": {"health", "healthcare", "medical", "clinical", "mental-health", "nutrition", "public-health", "pharmacy"},
    "DreamFinance": {"finance", "financial", "accounting", "banking", "insurance", "tax", "budget", "credit"},
    "DreamRealEstate": {"real-estate", "property", "housing", "construction", "architecture", "appraisal"},
    "DreamSalesPro": {"sales", "selling", "customer", "crm", "lead", "prospecting", "negotiation", "account-management"},
    "DreamMarket": {"marketing", "advertising", "seo", "brand", "market-research", "growth"},
    "DreamBizLaunch": {"business", "entrepreneurship", "startup", "small-business", "management", "strategy", "pricing"},
    "DreamAffiliate": {"affiliate", "ecommerce", "e-commerce", "marketplace", "subscription", "digital-product"},
    "DreamContent": {"content", "writing", "journalism", "text", "translation", "summarization", "video", "audio", "image"},
    "DreamArts": {"art", "arts", "music", "design", "animation", "photography", "creative", "film"},
    "DreamProduction": {"manufacturing", "production", "industrial", "quality", "supply-chain"},
    "DreamConstruction": {"construction", "carpentry", "hvac", "plumbing", "electrical", "welding", "building"},
    "DreamAgriculture": {"agriculture", "farming", "crop", "livestock", "forestry", "food"},
    "DreamTransport": {"transportation", "logistics", "fleet", "aviation", "automotive", "routing"},
    "DreamPlanetary": {"climate", "earth-science", "geospatial", "weather", "environment", "oceanography", "geology", "space"},
    "DreamLegal": {"law", "legal", "compliance", "regulation", "policy"},
    "DreamAdmin": {"administration", "administrative", "office", "records", "scheduling", "documents"},
    "DreamAutomation": {"automation", "workflow", "integration", "robotics", "rpa"},
    "DreamSocial": {"social", "sociology", "psychology", "community", "nonprofit", "homelessness", "veteran", "benefits"},
    "DreamMilitary": {"military", "veteran", "defense"},
    "DreamFood": {"food", "nutrition", "culinary", "hospitality"},
    "DreamPersonalCare": {"fitness", "strength", "exercise", "wellness", "personal-care", "sports"},
    "DreamTrade": {"trading", "crypto", "cryptocurrency", "investment", "markets"},
    "DreamDecision": {"decision", "forecasting", "planning", "optimization", "risk", "evaluation"},
    "DreamGlobal": {"international", "global", "language", "translation", "geography"},
    "DreamProServices": {"professional-services", "consulting", "freelance", "remote-work", "service-business", "career"},
    "DreamEmpire": {"portfolio", "enterprise", "leadership", "governance", "executive"},
    "DreamSaaS": {"saas", "software-as-a-service", "cloud", "platform", "subscription"},
    "DreamRobotics": {"robotics", "robot", "autonomous-driving", "drones", "embedded-systems"},
}

def tokens(value: str) -> set[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", value)
    return {x.lower() for x in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", text) if x.lower() not in STOP and len(x) > 1}

def division_profiles(source: str) -> list[dict[str, Any]]:
    pattern = re.compile(r"^  ([A-Za-z][A-Za-z0-9]+): \{\n([\s\S]*?)^  \},?$", re.MULTILINE)
    rows = []
    for match in pattern.finditer(source):
        name, body = match.group(1), match.group(2)
        def scalar(key: str) -> str:
            found = re.search(rf'^\s*{re.escape(key)}:\s*"((?:[^"\\]|\\.)*)"', body, re.MULTILINE)
            return bytes(found.group(1), "utf-8").decode("unicode_escape") if found else ""
        def array(key: str) -> list[str]:
            found = re.search(rf'^\s*{re.escape(key)}:\s*\[([\s\S]*?)\]', body, re.MULTILINE)
            return re.findall(r'"((?:[^"\\]|\\.)*)"', found.group(1)) if found else []
        row = {"division": name, "purpose": scalar("purpose"), "outcome": scalar("outcome"),
               "boundary": scalar("boundary"), "serves": array("serves"), "focus_areas": array("focusAreas")}
        if all(row[k] for k in ("purpose", "outcome", "boundary")) and row["focus_areas"]:
            rows.append(row)
    if len(rows) != 55 or len({x["division"] for x in rows}) != 55:
        raise ValueError(f"Expected 55 complete canonical domain profiles; found {len(rows)}")
    return rows

def score_subject(term: str, profile: dict[str, Any]) -> int:
    words = tokens(term)
    body = " ".join([profile["division"], profile["purpose"], profile["outcome"], *profile["focus_areas"], *profile["serves"]])
    overlap = words & tokens(body)
    aliases = ALIASES.get(profile["division"], set())
    alias_hits = words & aliases
    return len(overlap) + 3 * len(alias_hits)

def suggest_divisions(term: str, profiles: list[dict[str, Any]], limit: int = 4) -> list[dict[str, Any]]:
    scored = sorted(((score_subject(term, row), row["division"]) for row in profiles), reverse=True)
    positive = [(score, name) for score, name in scored if score > 0]
    if not positive:
        return [{"division": "DreamEducation", "score": 0, "mapping_status": "unclassified_shared_review"},
                {"division": "CommandCore", "score": 0, "mapping_status": "unclassified_shared_review"}]
    return [{"division": name, "score": score, "mapping_status": "suggested_requires_owner_review"}
            for score, name in positive[:limit]]


AGENT_CAPABILITY_CATALOG = {
    "research_and_intelligence": ["source discovery", "web research", "public-record research", "source verification", "citation management", "competitive intelligence", "document extraction", "OCR", "RAG", "knowledge graphs"],
    "software_and_platform_engineering": ["Python", "JavaScript/TypeScript", "Java", "C/C++", "SQL", "Git", "GitHub", "Docker", "Kubernetes", "Linux", "CI/CD", "API design", "testing", "observability"],
    "ai_and_data": ["PyTorch", "TensorFlow", "scikit-learn", "Hugging Face", "Jupyter", "MLflow", "Airflow", "dbt", "Spark", "DuckDB", "PostgreSQL", "vector databases", "model evaluation", "fine-tuning", "inference optimization"],
    "office_and_business_operations": ["spreadsheets", "documents", "presentations", "email", "calendar", "forms", "e-signature", "accounting", "ERP", "inventory", "procurement", "contract lifecycle"],
    "sales_and_customer_success": ["CRM", "lead enrichment", "sales engagement", "CPQ", "proposal automation", "customer support", "ticketing", "knowledge base", "call analytics"],
    "marketing_and_commerce": ["CMS", "SEO", "analytics", "tag management", "email marketing", "social publishing", "ad platforms", "e-commerce storefronts", "product feeds", "affiliate tracking", "payments", "subscription billing"],
    "design_and_media": ["Figma", "Canva", "Adobe Creative Cloud", "video editing", "audio editing", "3D/CAD", "prototyping", "accessibility testing", "digital asset management"],
    "automation_and_integration": ["workflow orchestration", "webhooks", "OAuth", "MCP servers", "RPA", "iPaaS", "message queues", "schedulers", "secrets vaults", "event-driven systems"],
    "security_and_governance": ["IAM", "SSO", "least privilege", "vulnerability scanning", "SAST/DAST", "SIEM", "DLP", "audit logging", "privacy impact assessment", "backup and recovery"],
    "delivery_and_management": ["Agile", "Scrum", "Kanban", "roadmapping", "project portfolio management", "SLA/SLO", "quality management", "risk registers", "change management"],
    "field_and_physical_operations": ["scheduling", "dispatch", "routing", "work orders", "asset maintenance", "safety checklists", "IoT/SCADA awareness", "CAD/BIM", "quality inspection"]
}
def build(profiles: list[dict[str, Any]], hf: dict[str, Any], fcc: dict[str, Any],
          onet: dict[str, Any], taxonomy: dict[str, Any], college: dict[str, Any] | None = None,
          fcc_catalog: dict[str, Any] | None = None, workforce: dict[str, Any] | None = None,
          government: dict[str, Any] | None = None) -> dict[str, Any]:
    college = college or {}
    fcc_catalog = fcc_catalog or {}
    fcc_inventory_status = fcc_catalog.get("inventory_status", "not_loaded")
    workforce = workforce or {}
    government = government or {}
    college_domains = college.get("knowledge_domains", college.get("domains", []))
    source_families = college.get("source_families", [])
    model_lane_learning_map = college.get("model_lane_learning_map", {})
    human_ai_robot_capability_taxonomy = college.get("human_ai_robot_capability_taxonomy", {})
    model_lanes = model_lane_learning_map.get("lanes", [])
    if model_lanes:
        lane_names = [row.get("division_name") for row in model_lanes]
        lane_ids = [row.get("registry_id") for row in model_lanes]
        valid_domain_ids = {row.get("id") for row in college_domains}
        valid_source_ids = {row.get("id") for row in source_families}
        if len(model_lanes) != model_lane_learning_map.get("registry_count"):
            raise ValueError("Model-lane map count does not match its declared registry count")
        if len(set(lane_names)) != len(lane_names) or len(set(lane_ids)) != len(lane_ids):
            raise ValueError("Model-lane map contains duplicate division names or registry IDs")
        for lane in model_lanes:
            unknown_domains = set(lane.get("primary_domains", []) + lane.get("supporting_domains", [])) - valid_domain_ids
            unknown_sources = set(lane.get("eligible_source_family_ids", [])) - valid_source_ids
            if unknown_domains:
                raise ValueError(f"Unknown university domains for {lane.get('division_name')}: {sorted(unknown_domains)}")
            if unknown_sources:
                raise ValueError(f"Unknown source families for {lane.get('division_name')}: {sorted(unknown_sources)}")
    academic_structure = college.get("academic_structure", {})
    instructional_model = college.get("instructional_model", {})
    names = {row["division"] for row in profiles}
    hf_terms = sorted(set(taxonomy.get("subject_terms", [])) |
                      set(hf.get("discovery", {}).get("hugging_face_subjects", [])))
    subject_rows = []
    division_hf: dict[str, list[str]] = defaultdict(list)
    for term in hf_terms:
        routes = suggest_divisions(term, profiles)
        subject_rows.append({"subject": term, "routes": routes, "mapping_status": routes[0]["mapping_status"]})
        for route in routes:
            division_hf[route["division"]].append(term)

    fcc_phases = fcc.get("study_sequence", [])
    video_tracks = fcc.get("video_learning_tracks", [])
    platform_inventory = fcc.get("official_platform_inventory", {})
    all_fcc_tracks = list(fcc.get("specialist_track_details", []))
    for certification in platform_inventory.get("core_certifications", []) + platform_inventory.get("additional_certifications", []):
        all_fcc_tracks.append({**certification, "id": certification.get("id"),
                               "related_divisions": certification.get("divisions", [])})
    fcc_rows = []
    division_fcc: dict[str, list[str]] = defaultdict(list)
    for track in all_fcc_tracks:
        related = []
        for source_division in track.get("related_divisions", []):
            if source_division in names:
                related.append(source_division)
            related.extend(FCC_DIVISION_CROSSWALK.get(str(source_division), []))
        related.extend(FCC_DIVISION_CROSSWALK.get(str(track.get("id")), []))
        related = sorted({x for x in related if x in names})
        status = "curated_crosswalk_requires_owner_review" if related else "unclassified_shared_review"
        if not related:
            related = [x for x in ("DreamEducation", "CommandCore") if x in names]
        fcc_rows.append({"track_id": track.get("id"), "name": track.get("name"),
                         "division_ids": related, "mapping_status": status,
                         "learning_outcomes": track.get("learning_outcomes", track.get("skills", [])),
                         "capstone": track.get("capstone"), "required_before_mastery": track.get("required_before_mastery", [])})
        for division in related:
            division_fcc[division].append(str(track.get("id")))

    fcc_video_rows = []
    division_fcc_categories: dict[str, list[str]] = defaultdict(list)
    for category in video_tracks:
        related = {x for x in FCC_DIVISION_CROSSWALK.get(str(category), []) if x in names}
        if not related:
            related.update(x["division"] for x in suggest_divisions(str(category), profiles) if x["score"] > 0)
        related = sorted(related)
        status = "curated_crosswalk_requires_owner_review" if related else "unclassified_shared_review"
        if not related:
            related = [x for x in ("DreamEducation", "CommandCore") if x in names]
        fcc_video_rows.append({"category": category, "division_ids": related, "mapping_status": status})
        for division in related:
            division_fcc_categories[division].append(str(category))

    fcc_videos = fcc_catalog.get("videos", []) if fcc_catalog.get("schema") == "dreamco.freecodecamp_catalog.v1" else []
    fcc_inventory = fcc_catalog.get("inventory", {}) or {}
    fcc_video_ids = [str(x.get("video_id")) for x in fcc_videos if isinstance(x, dict) and x.get("video_id")]
    if len(fcc_video_ids) != len(fcc_videos) or len(set(fcc_video_ids)) != len(fcc_video_ids):
        raise ValueError("FreeCodeCamp video catalog contains missing or duplicate video IDs")
    if fcc_catalog and fcc_catalog.get("schema") != "dreamco.freecodecamp_catalog.v1":
        raise ValueError("unsupported freeCodeCamp channel catalog schema")
    division_videos: dict[str, list[str]] = defaultdict(list)
    video_rows = []
    for video in fcc_videos:
        categories = video.get("categories") or ["other_or_unclassified"]
        routes = sorted({division for category in categories
                         for division in FCC_DIVISION_CROSSWALK.get(str(category), []) if division in names})
        status = "curated_category_crosswalk_requires_owner_review" if routes else "unclassified_shared_review"
        if not routes:
            routes = [x for x in ("DreamEducation", "CommandCore") if x in names]
        video_id = str(video["video_id"])
        row = {"video_id": video_id, "title": video.get("title"), "url": video.get("url"),
               "category_ids": categories, "division_ids": routes, "specialty_division_ids": routes,
               "mapping_status": status, "rights_status": video.get("rights_status", "review_required"),
               "learning_status": video.get("learning_status", "not_studied"),
               "study_allowed": False, "media_download_allowed": False,
               "transcript_ingestion_allowed": False, "model_training_allowed": False}
        video_rows.append(row)
        for division in routes:
            division_videos[division].append(video_id)

    division_college: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for domain in college_domains:
        domain_terms = " ".join([domain.get("id", ""), domain.get("name", ""), domain.get("scope", ""),
                                 *domain.get("tracks", [])])
        routes = suggest_divisions(domain_terms, profiles, limit=6)
        for route in routes:
            division_college[route["division"]].append({"domain_id": domain.get("id"), "name": domain.get("name"),
                "mapping_status": route["mapping_status"], "score": route["score"]})

    source_family_routes = []
    division_courses: dict[str, list[str]] = defaultdict(list)
    course_catalog = []
    course_components = college.get("academic_structure", {}).get("course_components", [
        "lecture", "source reading", "lab", "project", "quiz", "capstone"
    ])
    for domain in college_domains:
        domain_id = str(domain.get("id", "unclassified-domain"))
        domain_scope = str(domain.get("scope", domain.get("name", domain_id)))
        routes = suggest_divisions(" ".join([domain_id, domain_scope]), profiles, limit=6)
        route_names = [row["division"] for row in routes]
        for level in academic_structure.get("levels", []):
            level_id = str(level.get("level", "100"))
            course_id = f"UNI-{domain_id.upper()}-{level_id}"
            course = {
                "course_id": course_id,
                "domain_id": domain_id,
                "title": f"{domain_id.replace('-', ' ').title()} — {level.get('name', 'Course')}",
                "level": level_id,
                "level_outcome": level.get("outcome", ""),
                "domain_scope": domain_scope,
                "division_ids": route_names,
                "mapping_status": "suggested_requires_owner_review" if routes[0]["score"] else "unclassified_shared_review",
                "prerequisites": [] if level_id == "100" else [f"UNI-{domain_id.upper()}-{int(level_id)-100}"],
                "course_components": course_components,
                "required_assessments": ["diagnostic", "knowledge_checks", "sandbox_lab", "independent_project", "unseen_transfer", "capstone"],
                "capstone": f"Build and defend an original applied project demonstrating {domain_scope}.",
                "status": "course_blueprint_not_yet_authored_or_taught",
            }
            course_catalog.append(course)
            for division in route_names:
                if division in names:
                    division_courses[division].append(course_id)

    shared_core_config = college.get("shared_core", {})
    shared_core_items_for_courses = shared_core_config.get("required_for_all_divisions", []) if isinstance(shared_core_config, dict) else []
    shared_core_course_ids = []
    for core_item in shared_core_items_for_courses:
        core_id = "CORE-" + re.sub(r"[^A-Z0-9]+", "-", str(core_item).upper()).strip("-")
        shared_core_course_ids.append(core_id)
        course_catalog.append({
            "course_id": core_id,
            "domain_id": "shared-core",
            "title": str(core_item).replace("-", " ").title(),
            "level": "100",
            "level_outcome": "Shared prerequisite for every DreamCo domain division.",
            "domain_scope": str(core_item),
            "division_ids": sorted(names),
            "mapping_status": "shared_foundation_all_divisions",
            "prerequisites": [],
            "course_components": course_components,
            "required_assessments": ["diagnostic", "knowledge_checks", "sandbox_lab", "unseen_transfer"],
            "capstone": "Demonstrate the shared foundation in a division-relevant practical task.",
            "status": "course_blueprint_not_yet_authored_or_taught",
        })
        for division in names:
            division_courses[division].append(core_id)

    division_source_families: dict[str, list[str]] = defaultdict(list)
    for family in source_families:
        family_terms = " ".join([family.get("id", ""), family.get("scope", ""), family.get("source", "")])
        routes = suggest_divisions(family_terms, profiles, limit=6)
        source_family_routes.append({"source_family_id": family.get("id"), "routes": routes})
        for route in routes:
            division_source_families[route["division"]].append(str(family.get("id")))

    division_ventures: dict[str, list[str]] = defaultdict(list)
    venture_rows = []
    venture_guide_sections = college.get("occupational_venture_guide_contract", {}).get(
        "required_for_every_occupation_task_or_venture", [])
    venture_tracks = list(hf.get("entrepreneurship_tracks", [])) + list(workforce.get("training_paths", []))
    for track in venture_tracks:
        track_id = str(track.get("id", ""))
        title = str(track.get("title", track.get("name", track_id)))
        subjects = track.get("subjects", [])
        routes = suggest_divisions(" ".join([track_id, title, *subjects]), profiles, limit=6)
        route_names = [row["division"] for row in routes]
        if not route_names or routes[0]["score"] == 0:
            route_names = [x for x in ("DreamBizLaunch", "DreamSalesPro", "DreamEducation", "CommandCore") if x in names]
        venture_rows.append({
            "track_id": track_id, "title": title, "subjects": subjects, "division_ids": route_names,
            "mapping_status": "suggested_requires_owner_review",
            "teacher_model": "GPT-6", "student_model": "Buddy",
            "authoring_prompt": "buddy/bootcamp/prompts/buddy-university-teacher-authoring.md",
            "authoring_status": "not_yet_authored_by_teacher",
            "owner_designation": "user_designated_owner_pending_review",
            "source_rights_status": "review_required", "model_training_eligible": False,
            "study_path": ["market_and_customer_research", "domain_foundations_and_prerequisites",
                "software_and_tool_stack_selection", "agent_workflow_design_and_permissions",
                "offer_scope_pricing_and_unit_economics", "legal_compliance_credentials_and_insurance",
                "sales_pipeline_and_customer_acquisition", "delivery_sop_quality_and_support",
                "financial_controls_and_risk_management", "portfolio_capstone_and_independent_assessment"],
            "required_guide_sections": venture_guide_sections,
            "software_capability_categories": AGENT_CAPABILITY_CATALOG,
            "tool_research_rule": "Identify current category leaders, widely used professional tools, open-source alternatives and local/offline tools; verify official product links, current pricing, license, security and integrations before naming them.",
            "human_approval_required_for": ["external outreach", "spending", "contracts", "account changes",
                "regulated work", "government bids and grant submissions"],
            "truth_boundary": "A venture track is a curriculum plan, not a validated business, guaranteed income stream, credential or proof of operational capability."
        })
        for division in route_names:
            if division in names:
                division_ventures[division].append(track_id)

    division_tasks: dict[str, list[str]] = defaultdict(list)
    task_rows = []
    occupations = onet.get("occupations", [])
    for occupation in occupations:
        code = str(occupation.get("occupation_code", ""))
        title = str(occupation.get("occupation_title", ""))
        playbooks = {str(x.get("task_id")): x for x in occupation.get("task_playbooks", [])}
        for task in occupation.get("tasks", []):
            task_id = str(task.get("task_id", ""))
            statement = str(task.get("task", ""))
            routes = suggest_divisions(title + " " + statement, profiles)
            route_names = [x["division"] for x in routes]
            status = "suggested_requires_owner_review"
            if not route_names or routes[0]["score"] == 0:
                route_names = [x for x in ("DreamEducation", "DreamProServices", "CommandCore") if x in names]
                status = "unclassified_shared_review"
            task_ref = f"{code}:{task_id}"
            playbook = playbooks.get(task_id, {})
            brief = playbook.get("guide_authoring_brief", {})
            task_rows.append({"task_ref": task_ref, "occupation_code": code, "occupation_title": title,
                "task_id": task_id, "task": statement, "division_ids": route_names, "mapping_status": status,
                "task_specific_software_category_count": len(brief.get("software_categories_to_assess", [])),
                "software_capability_categories": brief.get("software_categories_to_assess", []),
                "agent_capability_count": len(brief.get("agent_capabilities_to_assess", [])),
                "agent_capabilities_to_assess": brief.get("agent_capabilities_to_assess", []),
                "workflow_and_knowledge_requirements": brief.get("must_explain", []),
                "detailed_guide_requirements": brief.get("must_include", []),
                "teacher_model": "GPT-6",
                "student_model": "Buddy",
                "authoring_prompt": "buddy/bootcamp/prompts/buddy-university-teacher-authoring.md",
                "owner_designation": "user_designated_owner_pending_review",
                "source_rights_status": "review_required",
                "model_training_eligible": False,
                "task_playbook_status": playbook.get("learning_summary_status", "not_yet_authored_by_teacher"),
                "commercial_pathway": playbook.get("commercial_pathway", {}),
                "commercial_pathway_status": (playbook.get("commercial_pathway") or {}).get("status", "not_provided"),
                "task_playbook_source": "versioned O*NET curriculum task_playbooks record; see source inventory"})
            for division in route_names:
                division_tasks[division].append(task_ref)

    divisions = []
    shared_core = college.get("shared_core", {})
    shared_core_items = shared_core.get("required_for_all_divisions", []) if isinstance(shared_core, dict) else []
    for profile in profiles:
        name = profile["division"]
        divisions.append({
            **profile,
            "curriculum_status": "ready_for_source_guide_assignment_not_proof_of_training",
            "shared_core": shared_core_items or ["learning-to-learn-and-source-literacy", "mathematics-and-data-literacy",
                "digital-and-computing-literacy", "communication-and-documentation", "critical-thinking-and-evidence",
                "privacy-security-and-safety", "professional-ethics-and-human-oversight", "project-management-and-quality",
                "AI-literacy-and-agent-collaboration", "research-reproducibility-and-citation"],
            "hugging_face_subjects": sorted(set(division_hf[name])),
            "freecodecamp_tracks": sorted(set(division_fcc[name])),
            "freecodecamp_video_subject_categories": sorted(set(division_fcc_categories[name])),
            "freecodecamp_specialty_video_ids": sorted(set(division_videos[name])),
            "freecodecamp_shared_catalog_access": True,
            "freecodecamp_catalog_video_count": len(fcc_videos),
            "freecodecamp_video_ids": sorted(set(division_videos[name])),
            "venture_and_workforce_tracks": sorted(set(division_ventures[name])),
            "college_domains": sorted(division_college[name], key=lambda x: (-x["score"], x["domain_id"] or "")),
            "college_course_ids": sorted(set(division_courses[name])),
            "shared_core_course_ids": sorted(shared_core_course_ids),
            "source_families": sorted(set(division_source_families[name])),
            "agent_capability_catalog": college.get("agent_capability_matrix", AGENT_CAPABILITY_CATALOG),
            "onet_task_refs": sorted(set(division_tasks[name])),
            "daily_target": {"lessons": 5, "order": ["prerequisites", "new_concept", "worked_example",
                "deliberate_practice", "retrieval_or_capstone"], "only_count_verified_guides_and_recorded_attempts": True},
            "weekly_review": {"assess_each_eligible_source": True, "include_unseen_transfer": True,
                "record_score_and_remediation": True, "mastery_requires_independent_capstone": True},
            "agentic_occupation_playbooks": {"required_sections": len(venture_guide_sections) or 26,
                "status": "generate_per_occupation_task_and_venture"},
        })

    return {
        "schema": "dreamco.buddy_university_learning_map.v1",
        "status": "generated_crosswalk_suggestions_owner_review_and_source_guides_required",
        "coverage": {
            "domain_divisions": len(divisions), "hugging_face_subject_terms": len(hf_terms),
            "hugging_face_subjects_with_suggested_routes": sum(bool(x["routes"]) for x in subject_rows),
            "freecodecamp_tracks": len(fcc_rows), "freecodecamp_certification_phases": len(fcc_phases),
            "freecodecamp_video_subject_categories": len(video_tracks),
            "freecodecamp_channel_videos": len(video_rows),
            "freecodecamp_channel_inventory_status": fcc_catalog.get("inventory_status", "not_supplied"),
            "freecodecamp_catalog_videos": len(fcc_videos),
            "freecodecamp_inventory_status": fcc_catalog.get("inventory_status", "not_loaded"),
            "college_domains": len(college_domains), "college_courses": len(course_catalog), "source_families": len(source_families),
            "model_lanes": len(model_lanes), "model_lanes_with_primary_domains": sum(bool(x.get("primary_domains")) for x in model_lanes),
            "human_ai_robot_actor_categories": len(human_ai_robot_capability_taxonomy.get("actors", [])),
            "human_ai_robot_collaboration_patterns": len(human_ai_robot_capability_taxonomy.get("collaboration_patterns", [])),
            "onet_occupations": len(occupations), "onet_task_statements": len(task_rows),
            "venture_and_workforce_tracks": len(venture_rows),
            "divisions_with_venture_tracks": sum(bool(x["venture_and_workforce_tracks"]) for x in divisions),
            "onet_tasks_with_division_routes": sum(bool(x["division_ids"]) for x in task_rows),
            "divisions_with_hf_subjects": sum(bool(x["hugging_face_subjects"]) for x in divisions),
            "divisions_with_freecodecamp_tracks": sum(bool(x["freecodecamp_tracks"]) for x in divisions),
            "divisions_with_freecodecamp_video_categories": sum(bool(x["freecodecamp_video_subject_categories"]) for x in divisions),
            "divisions_with_freecodecamp_specialty_videos": sum(bool(x["freecodecamp_specialty_video_ids"]) for x in divisions),
            "divisions_with_freecodecamp_channel_videos": sum(bool(x["freecodecamp_video_ids"]) for x in divisions),
            "divisions_with_college_domains": sum(bool(x["college_domains"]) for x in divisions),
            "divisions_with_source_families": sum(bool(x["source_families"]) for x in divisions),
            "divisions_with_onet_tasks": sum(bool(x["onet_task_refs"]) for x in divisions)
        },
        "source_inventory": {
            "hugging_face": {"source": "live Hub model, dataset and Space task/tag taxonomies where supported, plus configured seeds",
                "subject_terms": len(hf_terms), "boundary": "bounded discovery is not an exhaustive inventory of every Hub artifact or discipline"},
            "freecodecamp": {"source": "official curriculum roadmap and channel catalog",
                "tracks": len(fcc_rows), "certification_phases": fcc_phases, "video_subject_categories": video_tracks,
                "official_platform_inventory": platform_inventory,
                "official_video_inventory_status": fcc.get("scope", {}).get("coverage_status", "not_provided"),
                "catalog_inventory_status": fcc_catalog.get("inventory_status", "not_loaded"),
                "catalog_video_count": len(fcc_videos),
                "catalog_expected_entry_count": fcc_inventory.get("expected_entry_count"),
                "boundary": "roadmap and observed catalog are not proof that every source guide exists or every video has been studied"},
            "onet": {"source": onet.get("source", {}), "occupations": len(occupations), "tasks": len(task_rows),
                "boundary": onet.get("inventory", {}).get("coverage_warning", "source coverage not independently established")}
        },
        "hugging_face_subject_routes": subject_rows,
        "freecodecamp_track_routes": fcc_rows,
        "freecodecamp_certification_phases": fcc_phases,
        "freecodecamp_video_subject_categories": video_tracks,
        "freecodecamp_video_inventory": {"status": fcc_inventory_status, "inventory_evidence": fcc_inventory,
            "video_count": len(fcc_videos), "video_routes": video_rows},
        "freecodecamp_video_category_routes": fcc_video_rows,
        "freecodecamp_video_routes": video_rows,
        "freecodecamp_channel_video_routes": video_rows,
        "academic_structure": academic_structure,
        "instructional_model": instructional_model,
        "college_course_catalog": course_catalog,
        "college_domain_routes": [{"domain_id": x.get("id"), "name": x.get("name"), "scope": x.get("scope"),
            "routes": suggest_divisions(" ".join([x.get("id", ""), x.get("name", ""), x.get("scope", ""),
                *x.get("tracks", [])]), profiles, limit=6)} for x in college_domains],
        "university_curriculum": {"title": college.get("title"), "knowledge_domains": college_domains,
            "shared_core": shared_core, "academic_structure": academic_structure,
            "instructional_model": instructional_model, "scope_policy": college.get("scope_policy", {}),
            "world_class_benchmark_framework": college.get("world_class_benchmark_framework", {}),
            "knowledge_expansion_protocol": college.get("knowledge_expansion_protocol", {}),
            "parallel_learning_policy": college.get("parallel_learning_policy", {}),
            "model_lane_learning_map": model_lane_learning_map,
            "human_ai_robot_capability_taxonomy": human_ai_robot_capability_taxonomy},
        "model_lane_learning_map": model_lane_learning_map,
        "human_ai_robot_capability_taxonomy": human_ai_robot_capability_taxonomy,
        "source_family_routes": source_family_routes,
        "agent_capability_catalog": college.get("agent_capability_matrix", AGENT_CAPABILITY_CATALOG),
        "onet_task_routes": task_rows,
        "venture_and_workforce_tracks": venture_rows,
        "government_and_community_curriculum": {"official_sources": government.get("official_sources", []),
            "procurement_pipeline": government.get("procurement_pipeline", []),
            "grant_pipeline": government.get("grant_pipeline", []),
            "program_eligibility_rules": government.get("program_eligibility_rules", []),
            "community_delivery_models": government.get("community_delivery_models", []),
            "benefit_protections": government.get("benefit_protections", {}),
            "contracting_reality": government.get("contracting_reality", {})},
        "divisions": divisions,
        "unclassified_subjects": [x for x in subject_rows if x["mapping_status"] == "unclassified_shared_review"],
        "mapping_policy": {"all_algorithmic_routes_are_suggestions": True,
            "owner_approval_required_before_domain_specific_promotion": True,
            "unknown_topics_stay_in_shared_review_queue": True},
        "training_policy": {"five_lessons_per_day_target_per_division": True, "weekly_assessment_per_eligible_source": True,
            "study_and_retrieval_are_not_weight_training": True, "no_weight_training_without_asset_level_permission": True},
        "truth_boundary": "This artifact maps source inventories and learning routes. It does not prove a source guide exists, Buddy studied it, Buddy changed model weights, or a division achieved mastery."
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--division-source", required=True)
    parser.add_argument("--huggingface-taxonomy", required=True)
    parser.add_argument("--bootcamp-config", required=True)
    parser.add_argument("--freecodecamp-roadmap", required=True)
    parser.add_argument("--onet-curricula", required=True)
    parser.add_argument("--university-curriculum", required=True)
    parser.add_argument("--freecodecamp-catalog")
    parser.add_argument("--workforce-curriculum", required=True)
    parser.add_argument("--government-curriculum", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    read = lambda value: json.loads(Path(value).read_text(encoding="utf-8"))
    profiles = division_profiles(Path(args.division_source).read_text(encoding="utf-8"))
    fcc_catalog = read(args.freecodecamp_catalog) if args.freecodecamp_catalog else None
    result = build(profiles, read(args.huggingface_taxonomy), read(args.freecodecamp_roadmap),
                   read(args.onet_curricula), read(args.bootcamp_config), read(args.university_curriculum),
                   fcc_catalog, read(args.workforce_curriculum), read(args.government_curriculum))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "buddy-university-learning-map.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    lines = ["# DreamCo Buddy University learning map", "",
             f"- Domain divisions: {result['coverage']['domain_divisions']}",
             f"- Hugging Face subject tags: {result['coverage']['hugging_face_subject_terms']}",
             f"- freeCodeCamp specialist tracks: {result['coverage']['freecodecamp_tracks']}",
             f"- freeCodeCamp certification phases: {result['coverage']['freecodecamp_certification_phases']}",
             f"- freeCodeCamp video subject categories: {result['coverage']['freecodecamp_video_subject_categories']}",
             f"- O*NET occupations: {result['coverage']['onet_occupations']}",
             f"- O*NET tasks: {result['coverage']['onet_task_statements']}", "",
             "Mappings are suggestions pending owner review. Source discovery is not guide creation, study, training or mastery."]
    (out / "buddy-university-learning-map.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(result["coverage"], indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
