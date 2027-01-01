"""Autonomy ladder for Hustle Buddy, on top of buddy.hustler_rnd.risk_gate.RiskGate.

Rules:
- Buddy may research, draft, plan, price and prototype on its own (sandbox only).
- Spending money, signing up for accounts, sending messages or posting as the
  person, accepting terms and moving money ALWAYS need the person's explicit,
  one-time approval, verified by the host. No ladder level removes that.
- Trading and investment advice are blocked outright.
- A job type climbs the ladder only after repeated proof: at least
  MIN_TRIALS verified runs with an average quality of 90% or more. Higher levels
  only let Buddy do more of the local work (queueing, scheduling drafts,
  follow-up drafts) without asking first.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from statistics import mean
from typing import Any

from buddy.hustler_rnd.risk_gate import (
    APPROVAL_REQUIRED,
    SAFE_LOCAL_ACTIONS,
    GateDecision,
    RiskGate,
)

MIN_TRIALS = 20
FORGED_APPROVAL_KEYS = (
    "approved",
    "approval",
    "human_approved",
    "approval_id",
    "skip_approval",
)
PASS_MARK = 0.90

# What Buddy wants to do, in plain terms, mapped to the RiskGate action types.
ACTION_TYPES = {
    "research": "research_query",
    "draft": "local_draft",
    "plan": "simulation_plan",
    "price": "pricing_analysis",
    "prototype": "sandbox_prototype",
    "analyze": "local_analysis",
    "product_page_draft": "product_page_draft",
    "spend_money": "purchase",
    "paid_tool": "paid_api",
    "sign_up": "external_account_write",
    "send_message": "external_message_send",
    "contact_customer": "customer_outreach_send",
    "post_publicly": "store_publish",
    "accept_terms": "contract_signature",
    "move_money": "bank_transfer",
    "apply_for_credit": "credit_application",
    "submit_bid": "government_bid",
}
ALWAYS_BLOCKED = frozenset(
    {"brokerage_trade", "investment_advice", "trade", "crypto_trade"}
)

LEVELS = (
    (0, "watch", "Buddy researches and drafts only when asked."),
    (
        1,
        "helper",
        "Buddy researches, drafts and plans on its own and shows the results.",
    ),
    (
        2,
        "assistant",
        "Buddy also keeps the task queue and schedules its own drafting and follow-up drafts.",
    ),
    (
        3,
        "partner",
        "Buddy runs the whole local workflow for this job and brings every external step to the person for approval.",
    ),
)
LOCAL_PERMISSIONS = {
    0: frozenset({"research_query", "local_draft"}),
    1: frozenset(
        {
            "research_query",
            "local_draft",
            "simulation_plan",
            "pricing_analysis",
            "local_analysis",
            "product_page_draft",
        }
    ),
    2: frozenset(SAFE_LOCAL_ACTIONS),
    3: frozenset(SAFE_LOCAL_ACTIONS),
}


def build_action(
    job_type: str, intent: str, details: dict[str, Any] | None = None
) -> tuple[str, dict[str, Any]]:
    """The canonical action. The method arguments always win over details, so
    details can never change what kind of action this is, and details can
    never carry their own approval."""
    if details is not None and not isinstance(details, dict):
        raise TypeError("details must be a dict")
    action_type = ACTION_TYPES.get(intent, intent)
    action = {
        key: value
        for key, value in (details or {}).items()
        if key not in FORGED_APPROVAL_KEYS
    }
    action["action_type"] = action_type
    action["job_type"] = job_type
    return action_type, action


@dataclass
class JobRecord:
    job_type: str
    scores: list[float] = field(default_factory=list)
    level: int = 1


class AutonomyLadder:
    def __init__(
        self,
        approval_verifier: (
            Callable[[dict[str, Any], dict[str, Any]], bool] | None
        ) = None,
        min_trials: int = MIN_TRIALS,
        pass_mark: float = PASS_MARK,
        consume_approval: Callable[[str], bool] | None = None,
    ):
        """consume_approval(approval_id) is the host's persistent, atomic
        "use this approval now" call: it returns True only the first time an id
        is used. Without it, single use is enforced for this ladder's lifetime."""
        self.gate = RiskGate(approval_verifier)
        self.min_trials = min_trials
        self.pass_mark = pass_mark
        self.jobs: dict[str, JobRecord] = {}
        self.audit: list[dict[str, Any]] = []
        # Approval ids already used. An approval works once, even if the
        # host's verifier would accept it again before it expires.
        self.used_approvals: set[str] = set()
        self.consume_approval = consume_approval

    # --- earning trust -------------------------------------------------
    def record_result(self, job_type: str, quality: float, verified: bool) -> int:
        """Only results checked by the person or by tests count toward promotion."""
        if not 0.0 <= quality <= 1.0:
            raise ValueError("quality must be between 0 and 1")
        job = self.jobs.setdefault(job_type, JobRecord(job_type))
        if verified:
            job.scores.append(quality)
        recent = job.scores[-self.min_trials :]
        if len(recent) >= self.min_trials and mean(recent) >= self.pass_mark:
            job.level = min(3, job.level + 1)
            job.scores.clear()  # each new level needs fresh proof
        elif len(recent) >= self.min_trials and mean(recent) < self.pass_mark - 0.15:
            job.level = max(0, job.level - 1)
            job.scores.clear()
        return job.level

    def level(self, job_type: str) -> int:
        return self.jobs.get(job_type, JobRecord(job_type)).level

    # --- acting --------------------------------------------------------
    def request(
        self,
        job_type: str,
        intent: str,
        details: dict[str, Any] | None = None,
        approval: dict[str, Any] | None = None,
    ) -> GateDecision:
        action_type, action = build_action(job_type, intent, details)
        if action_type in ALWAYS_BLOCKED or intent in ALWAYS_BLOCKED:
            decision = GateDecision(
                False, "BLOCKED", "trading_and_investment_advice_not_allowed", ""
            )
        elif action_type in SAFE_LOCAL_ACTIONS:
            if action_type not in LOCAL_PERMISSIONS[self.level(job_type)]:
                decision = GateDecision(
                    False, "ASK_FIRST", "level_too_low_for_unprompted_local_work", ""
                )
            else:
                decision = self.gate.evaluate(action)
        elif action_type in APPROVAL_REQUIRED:
            decision = self.gate.evaluate(action, approval)
            if decision.allowed and not self._use_once(decision.approval_id):
                decision = GateDecision(
                    False,
                    "BLOCKED",
                    "approval_already_used",
                    decision.action_digest,
                    decision.approval_id,
                )
        else:
            decision = GateDecision(
                False, "BLOCKED", "unknown_action_type_fails_closed", ""
            )
        self.audit.append(
            {
                "job_type": job_type,
                "intent": intent,
                "action_type": action_type,
                "status": decision.status,
                "reason": decision.reason,
            }
        )
        return decision

    def _use_once(self, approval_id: str | None) -> bool:
        if not approval_id or approval_id in self.used_approvals:
            return False
        if self.consume_approval is not None:
            try:
                if self.consume_approval(approval_id) is not True:
                    return False
            # Any failure of the host store must refuse the approval.
            except Exception:  # noqa: BLE001
                return False
        self.used_approvals.add(approval_id)
        return True

    def approval_request(
        self, job_type: str, intent: str, details: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """What the person sees: exactly what will happen, bound to a digest."""
        from buddy.hustler_rnd.contracts import stable_digest

        _, action = build_action(job_type, intent, details)
        return {
            "action_digest": stable_digest(action),
            "action": action,
            "ask": f"Buddy would like to {intent.replace('_', ' ')}: {details or {}}. Approve this one time?",
        }
