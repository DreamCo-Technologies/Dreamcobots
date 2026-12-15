"""Async specialist-agent dispatcher that extends the existing Stage 09 Watchtower.

Watchtower remains the canonical opportunity router, scheduler integration point,
SQLite evidence ledger and Command Center projection. This package adds specialist
agents and R&D workflows; it does not create a second scheduler or ledger.
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from typing import Any

from .agents import BuilderAgent, RDSynthesizer, RiskComplianceGatekeeper, ScoutAgent
from .contracts import Mode, Opportunity, WorkStatus
from .risk_gate import RiskGate


def _load_watchtower_module(module_name: str, filename: str):
    cached = sys.modules.get(module_name)
    if cached is not None:
        return cached
    path = Path(__file__).resolve().parents[2] / "stages" / "09_watchtower" / filename
    spec = spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("canonical Watchtower module could not be loaded: " + filename)
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _watchtower_types():
    router_module = _load_watchtower_module("dreamco_hustler_watchtower_router", "hustle_router.py")
    ledger_module = _load_watchtower_module("dreamco_hustler_watchtower_ledger", "opportunity_engine.py")
    return router_module.BuddyHustleRouter, ledger_module.OpportunityLedger


class BuddyHustlerAgentDispatcher:
    """Dispatch specialist agents through the canonical Watchtower lanes and ledger."""

    def __init__(self, ledger=None, risk_gate: RiskGate | None = None):
        router_type, ledger_type = _watchtower_types()
        self.ledger = ledger or ledger_type()
        if not isinstance(self.ledger, ledger_type):
            raise TypeError("ledger must be the canonical Watchtower OpportunityLedger")
        self.revenue_router = router_type()
        self.scout = ScoutAgent()
        self.builder = BuilderAgent()
        self.rd = RDSynthesizer()
        self.gatekeeper = RiskComplianceGatekeeper(risk_gate or RiskGate())

    async def dispatch_revenue(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        if not isinstance(opportunities, list) or len(opportunities) > 100:
            raise ValueError("opportunities must be a list of at most 100 items")
        if any(item.mode != Mode.AUTONOMOUS_REVENUE for item in opportunities):
            raise ValueError("opportunity mode does not match revenue dispatch")
        return await asyncio.to_thread(self._dispatch_revenue_sync, opportunities)

    def _dispatch_revenue_sync(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        rows = []
        for item in opportunities:
            self.scout.score(item)
            controls = dict(item.controls)
            commercial_rights_ok = bool(item.evidence) and all(
                ref.rights_status in {"VERIFIED", "APPROVED_FOR_COMMERCIAL_USE"}
                for ref in item.evidence
            )
            controls["rights_and_permissions_verified"] = (
                controls.get("rights_and_permissions_verified") is True and commercial_rights_ok
            )
            plan = self.revenue_router.build_execution_plan(
                opportunity_id=item.opportunity_id, title=item.title, category=item.category,
                pitch=item.problem + "\n\n" + item.proposed_value,
                evidence_urls=[row.url for row in item.evidence], controls=controls,
                economics=item.economics, budget_usd=item.budget_usd,
                software_credentials_configured=False, software_spending_cap_usd=0.0,
            )
            plan_data = asdict(plan)
            receipt_id = self.ledger.record_receipt("hustles", plan_data)
            item.status = (WorkStatus.READY_FOR_REVIEW
                           if plan.status == "review_required" and plan.legitimate is True
                           else WorkStatus.NEEDS_EVIDENCE)
            spec = self.builder.build_spec(item)
            rows.append({"opportunity_id": item.opportunity_id, "watchtower_plan": plan_data,
                         "receipt_id": receipt_id, "builder_spec": spec})
        complete = bool(rows) and all(row["watchtower_plan"]["status"] == "review_required" for row in rows)
        return {"mode": Mode.AUTONOMOUS_REVENUE.value,
                "status": "STAGED_FOR_REVIEW" if complete else "STAGED_WITH_EVIDENCE_GAPS",
                "canonical_router": "stages/09_watchtower/hustle_router.py",
                "canonical_ledger": "stages/09_watchtower/opportunity_engine.py",
                "opportunity_count": len(rows), "results": rows,
                "external_side_effects": False, "spending_enabled": False}

    async def dispatch_rd(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        if not isinstance(opportunities, list) or len(opportunities) > 100:
            raise ValueError("opportunities must be a list of at most 100 items")
        if any(item.mode != Mode.RND_INVENTION for item in opportunities):
            raise ValueError("opportunity mode does not match R&D dispatch")
        return await asyncio.to_thread(self._dispatch_rd_sync, opportunities)

    def _dispatch_rd_sync(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        rows = []
        for item in opportunities:
            self.scout.score(item)
            finding_keys = {(str(row.get("source_id")), str(row.get("record_id")))
                            for row in item.findings if isinstance(row, dict)}
            evidence_keys = {(row.source_id, row.record_id) for row in item.evidence}
            if len(item.findings) < 2 or not finding_keys or not finding_keys.issubset(evidence_keys):
                hypothesis = {"status": "NEEDS_EVIDENCE",
                              "reason": "two_findings_with_matching_source_evidence_refs_required",
                              "clinical_or_product_claim_authorized": False,
                              "patentability_or_novelty_established": False}
            else:
                hypothesis = self.rd.synthesize(item.problem, item.findings)
            receipt_id = self.ledger.record_receipt("inventor_support", {
                "opportunity_id": item.opportunity_id, "title": item.title,
                "hypothesis_record": hypothesis, "source_evidence": [asdict(ref) for ref in item.evidence],
            })
            if hypothesis["status"] == "HYPOTHESIS_ONLY" and len(evidence_keys) >= 2:
                item.status = WorkStatus.READY_FOR_REVIEW
            else:
                item.status = WorkStatus.NEEDS_EVIDENCE
            spec = self.builder.build_spec(item)
            rows.append({"opportunity_id": item.opportunity_id, "hypothesis": hypothesis,
                         "receipt_id": receipt_id, "builder_spec": spec})
        ready = bool(rows) and all(row["hypothesis"]["status"] == "HYPOTHESIS_ONLY" for row in rows)
        return {"mode": Mode.RND_INVENTION.value,
                "status": "HYPOTHESES_STAGED_FOR_REVIEW" if ready else "STAGED_WITH_EVIDENCE_GAPS",
                "canonical_router": "stages/09_watchtower/opportunity_engine.py",
                "opportunity_count": len(rows), "results": rows,
                "external_side_effects": False, "clinical_claims_authorized": False,
                "patentability_established": False}
