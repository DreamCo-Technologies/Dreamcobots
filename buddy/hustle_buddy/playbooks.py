"""Business starter and runner playbooks.

Buddy does the drafting, research, scheduling and follow-up work. Every step
that touches the outside world is a human task that goes through approval.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

from buddy.gps.hustle_ledger import BuddyGPSLedger

from .honesty import estimate_label
from .matcher import load_catalog
from .profile import PersonProfile

IDEA_CHECK = (
    ("problem", "Who has this problem, and how do they handle it today?"),
    (
        "proof",
        "Can you name 5 real people or businesses who would pay? Ask them before building.",
    ),
    ("price", "What do they pay for the current fix? That is your price anchor."),
    ("cost", "What does one sale cost you in money and hours?"),
    (
        "rules",
        "Does it need a permit, license, insurance or special tax setup where you live? Ask a local professional for specifics.",
    ),
    ("fit", "Can you do it in the hours you have, without going into debt?"),
    ("first_dollar", "What is the smallest version you could sell this week?"),
)


@dataclass
class Task:
    title: str
    owner: str  # "buddy" or "human"
    action_type: str
    cadence: str  # "once", "daily" or "weekly"
    day: int = 0
    needs_approval: bool = False


@dataclass
class BusinessPlan:
    name: str
    path_id: str
    idea_check: list[dict]
    plan: dict
    pricing: dict
    first_customers: list[str]
    tasks: list[Task] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["tasks"] = [asdict(t) for t in self.tasks]
        return data


HUMAN_ONLY = {
    "purchase",
    "paid_api",
    "external_account_write",
    "external_message_send",
    "customer_outreach_send",
    "store_publish",
    "contract_signature",
    "bank_transfer",
    "credit_application",
    "government_bid",
}


def price_floor(
    cost_per_sale_usd: float,
    hours_per_sale: float,
    wanted_hourly_usd: float,
    fee_rate: float = 0.0,
) -> float:
    """Lowest price that pays the costs, the platform fee and the person's time."""
    values = (cost_per_sale_usd, hours_per_sale, wanted_hourly_usd, fee_rate)
    if any(not math.isfinite(v) or v < 0 for v in values) or fee_rate >= 1:
        raise ValueError(
            "costs, hours and rates must be zero or more, and fee_rate below 1"
        )
    return round(
        (cost_per_sale_usd + hours_per_sale * wanted_hourly_usd) / (1 - fee_rate), 2
    )


def start_business(
    profile: PersonProfile,
    path_id: str,
    name: str = "",
    cost_per_sale_usd: float = 0.0,
    hours_per_sale: float = 1.0,
    fee_rate: float = 0.0,
) -> BusinessPlan:
    paths = {p["id"]: p for p in load_catalog()["paths"]}
    if path_id not in paths:
        raise ValueError(f"unknown money path: {path_id}")
    path = paths[path_id]
    low, high = path["hourly_usd_low"], path["hourly_usd_high"]
    wanted = max(low, (low + high) / 2)
    floor = price_floor(cost_per_sale_usd, hours_per_sale, wanted, fee_rate)
    tasks = [
        Task(
            s["task"],
            s["owner"],
            s["action_type"],
            "once",
            s["day"],
            s["action_type"] in HUMAN_ONLY,
        )
        for s in path["first_week"]
    ]
    tasks += [
        Task(
            "Check new leads, replies and job posts; draft responses",
            "buddy",
            "local_draft",
            "daily",
        ),
        Task(
            "Review Buddy's drafts and approve the ones to send",
            "human",
            "external_message_send",
            "daily",
            needs_approval=True,
        ),
        Task(
            "Log today's income and costs in the revenue tracker",
            "human",
            "local_analysis",
            "daily",
        ),
        Task(
            "Draft follow-ups for customers who haven't replied in 3 days",
            "buddy",
            "local_draft",
            "daily",
        ),
        Task(
            "Weekly review: real hourly pay, best customers, what to stop",
            "buddy",
            "local_analysis",
            "weekly",
        ),
        Task(
            "Set aside money for taxes from this week's profit",
            "human",
            "local_analysis",
            "weekly",
        ),
        Task(
            "Plan next week's schedule around the person's hours",
            "buddy",
            "simulation_plan",
            "weekly",
        ),
    ]
    return BusinessPlan(
        name=name or path["name"],
        path_id=path_id,
        idea_check=[{"id": k, "question": q, "answer": ""} for k, q in IDEA_CHECK],
        plan={
            "offer": path["name"],
            "who_pays": "Fill in from the idea check",
            "hours_per_week": profile.hours_per_week,
            "start_up_cost_usd": path["startup_cost_usd"],
            "goal": f"First paying customer within about {path['days_to_first_dollar']} days (estimate)",
            "earning_estimate": estimate_label(low, high),
        },
        pricing={
            "floor_price_usd": floor,
            "how": "costs + your time at the target rate, then platform fees",
            "target_hourly_usd": wanted,
            "advice": "Check 3 to 5 local or online competitors, then price at or above the floor.",
        },
        first_customers=[
            "Start with people you already know: friends, family, neighbors, past coworkers",
            "Post once in local groups and neighborhood apps where self-promotion is allowed",
            "Offer a small first job at a fair price and ask for an honest review afterward",
            "Ask every happy customer for one referral",
        ],
        tasks=tasks,
    )


