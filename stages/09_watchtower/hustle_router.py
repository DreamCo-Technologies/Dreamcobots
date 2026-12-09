"""Governed four-actor hustle planning for legitimate, evidence-backed income work.

This module plans and records work only. It never contacts prospects, spends money,
publishes content, places bids, creates accounts, or performs physical actions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
import re
from typing import Any, Literal
from urllib.parse import urlparse

Actor = Literal["ai", "software", "robot", "human"]
Status = Literal["rejected", "insufficient_evidence", "review_required"]
ACTORS = frozenset({"ai", "software", "robot", "human"})

# Explicitly reject inherently deceptive or recruitment-dependent business models.
HARD_BLOCK_PATTERNS = (
    r"\bponzi\b", r"\bpyramid scheme\b", r"\bchain letter\b",
    r"\bfake reviews?\b", r"\bguaranteed (?:returns?|profits?|income)\b",
    r"\brisk[- ]free (?:profit|returns?)\b", r"\bpay to unlock (?:a )?job\b",
    r"\bunsolicited spam\b", r"\bcredential harvesting\b",
    r"\btraffic (?:botting|fraud)\b", r"\bclick fraud\b",
)
SUSPICIOUS_PATTERNS = (
    r"\bget rich quick\b", r"\bpassive income guaranteed\b",
    r"\bno work required\b", r"\bsecret system\b",
    r"\bcrypto signals?\b", r"\bforex signals?\b",
)

# Categories are templates, not claims that an opportunity is suitable or profitable.
TASK_TEMPLATES: dict[str, tuple[tuple[str, Actor, str], ...]] = {
    "b2b_services": (
        ("Research target market, customer needs, and competing offers", "ai", "Use public, permitted sources and retain source URLs."),
        ("Identify and deduplicate business prospects", "software", "Respect directory terms, privacy law, rate limits, and opt-outs."),
        ("Prepare a sample audit, prototype, or proposal", "ai", "Draft locally; verify every factual claim and asset license."),
        ("Review scope, pricing, and proposal; approve any contact", "human", "No external outreach before exact-action approval."),
        ("Deliver service and confirm acceptance", "human", "Human remains accountable for client commitments."),
    ),
    "software_automation": (
        ("Map the client's workflow and acceptance criteria", "ai", "Do not ingest secrets or unnecessary personal data."),
        ("Build and test a scoped prototype", "software", "Use sandbox fixtures, least privilege, and rollback."),
        ("Document security, support, and operating costs", "ai", "Disclose limitations and ongoing dependencies."),
        ("Approve deployment, contract, and price", "human", "Human signs and authorizes customer-facing commitments."),
        ("Deploy within approved scope", "software", "Requires configured credentials, spending caps, and explicit release approval."),
    ),
    "deal_arbitrage": (
        ("Verify listing provenance, condition, restrictions, and comparable prices", "ai", "A listing price is not proof of market value or resale demand."),
        ("Track prices, fees, shipping, taxes, and inventory changes", "software", "Use permitted feeds/APIs; no checkout or bidding."),
        ("Inspect, test, photograph, and fulfill inventory", "human", "Use a robot only after hardware and safety verification."),
        ("Approve purchase or bid after downside review", "human", "No purchase, deposit, or bid is automated."),
    ),
    "digital_media": (
        ("Research audience and develop original creative concepts", "ai", "Respect copyright, publicity, voice, and likeness rights."),
        ("Generate/edit licensed assets and production drafts", "ai", "Use consented voices and properly licensed assets."),
        ("Render, transcode, schedule drafts, and track metrics", "software", "Publishing remains disabled until approval."),
        ("Review rights, brand claims, and publish/distribute", "human", "Human approves publication and commercial representations."),
    ),
    "research_data": (
        ("Define research question, source coverage, and methodology", "ai", "Distinguish facts, estimates, and missing data."),
        ("Collect and normalize permitted public data", "software", "Honor source terms, privacy, copyright, and rate limits."),
        ("Validate findings and prepare report", "ai", "Keep citations, timestamps, and reproducible calculations."),
        ("Review accuracy, license, and commercial use", "human", "Human approves sale, distribution, and client claims."),
    ),
    "general": (
        ("Research demand, customer problem, and competitors", "ai", "Use evidence and label assumptions."),
        ("Model costs, time, pricing, and downside scenarios", "ai", "Do not promise revenue or conversion rates."),
        ("Build a local prototype or repeatable workflow", "software", "Sandbox first; credentials and spend caps are required."),
        ("Review offer, legal duties, and external actions", "human", "Human retains legal and financial authority."),
    ),
}

@dataclass(frozen=True)
class HustleStep:
    step_id: str
    description: str
    actor: Actor
    requires_human_approval: bool
    estimated_cost_usd: float = 0.0
    notes: str = ""

@dataclass
class HustlePlan:
    opportunity_id: str
    title: str
    category: str
    status: Status
    legitimate: bool | None
    rejection_reasons: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    operational_constraints: list[str] = field(default_factory=list)
    evidence_urls: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    economics: dict[str, float | None] = field(default_factory=dict)
    zero_budget_first: bool = False
    steps: list[HustleStep] = field(default_factory=list)
    external_actions_enabled: bool = False
    spending_enabled: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    evidence_sha256: str = ""

    def finalize_hash(self) -> str:
        payload = {
            "opportunity_id": self.opportunity_id, "title": self.title,
            "category": self.category, "status": self.status,
            "legitimate": self.legitimate, "rejection_reasons": self.rejection_reasons,
            "risk_flags": self.risk_flags, "operational_constraints": self.operational_constraints,
            "evidence_urls": self.evidence_urls,
            "assumptions": self.assumptions, "economics": self.economics,
            "zero_budget_first": self.zero_budget_first,
            "steps": [asdict(step) for step in self.steps],
            "external_actions_enabled": self.external_actions_enabled,
            "spending_enabled": self.spending_enabled,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        self.evidence_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return self.evidence_sha256

class BuddyHustleRouter:
    """Create fail-closed plans; never execute an opportunity."""

    def screen_opportunity(self, title: str, pitch: str, controls: dict[str, Any]) -> tuple[list[str], list[str]]:
        text = f"{title} {pitch}".casefold()
        blocked = [pattern for pattern in HARD_BLOCK_PATTERNS if re.search(pattern, text)]
        if re.search(r"\bmlm\b", text):
            blocked.append("multi-level marketing scheme")
        if re.search(r"\bunsolicited\b.*\b(?:crypto|forex)\b.*\bsignals?\b", text):
            blocked.append("unsolicited crypto/forex signal scheme")
        flags = [pattern for pattern in SUSPICIOUS_PATTERNS if re.search(pattern, text)]
        if controls.get("recruitment_compensation") is True:
            blocked.append("income depends on recruiting participants")
        if controls.get("deceptive_or_fake_engagement") is True:
            blocked.append("deceptive engagement or fake reviews")
        if controls.get("unauthorized_data_collection") is True:
            blocked.append("unauthorized collection or misuse of data")
        if controls.get("known_terms_of_service_violation") is True:
            blocked.append("known platform or source terms-of-service violation")
        if controls.get("copyright_or_likeness_violation") is True:
            blocked.append("unlicensed copyright, voice, or likeness use")
        if controls.get("terms_of_service_reviewed") is False:
            flags.append("platform or source terms not reviewed")
        if controls.get("required_license_verified") is False:
            flags.append("required license not verified")
        if controls.get("business_identity_verified") is not True:
            flags.append("business identity not verified")
        if controls.get("customer_demand_evidence") is not True:
            flags.append("customer demand not evidenced")
        if controls.get("rights_and_permissions_verified") is not True:
            flags.append("rights or permissions not verified")
        if controls.get("source_evidence_verified") is not True:
            flags.append("source evidence not verified")
        return blocked, flags

    @staticmethod
    def _valid_evidence_urls(urls: list[str]) -> list[str]:
        if not isinstance(urls, list):
            raise ValueError("evidence_urls must be a list")
        valid = []
        for url in urls:
            if not isinstance(url, str):
                raise ValueError("Each evidence URL must be a string")
            parsed = urlparse(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("Evidence URLs must be credential-free HTTPS URLs")
            valid.append(url)
        return valid

    @staticmethod
    def _economics(data: dict[str, Any]) -> tuple[dict[str, float | None], list[str]]:
        fields = ("expected_revenue_usd", "startup_cost_usd", "variable_cost_usd",
                  "platform_fees_usd", "hours_required")
        values: dict[str, float | None] = {}
        missing = []
        for key in fields:
            value = data.get(key)
            if value is None:
                values[key] = None
                missing.append(key)
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
                raise ValueError(f"{key} must be a finite non-negative number")
            values[key] = float(value)
        if values["hours_required"] == 0:
            raise ValueError("hours_required must be greater than zero when supplied")
        if not missing:
            revenue = values["expected_revenue_usd"]
            costs = values["startup_cost_usd"] + values["variable_cost_usd"] + values["platform_fees_usd"]
            net = round(revenue - costs, 2)
            values["total_cost_usd"] = round(costs, 2)
            values["estimated_net_usd"] = net
            values["estimated_net_hourly_usd"] = round(net / values["hours_required"], 2)
            values["roi_percent"] = round((net / values["startup_cost_usd"]) * 100, 2) if values["startup_cost_usd"] > 0 else None
            values["break_even_revenue_usd"] = round(costs, 2)
        else:
            values["total_cost_usd"] = None
            values["estimated_net_usd"] = None
            values["estimated_net_hourly_usd"] = None
            values["roi_percent"] = None
            values["break_even_revenue_usd"] = None
        return values, missing

    def build_execution_plan(
        self, *, opportunity_id: str, title: str, category: str, pitch: str,
        evidence_urls: list[str] | None = None, controls: dict[str, Any] | None = None,
        economics: dict[str, Any] | None = None, budget_usd: float | None = 0.0,
        needs_physical_labor: bool = False, robot_registered: bool = False,
        robot_safety_verified: bool = False, software_credentials_configured: bool = False,
        software_spending_cap_usd: float = 0.0,
    ) -> HustlePlan:
        for name, value in (("opportunity_id", opportunity_id), ("title", title), ("category", category), ("pitch", pitch)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} is required")
        if budget_usd is not None and (isinstance(budget_usd, bool) or not isinstance(budget_usd, (int, float)) or not math.isfinite(float(budget_usd)) or budget_usd < 0):
            raise ValueError("budget_usd must be null or a finite non-negative number")
        if isinstance(software_spending_cap_usd, bool) or not isinstance(software_spending_cap_usd, (int, float)) or not math.isfinite(float(software_spending_cap_usd)) or software_spending_cap_usd < 0:
            raise ValueError("software_spending_cap_usd must be finite and non-negative")
        controls = controls or {}
        evidence = self._valid_evidence_urls(evidence_urls or [])
        blocked, flags = self.screen_opportunity(title, pitch, controls)
        econ, missing = self._economics(economics or {})
        assumptions = [f"Missing unit-economics input: {key}" for key in missing]
        if not evidence:
            flags.append("no_source_evidence_urls")
        operational: list[str] = []
        if needs_physical_labor and not (robot_registered and robot_safety_verified):
            operational.append("physical work assigned to a human; robot hardware/safety not verified")
        if robot_registered and not robot_safety_verified:
            operational.append("robot safety envelope and emergency stop not verified")
        if not software_credentials_configured:
            operational.append("no scoped software credentials configured; local/offline work only")
        if software_spending_cap_usd <= 0:
            operational.append("software spending cap is zero; paid APIs and services disabled")
        if budget_usd == 0:
            assumptions.append("Zero-budget-first mode: prefer free tiers, open source, local compute, and no-cost public support.")
        if budget_usd is None:
            assumptions.append("Budget unknown; no paid route should be recommended until the user sets a limit.")

        if blocked:
            status: Status = "rejected"
            legitimate: bool | None = False
        elif flags or missing or controls.get("source_evidence_verified") is not True or controls.get("business_identity_verified") is not True:
            status = "insufficient_evidence"
            legitimate = None
        else:
            status = "review_required"
            legitimate = True

        steps: list[HustleStep] = []
        if status != "rejected":
            template = TASK_TEMPLATES.get(category, TASK_TEMPLATES["general"])
            for index, (description, actor, notes) in enumerate(template, start=1):
                assigned: Actor = actor
                approval = actor == "human"
                if actor == "software" and not software_credentials_configured:
                    notes += " Credentials are not configured; retain as a local dry-run task."
                if actor == "software" and software_spending_cap_usd <= 0:
                    notes += " Paid execution is disabled by the zero spending cap."
                if actor == "robot" and not (robot_registered and robot_safety_verified):
                    assigned = "human"
                    approval = True
                    notes += " Robot requirements are unverified; human execution only."
                steps.append(HustleStep(
                    step_id=f"STEP-{index:02d}", description=description, actor=assigned,
                    requires_human_approval=approval, estimated_cost_usd=0.0, notes=notes,
                ))
            if needs_physical_labor:
                robot_ready = robot_registered and robot_safety_verified
                steps.append(HustleStep(
                    step_id=f"STEP-{len(steps)+1:02d}",
                    description=("Perform bounded physical handling, inspection, scanning, or fulfillment"
                                 if robot_ready else "Perform physical inspection, fulfillment, or client delivery"),
                    actor="robot" if robot_ready else "human",
                    requires_human_approval=True,
                    notes=("Requires verified task-specific safety envelope, emergency stop, and on-site operator supervision."
                           if robot_ready else "No verified robot capability is registered; assign physical work to a human."),
                ))
        plan = HustlePlan(
            opportunity_id=opportunity_id, title=title, category=category,
            status=status, legitimate=legitimate, rejection_reasons=blocked,
            risk_flags=flags, operational_constraints=operational,
            evidence_urls=evidence, assumptions=assumptions,
            economics=econ, zero_budget_first=(budget_usd == 0),
            steps=steps, external_actions_enabled=False, spending_enabled=False,
        )
        plan.finalize_hash()
        return plan
