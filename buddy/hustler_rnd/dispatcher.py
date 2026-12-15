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
from typing import Any, Callable

from .agents import BuilderAgent, RDSynthesizer, RiskComplianceGatekeeper, ScoutAgent
from .commerce_pipeline import CommercePipeline
from .collaboration import (
    activate_collaboration_plan as _activate_collaboration_plan,
    calculate_net_distribution as _calculate_net_distribution,
    create_collaboration_plan as _create_collaboration_plan,
)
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

    def __init__(
        self, ledger=None, risk_gate: RiskGate | None = None, *,
        rights_verifier: Callable[[Any, str], bool] | None = None,
        rd_synthesizer: RDSynthesizer | None = None,
        bio_agent: Any = None,
        collaboration_participant_verifier: Callable[[dict[str, Any]], bool] | None = None,
        collaboration_scope_verifier: Callable[[str, str], bool] | None = None,
        collaboration_consent_verifier: Callable[[dict[str, Any], str, str], bool] | None = None,
        collaboration_agreement_verifier: Callable[[str, str, list[str]], bool] | None = None,
    ):
        router_type, ledger_type = _watchtower_types()
        self.ledger = ledger or ledger_type()
        if not isinstance(self.ledger, ledger_type):
            raise TypeError("ledger must be the canonical Watchtower OpportunityLedger")
        self.revenue_router = router_type()
        self.scout = ScoutAgent(rights_verifier=rights_verifier)
        self.builder = BuilderAgent()
        self.rd = rd_synthesizer or RDSynthesizer()
        self.bio_agent = bio_agent
        self.risk_gate = risk_gate or RiskGate()
        self.commerce = CommercePipeline(risk_gate=self.risk_gate)
        self.gatekeeper = RiskComplianceGatekeeper(self.risk_gate)
        self._collaboration_participant_verifier = collaboration_participant_verifier
        self._collaboration_scope_verifier = collaboration_scope_verifier
        self._collaboration_consent_verifier = collaboration_consent_verifier
        self._collaboration_agreement_verifier = collaboration_agreement_verifier

    def create_collaboration_plan(
        self, *, opportunity_id: str, owner_id: str, tasks: list[dict[str, Any]],
        collaborators: list[dict[str, Any]] | None = None,
        revenue_share_bps: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        """Prepare a Buddy-first team plan; collaborator verification is host-injected."""
        return _create_collaboration_plan(
            opportunity_id=opportunity_id, owner_id=owner_id, tasks=tasks,
            collaborators=collaborators, revenue_share_bps=revenue_share_bps,
            participant_verifier=self._collaboration_participant_verifier,
            scope_verifier=self._collaboration_scope_verifier,
        )

    def activate_collaboration_plan(self, plan: dict[str, Any], acceptances: list[dict[str, Any]],
                                    *, agreement_reference: str) -> dict[str, Any]:
        """Require host-verifiable participant signatures and written agreement evidence."""
        return _activate_collaboration_plan(
            plan, acceptances,
            consent_verifier=self._collaboration_consent_verifier,
            agreement_reference=agreement_reference,
            agreement_verifier=self._collaboration_agreement_verifier,
        )

    @staticmethod
    def calculate_collaboration_distribution(**kwargs: Any) -> dict[str, Any]:
        """Return accounting-only revenue split arithmetic; no payout is possible here."""
        return _calculate_net_distribution(**kwargs)

    async def dispatch_revenue(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        if not isinstance(opportunities, list) or len(opportunities) > 100:
            raise ValueError("opportunities must be a list of at most 100 items")
        if any(not isinstance(item, Opportunity) or item.mode != Mode.AUTONOMOUS_REVENUE for item in opportunities):
            raise ValueError("every opportunity must be a revenue-mode Opportunity")
        return await asyncio.to_thread(self._dispatch_revenue_sync, opportunities)

    def _dispatch_revenue_sync(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        rows = []
        for item in opportunities:
            item.validate()
            risk_review = self.gatekeeper.review({
                "action_type": "pricing_analysis", "opportunity_id": item.opportunity_id,
                "external_side_effects": False,
            })
            if not risk_review["allowed"]:
                rows.append({"opportunity_id": item.opportunity_id, "status": "BLOCKED_BY_RISK_GATE",
                             "risk_review": risk_review, "external_side_effects": False})
                continue
            if item.category.strip().lower() in {"commerce", "ecommerce", "e-commerce", "shopping", "product_arbitrage"}:
                commerce_result = self._stage_commerce(item)
                commerce_result["risk_review"] = risk_review
                rows.append(commerce_result)
                continue
            self.scout.score(item)
            controls = dict(item.controls)
            commercial_rights_ok = item.status == WorkStatus.READY_FOR_REVIEW and bool(item.evidence) and all(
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
                economics=item.economics, budget_usd=item.budget_usd if item.budget_usd is not None else 0.0,
                software_credentials_configured=False, software_spending_cap_usd=0.0,
            )
            plan_data = asdict(plan)
            receipt_id = self.ledger.record_receipt("hustles", plan_data)
            item.status = (WorkStatus.READY_FOR_REVIEW
                           if plan.status == "review_required" and plan.legitimate is True
                           else WorkStatus.NEEDS_EVIDENCE)
            spec = self.builder.build_spec(item)
            rows.append({"opportunity_id": item.opportunity_id, "watchtower_plan": plan_data,
                         "receipt_id": receipt_id, "builder_spec": spec, "risk_review": risk_review})
        complete = bool(rows) and all(
            row.get("watchtower_plan", {}).get("status") == "review_required"
            or row.get("shopping_record", {}).get("status") == "LOCAL_DRAFT_NOT_PUBLISHED"
            for row in rows
        )
        return {"mode": Mode.AUTONOMOUS_REVENUE.value,
                "status": "STAGED_FOR_REVIEW" if complete else "STAGED_WITH_EVIDENCE_GAPS",
                "canonical_router": "stages/09_watchtower/hustle_router.py",
                "canonical_ledger": "stages/09_watchtower/opportunity_engine.py",
                "opportunity_count": len(rows), "results": rows,
                "external_side_effects": False, "spending_enabled": False}

    def _stage_commerce(self, item: Opportunity) -> dict[str, Any]:
        risk_review = self.gatekeeper.review({
            "action_type": "product_page_draft", "opportunity_id": item.opportunity_id,
            "external_side_effects": False,
        })
        if not risk_review["allowed"]:
            return {"opportunity_id": item.opportunity_id, "shopping_record": {
                "status": "BLOCKED_BY_RISK_GATE", "external_side_effects": False},
                "risk_review": risk_review}
        self.scout.score(item)
        rights_ok = item.status == WorkStatus.READY_FOR_REVIEW and bool(item.evidence) and all(
            ref.rights_status in {"VERIFIED", "APPROVED_FOR_COMMERCIAL_USE"}
            for ref in item.evidence
        )
        if not rights_ok:
            staged = {"status": "NEEDS_EVIDENCE",
                      "reason": "commercial_source_rights_and_evidence_required",
                      "opportunity_id": item.opportunity_id,
                      "external_side_effects": False}
        else:
            draft = self.commerce.build_product_page_draft(
                product_name=item.title,
                customer_problem=item.problem,
                differentiator=item.proposed_value,
                price_hypothesis=str(item.economics.get("price_hypothesis", "PRICE_NOT_VALIDATED")),
                evidence_refs=[ref.url for ref in item.evidence],
            )
            staged = {"status": "LOCAL_DRAFT_NOT_PUBLISHED",
                      "opportunity_id": item.opportunity_id, "product_page_draft": draft,
                      "external_side_effects": False}
        receipt_id = self.ledger.record_receipt("shopping", staged)
        return {"opportunity_id": item.opportunity_id, "shopping_record": staged,
                "receipt_id": receipt_id, "builder_spec": self.builder.build_spec(item),
                "risk_review": risk_review}

    async def dispatch_commerce(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        if not isinstance(opportunities, list) or len(opportunities) > 100:
            raise ValueError("opportunities must be a list of at most 100 items")
        if any(not isinstance(item, Opportunity) or item.mode != Mode.AUTONOMOUS_REVENUE for item in opportunities):
            raise ValueError("every opportunity must be a revenue-mode Opportunity")
        return await asyncio.to_thread(self._dispatch_commerce_sync, opportunities)

    def _dispatch_commerce_sync(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        rows = [self._stage_commerce(item) for item in opportunities]
        ready = bool(rows) and all(row["shopping_record"]["status"] == "LOCAL_DRAFT_NOT_PUBLISHED" for row in rows)
        return {"mode": Mode.AUTONOMOUS_REVENUE.value,
                "status": "LOCAL_DRAFTS_STAGED" if ready else "STAGED_WITH_EVIDENCE_GAPS",
                "canonical_ledger": "stages/09_watchtower/opportunity_engine.py",
                "lane": "shopping", "opportunity_count": len(rows), "results": rows,
                "external_side_effects": False, "shopify_api_write_performed": False}

    async def dispatch_rd(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        if not isinstance(opportunities, list) or len(opportunities) > 100:
            raise ValueError("opportunities must be a list of at most 100 items")
        if any(not isinstance(item, Opportunity) or item.mode != Mode.RND_INVENTION for item in opportunities):
            raise ValueError("every opportunity must be an R&D-mode Opportunity")
        return await asyncio.to_thread(self._dispatch_rd_sync, opportunities)

    async def dispatch_rd_with_llm(
        self,
        opportunities: list[Opportunity],
        *,
        provider: str,
        model: str,
        approvals: dict[str, dict[str, Any]] | None = None,
        paid_approval_ids: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Run separately approved public-evidence LLM synthesis; paid calls need per-item approvals."""
        if not isinstance(opportunities, list) or len(opportunities) > 20:
            raise ValueError("LLM research batches must contain at most 20 opportunities")
        if any(not isinstance(item, Opportunity) or item.mode != Mode.RND_INVENTION for item in opportunities):
            raise ValueError("every opportunity must be an R&D-mode Opportunity")
        if provider not in {"openai", "anthropic", "ollama"} or not isinstance(model, str) or not model.strip():
            raise ValueError("provider and model must identify an approved LLM route")
        if approvals is not None and not isinstance(approvals, dict):
            raise ValueError("approvals must be an object keyed by opportunity_id")
        if paid_approval_ids is not None and not isinstance(paid_approval_ids, dict):
            raise ValueError("paid_approval_ids must be an object keyed by opportunity_id")
        return await asyncio.to_thread(
            self._dispatch_rd_llm_sync, opportunities, provider, model,
            approvals or {}, paid_approval_ids or {},
        )

    def _dispatch_rd_llm_sync(
        self, opportunities: list[Opportunity], provider: str, model: str,
        approvals: dict[str, dict[str, Any]], paid_approval_ids: dict[str, str],
    ) -> dict[str, Any]:
        rows = []
        for item in opportunities:
            item.validate()
            paid_call_attempted = False
            is_paid = provider in {"openai", "anthropic"}
            action = {
                "action_type": "paid_api" if is_paid else "local_analysis",
                "provider": provider, "model": model, "opportunity_id": item.opportunity_id,
                "max_tokens": 1200, "external_side_effects": is_paid, "production": False,
            }
            risk_review = self.gatekeeper.review(
                action, approvals.get(item.opportunity_id) if is_paid else None
            )
            if not risk_review["allowed"]:
                hypothesis = {"status": "BLOCKED_BY_RISK_GATE",
                              "reason": risk_review["reason"],
                              "clinical_or_product_claim_authorized": False,
                              "patentability_or_novelty_established": False}
            elif is_paid and (not isinstance(paid_approval_ids.get(item.opportunity_id), str) or not paid_approval_ids[item.opportunity_id].strip()):
                hypothesis = {"status": "BLOCKED_BY_RISK_GATE",
                              "reason": "paid_provider_approval_id_required",
                              "clinical_or_product_claim_authorized": False,
                              "patentability_or_novelty_established": False}
            else:
                self.scout.score(item)
                finding_keys = {(str(row.get("source_id")), str(row.get("record_id")))
                                for row in item.findings if isinstance(row, dict)}
                finding_sources = {source_id for source_id, _ in finding_keys}
                evidence_keys = {(row.source_id, row.record_id) for row in item.evidence}
                if item.status != WorkStatus.READY_FOR_REVIEW or len(finding_keys) < 2 or len(finding_sources) < 2 or not finding_keys.issubset(evidence_keys):
                    hypothesis = {"status": "NEEDS_EVIDENCE",
                                  "reason": "host_verified_rights_and_two_distinct_source_records_required",
                                  "clinical_or_product_claim_authorized": False,
                                  "patentability_or_novelty_established": False}
                else:
                    paid_call_attempted = is_paid
                    try:
                        hypothesis = self.rd.synthesize_with_llm(
                            item.problem, item.findings, provider=provider, model=model,
                            paid_approval_id=paid_approval_ids.get(item.opportunity_id) if is_paid else None,
                        )
                    except PermissionError:
                        hypothesis = {"status": "BLOCKED_BY_RESEARCH_AUTHORIZATION",
                                      "reason": "host_finding_authorization_denied",
                                      "clinical_or_product_claim_authorized": False,
                                      "patentability_or_novelty_established": False}
                    except Exception as exc:
                        hypothesis = {"status": "SYNTHESIS_FAILED",
                                      "reason": type(exc).__name__,
                                      "clinical_or_product_claim_authorized": False,
                                      "patentability_or_novelty_established": False}
            receipt_id = self.ledger.record_receipt("inventor_support", {
                "opportunity_id": item.opportunity_id, "title": item.title,
                "hypothesis_record": hypothesis, "source_evidence": [asdict(ref) for ref in item.evidence],
                "provider": provider, "model": model, "risk_review": risk_review,
                "external_side_effects": paid_call_attempted,
            })
            item.status = (WorkStatus.READY_FOR_REVIEW if hypothesis.get("status") == "HYPOTHESIS_ONLY"
                           else WorkStatus.NEEDS_EVIDENCE)
            rows.append({"opportunity_id": item.opportunity_id, "hypothesis": hypothesis,
                         "receipt_id": receipt_id, "risk_review": risk_review,
                         "builder_spec": self.builder.build_spec(item),
                         "external_side_effects": paid_call_attempted})
        ready = bool(rows) and all(row["hypothesis"].get("status") == "HYPOTHESIS_ONLY" for row in rows)
        return {"mode": Mode.RND_INVENTION.value,
                "status": "HYPOTHESES_STAGED_FOR_REVIEW" if ready else "STAGED_WITH_EVIDENCE_GAPS",
                "canonical_ledger": "stages/09_watchtower/opportunity_engine.py",
                "opportunity_count": len(rows), "results": rows,
                "external_side_effects": any(row["external_side_effects"] for row in rows),
                "clinical_claims_authorized": False, "patentability_established": False}

    def _dispatch_rd_sync(self, opportunities: list[Opportunity]) -> dict[str, Any]:
        rows = []
        for item in opportunities:
            risk_review = self.gatekeeper.review({
                "action_type": "research_query", "opportunity_id": item.opportunity_id,
                "external_side_effects": False,
            })
            if not risk_review["allowed"]:
                hypothesis = {"status": "BLOCKED_BY_RISK_GATE", "clinical_or_product_claim_authorized": False,
                              "patentability_or_novelty_established": False}
                receipt_id = self.ledger.record_receipt("inventor_support", {
                    "opportunity_id": item.opportunity_id, "title": item.title, "hypothesis_record": hypothesis,
                })
                rows.append({"opportunity_id": item.opportunity_id, "hypothesis": hypothesis,
                             "receipt_id": receipt_id, "risk_review": risk_review})
                continue
            self.scout.score(item)
            finding_keys = {(str(row.get("source_id")), str(row.get("record_id")))
                            for row in item.findings if isinstance(row, dict)}
            finding_sources = {source_id for source_id, _ in finding_keys}
            evidence_keys = {(row.source_id, row.record_id) for row in item.evidence}
            if item.status != WorkStatus.READY_FOR_REVIEW or len(finding_keys) < 2 or len(finding_sources) < 2 or not finding_keys.issubset(evidence_keys):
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
                         "receipt_id": receipt_id, "builder_spec": spec, "risk_review": risk_review})
        ready = bool(rows) and all(row["hypothesis"]["status"] == "HYPOTHESIS_ONLY" for row in rows)
        return {"mode": Mode.RND_INVENTION.value,
                "status": "HYPOTHESES_STAGED_FOR_REVIEW" if ready else "STAGED_WITH_EVIDENCE_GAPS",
                "canonical_router": "stages/09_watchtower/opportunity_engine.py",
                "opportunity_count": len(rows), "results": rows,
                "external_side_effects": False, "clinical_claims_authorized": False,
                "patentability_established": False}