def daily_queue(plan: BusinessPlan, day: int) -> dict:
    """Split today's work into what Buddy does and what waits for the person."""
    weekday_tasks = [
        t
        for t in plan.tasks
        if t.cadence == "daily"
        or (t.cadence == "weekly" and day % 7 == 0)
        or (t.cadence == "once" and t.day == day)
    ]
    return {
        "day": day,
        "buddy": [asdict(t) for t in weekday_tasks if t.owner == "buddy"],
        "you": [asdict(t) for t in weekday_tasks if t.owner == "human"],
    }


class RevenueTracker:
    """Bookkeeping on the existing tamper-evident BuddyGPSLedger.

    Only entries the person marks as received count as realized money;
    Buddy's projections are kept separate.
    """

    DOMAIN_PREFIX = "HUSTLE_BUDDY_"

    def __init__(self, db_path: str | Path, tenant_id: str, user_id: str):
        self.ledger = BuddyGPSLedger(db_path)
        self.tenant_id, self.user_id = tenant_id, user_id

    def _log(
        self, path_id: str, entry_id: str, stage: str, actor: str, **amounts
    ) -> dict:
        return self.ledger.log_event(
            tenant_id=self.tenant_id,
            user_id=self.user_id,
            hustle_domain=self.DOMAIN_PREFIX + path_id.upper().replace("-", "_"),
            deal_id=entry_id,
            stage=stage,
            actor=actor,
            **amounts,
        )

    def record_sale(
        self,
        path_id: str,
        entry_id: str,
        amount_usd: float,
        received: bool,
        note: str = "",
    ) -> dict:
        if amount_usd < 0:
            raise ValueError("sale amount cannot be negative")
        if received:
            return self._log(
                path_id,
                entry_id,
                "PAID",
                "HUMAN",
                realized_profit=amount_usd,
                approval_status="HUMAN_CONFIRMED",
                metadata={"note": note},
            )
        return self._log(
            path_id,
            entry_id,
            "EXPECTED",
            "BUDDY",
            projected_profit=amount_usd,
            approval_status="ESTIMATE",
            metadata={"note": note},
        )

    def record_expense(
        self, path_id: str, entry_id: str, amount_usd: float, note: str = ""
    ) -> dict:
        if amount_usd < 0:
            raise ValueError("expense amount cannot be negative")
        return self._log(
            path_id,
            entry_id,
            "EXPENSE",
            "HUMAN",
            realized_profit=-amount_usd,
            approval_status="HUMAN_CONFIRMED",
            metadata={"note": note},
        )

    def summary(self) -> dict:
        data = self.ledger.get_summary(tenant_id=self.tenant_id, user_id=self.user_id)
        mine = [
            d for d in data["domains"] if d["domain"].startswith(self.DOMAIN_PREFIX)
        ]
        return {
            "realized_usd": round(sum(d["realized_profit_usd"] for d in mine), 2),
            "expected_usd_estimate": round(
                sum(d["projected_pipeline_usd"] for d in mine), 2
            ),
            "by_path": mine,
        }
