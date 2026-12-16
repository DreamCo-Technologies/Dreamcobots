"""Trend-to-commerce preparation with no autonomous storefront writes."""
from __future__ import annotations

from typing import Any

from .collectors import ResearchCollectors
from .contracts import stable_digest
from .risk_gate import RiskGate


class CommercePipeline:
    def __init__(self, collectors: ResearchCollectors | None = None, risk_gate: RiskGate | None = None):
        self.collectors = collectors
        self.risk_gate = risk_gate or RiskGate()

    def discover_video_signals(self, query: str, *, limit: int = 10, authorization=None) -> dict[str, Any]:
        collector = self.collectors or ResearchCollectors()
        return collector.youtube_search(query, limit=limit, authorization=authorization)

    def build_product_page_draft(self, *, product_name: str, customer_problem: str,
                                 differentiator: str, price_hypothesis: str,
                                 evidence_refs: list[str]) -> dict[str, Any]:
        values = (product_name, customer_problem, differentiator, price_hypothesis)
        if any(not isinstance(value, str) or not value.strip() or len(value) > 2000 for value in values):
            raise ValueError("product draft fields must be non-empty strings of at most 2000 characters")
        if not isinstance(evidence_refs, list) or not evidence_refs or any(not isinstance(x, str) or not x.strip() for x in evidence_refs):
            raise ValueError("at least one evidence reference is required")
        draft = {
            "product_name": product_name,
            "customer_problem": customer_problem,
            "differentiator": differentiator,
            "price_hypothesis": price_hypothesis,
            "evidence_refs": evidence_refs,
            "status": "LOCAL_DRAFT_NOT_PUBLISHED",
            "claims_verified": False,
            "external_side_effects": False,
        }
        draft["draft_digest"] = stable_digest(draft)
        return draft

    def request_storefront_publication(self, draft: dict[str, Any],
                                       approval: dict[str, Any] | None = None) -> dict[str, Any]:
        if not isinstance(draft, dict) or not draft.get("draft_digest"):
            raise ValueError("a validated local product draft is required")
        action = {"action_type": "store_publish", "draft_digest": draft["draft_digest"]}
        decision = self.risk_gate.evaluate(action, approval)
        return {"allowed": decision.allowed, "status": decision.status,
                "reason": decision.reason, "action_digest": decision.action_digest,
                "approval_id": decision.approval_id,
                "shopify_api_write_performed": False,
                "next_step": "connect an owner-authorized Shopify draft adapter after trusted approval integration"}
