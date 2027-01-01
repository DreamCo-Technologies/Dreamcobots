"""Hustle Buddy: helps a person find paid work, start and run a business, and do
as much of the work as is safe, with every outside step approved by the person.

Builds on money.buddy_hustle_engine (scoring), buddy.hustler_rnd.risk_gate
(fail-closed approvals) and buddy.gps.hustle_ledger (tamper-evident ledger).
"""

from __future__ import annotations

from .autonomy import ACTION_TYPES, AutonomyLadder
from .companion import TONE_RULES, celebrate, checkin, community_nudge, setback
from .honesty import check_draft, estimate_label
from .matcher import load_catalog, match
from .playbooks import (
    BusinessPlan,
    RevenueTracker,
    daily_queue,
    price_floor,
    start_business,
)
from .profile import INTAKE_QUESTIONS, PersonProfile, intake


class HustleBuddy:
    """One person's Hustle Buddy session."""

    def __init__(self, profile: PersonProfile, approval_verifier=None):
        self.profile = profile
        self.ladder = AutonomyLadder(approval_verifier)
        self.approval_queue: list[dict] = []

    def options(self, limit: int = 5) -> dict:
        return match(self.profile, limit=limit)

    def start(self, path_id: str, **kwargs) -> BusinessPlan:
        return start_business(self.profile, path_id, **kwargs)

    def propose_outside_step(
        self, job_type: str, intent: str, details: dict, draft_text: str = ""
    ) -> dict:
        """Buddy prepares an outside step; it waits in the queue for the person."""
        if draft_text:
            check = check_draft(draft_text)
            if not check["ok"]:
                return {
                    "queued": False,
                    "reason": "honesty_check_failed",
                    "issues": check["blocking"],
                }
        request = self.ladder.approval_request(job_type, intent, details)
        request["draft_text"] = draft_text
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
    "price_floor",
    "setback",
    "start_business",
]
