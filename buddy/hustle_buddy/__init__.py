"""Hustle Buddy: helps a person find paid work, start and run a business, and do
as much of the work as is safe, with every outside step approved by the person.

Builds on money.buddy_hustle_engine (scoring), buddy.hustler_rnd.risk_gate
(fail-closed approvals) and buddy.gps.hustle_ledger (tamper-evident ledger).
"""

from __future__ import annotations

from .autonomy import ACTION_TYPES, AutonomyLadder
from .companion import TONE_RULES, celebrate, checkin, community_nudge, setback
from .honesty import check_draft, estimate_label, outgoing_texts
from .matcher import load_catalog, match
from .playbooks import (
    BusinessPlan,
    RevenueTracker,
    daily_queue,
    price_floor,
    start_business,
)
from .profile import INTAKE_QUESTIONS, PersonProfile, intake

# Outside steps that send or publish words: the words themselves are required.
CONTENT_INTENTS = frozenset({"send_message", "contact_customer", "post_publicly"})


class HustleBuddy:
    """One person's Hustle Buddy session."""

    def __init__(
        self, profile: PersonProfile, approval_verifier=None, consume_approval=None
    ):
        self.profile = profile
        self.ladder = AutonomyLadder(
            approval_verifier, consume_approval=consume_approval
        )
        self.approval_queue: list[dict] = []

    def options(self, limit: int = 5) -> dict:
        return match(self.profile, limit=limit)

    def start(self, path_id: str, **kwargs) -> BusinessPlan:
        return start_business(self.profile, path_id, **kwargs)

    def propose_outside_step(
        self, job_type: str, intent: str, details: dict, draft_text: str = ""
    ) -> dict:
        """Buddy prepares an outside step; it waits in the queue for the person.

        The text that will go out is part of the approved action, so the person
        approves these exact words and a changed draft needs a new approval.
        Every piece of text in the step is honesty-checked, wherever it is."""
        if details is not None and not isinstance(details, dict):
            raise TypeError("details must be a dict")
        details = dict(details or {})
        if draft_text:
            if "content" in details and details["content"] != draft_text:
                raise ValueError("give the outgoing text once, as draft_text")
            details["content"] = draft_text
        issues: list[str] = []
        for text in outgoing_texts(details):
            for issue in check_draft(text)["blocking"]:
                if issue not in issues:
                    issues.append(issue)
        if issues:
            return {
                "queued": False,
                "reason": "honesty_check_failed",
                "issues": issues,
            }
        content = details.get("content")
        if intent in CONTENT_INTENTS and not (
            isinstance(content, str) and content.strip()
        ):
            return {"queued": False, "reason": "outgoing_text_missing", "issues": []}
        request = self.ladder.approval_request(job_type, intent, details)
        request["draft_text"] = details.get("content", "")
        self.approval_queue.append(request)
        return {"queued": True, "request": request}

    def do(
        self,
        job_type: str,
        intent: str,
        details: dict | None = None,
        approval: dict | None = None,
    ):
        return self.ladder.request(job_type, intent, details, approval)


__all__ = [
    "ACTION_TYPES",
    "INTAKE_QUESTIONS",
    "TONE_RULES",
    "AutonomyLadder",
    "BusinessPlan",
    "HustleBuddy",
    "PersonProfile",
    "RevenueTracker",
    "celebrate",
    "check_draft",
    "checkin",
    "community_nudge",
    "daily_queue",
    "estimate_label",
    "intake",
    "load_catalog",
    "match",
    "outgoing_texts",
    "price_floor",
    "setback",
    "start_business",
]
