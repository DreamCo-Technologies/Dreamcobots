"""Async specialist-agent dispatcher that extends the existing Stage 09 Watchtower.

Watchtower remains the canonical opportunity router, scheduler integration point,
SQLite evidence ledger and Command Center projection. This package adds specialist
agents and R&D workflows; it does not create a second scheduler or ledger.
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict
from importlib import import_module
from typing import Any

from .agents import BuilderAgent, RDSynthesizer, RiskComplianceGatekeeper, ScoutAgent
from .contracts import Mode, Opportunity, WorkStatus
from .risk_gate import RiskGate


def _watchtower_types():
    router_module = import_module("stages.09_watchtower.hustle_router")
    ledger_module = import_module("stages.09_watchtower.opportunity_engine")
    return router_module.BuddyHustleRouter, ledger_module.OpportunityLedger


class BuddyHustlerAgentDispatcher:
    """Dispatch agent work through the canonical Watchtower lane and evidence store."""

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
            plan = self.revenue_router.build_execution_plan(
                opportunity_id=item.opportunity_id,
                title=item.title,
                category=item.category,
                pitch=item.problem + "\n\n" + item.proposed_value,
                evidence_urls=[row.url for row in item.evidence],
                controls=item.controls,
                economics=item.economics,
                budget_usd=item.budget_usd,
                software_credentials_configured=False,
                software_spending_cap_usd=0.0,
            )
            plan_data = asdict(plan)
            receipt_id = self.ledger.record_receipt("hustles", plan_data)
            item.status = (WorkStatus.READY_FOR_REVIEW
                           if plan.status == "review_required" and plan.legitimate is True
                           else WorkStatus.NEEDS_EVIDENCE)
            spec = self.builder.build_spec(item)
            rows.append({"opportunity_id": item.opportunity_id, "watchtower_plan": plan_data,
                         "receipt_id": receipt_id, "builder_spec": spec})
        complete = all(row["watchtower_plan"]["status"] == "review_required" for row in rows)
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
            if len(item.findings) < 2:
                hypothesis = {"status": "NEEDS_EVIDENCE",
                              "reason": "at_least_two_source_linked_findings_required",
                              "clinical_or_product_claim_authorized": False,
                              "patentability_or_novelty_established": False}
            else:
                hypothesis = self.rd.synthesize(item.problem, item.findings)
            receipt_id = self.ledger.record_receipt("inventor_support", {
                "opportunity_id": item.opportunity_id, "title": item.title,
                "hypothesis_record": hypothesis, "source_evidence": [asdict(ref) for ref in item.evidence],
            })
            if hypothesis["status"] == "HYPOTHESIS_ONLY" and item.evidence:
                item.status = WorkStatus.READY_FOR_REVIEW
            else:
                item.status = WorkStatus.NEEDS_EVIDENCE
            spec = self.builder.build_spec(item)
            rows.append({"opportunity_id": item.opportunity_id, "hypothesis": hypothesis,
                         "receipt_id": receipt_id, "builder_spec": spec})
        ready = all(row["hypothesis"]["status"] == "HYPOTHESIS_ONLY" for row in rows)
        return {"mode": Mode.RND_INVENTION.value,
                "status": "HYPOTHESES_STAGED_FOR_REVIEW" if ready else "STAGED_WITH_EVIDENCE_GAPS",
                "canonical_router": "stages/09_watchtower/opportunity_engine.py",
                "opportunity_count": len(rows), "results": rows,
                "external_side_effects": False, "clinical_claims_authorized": False,
                "patentability_established": False}
