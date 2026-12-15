"""Fail-closed action policy for money, legal, health, publication and external writes."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from .contracts import stable_digest


SAFE_LOCAL_ACTIONS = frozenset({
    "local_analysis", "local_draft", "sandbox_prototype", "research_query",
    "simulation_plan", "prior_art_search", "product_page_draft", "pricing_analysis",
})
APPROVAL_REQUIRED = frozenset({
    "brokerage_trade", "bank_transfer", "purchase", "paid_api", "store_publish",
    "customer_outreach_send", "patent_filing", "legal_submission", "medical_claim_publish",
    "clinical_action", "wet_lab_action", "external_account_write", "dataset_training",
    "contract_signature", "grant_submission", "government_bid", "credit_application",
    "loan_application", "external_message_send", "shopify_draft_create",
})
BLOCKED_ACTIONS = frozenset({
    "autonomous_diagnosis", "autonomous_prescription", "unreviewed_clinical_recommendation",
    "unconsented_biometric_generation", "credential_export",
})


@dataclass(frozen=True)
class GateDecision:
    allowed: bool
    status: str
    reason: str
    action_digest: str
    approval_id: str | None = None


class RiskGate:
    """Approvals must be verified by a trusted host callback; payload flags are never trusted."""

    def __init__(self, approval_verifier: Callable[[dict[str, Any], dict[str, Any]], bool] | None = None):
        self._approval_verifier = approval_verifier or (lambda approval, action: False)

    def evaluate(self, action: dict[str, Any], approval: dict[str, Any] | None = None) -> GateDecision:
        if not isinstance(action, dict) or not isinstance(action.get("action_type"), str):
            raise ValueError("action must include an action_type")
        action_type = action["action_type"]
        digest = stable_digest(action)
        if action_type in BLOCKED_ACTIONS:
            return GateDecision(False, "BLOCKED", "action_prohibited_by_policy", digest)
        if action_type in SAFE_LOCAL_ACTIONS:
            if action.get("external_side_effects") is True or action.get("production") is True:
                return GateDecision(False, "BLOCKED", "sandbox_action_declares_external_or_production_effect", digest)
            return GateDecision(True, "ALLOWED_SANDBOX_ONLY", "local_or_sandbox_action_only", digest)
        if action_type not in APPROVAL_REQUIRED:
            return GateDecision(False, "BLOCKED", "unknown_action_type_fails_closed", digest)
        if not isinstance(approval, dict):
            return GateDecision(False, "AWAITING_HUMAN_APPROVAL", "scoped_human_approval_required", digest)
        if approval.get("action_digest") != digest:
            return GateDecision(False, "BLOCKED", "approval_scope_mismatch", digest)
        expires_at = approval.get("expires_at")
        try:
            expiry = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
            if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
                raise ValueError
        except ValueError:
            return GateDecision(False, "BLOCKED", "approval_expired_or_invalid", digest)
        try:
            verified = self._approval_verifier(approval, action) is True
        except Exception:
            verified = False
        if not verified:
            return GateDecision(False, "BLOCKED", "trusted_approval_verification_failed", digest)
        approval_id = approval.get("approval_id")
        if not isinstance(approval_id, str) or not approval_id.strip():
            return GateDecision(False, "BLOCKED", "approval_id_missing", digest)
        return GateDecision(True, "APPROVED_ONCE", "scoped_approval_verified", digest, approval_id)
