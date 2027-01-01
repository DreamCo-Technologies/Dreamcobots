"""Person profile and intake for Hustle Buddy.

Only what's needed to match money paths is collected. Nothing sensitive
(ID numbers, bank details, passwords) is asked for or stored.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

RISK_LEVELS = {"low": 0.15, "medium": 0.35, "high": 0.6}
BANNED_FIELDS = {
    "ssn",
    "social_security",
    "password",
    "bank_account",
    "routing_number",
    "card_number",
    "passport",
    "drivers_license",
}


# How people answer the intake, mapped to the catalog's tag names.
TAG_ALIASES = {
    "physical_work": "physical",
    "manual_work": "physical",
    "heavy_lifting": "physical",
    "being_on_camera": "on_camera",
    "camera": "on_camera",
    "video": "on_camera",
    "on_video": "on_camera",
    "drive": "driving",
    "sales": "selling",
    "sell": "selling",
    "in_person_work": "in_person",
    "outside": "outdoors",
    "outdoor_work": "outdoors",
    "talking_to_the_public": "public_facing",
}


def _tags(values) -> tuple[str, ...]:
    out: list[str] = []
    for word in _words(values):
        tag = TAG_ALIASES.get(word, word)
        if tag not in out:
            out.append(tag)
    return tuple(out)


def _words(values) -> tuple[str, ...]:
    if values is None:
        return ()
    if isinstance(values, str):
        values = values.split(",")
    out = []
    for value in values:
        word = str(value).strip().lower().replace(" ", "_")
        if word and word not in out:
            out.append(word)
    return tuple(out)


@dataclass(frozen=True)
class PersonProfile:
    name: str = ""
    skills: tuple[str, ...] = ()
    interests: tuple[str, ...] = ()
    hours_per_week: float = 5.0
    remote_only: bool = False
    location: str = ""
    has_vehicle: bool = False
    starting_budget_usd: float = 0.0
    risk_comfort: str = "low"
    will_do: tuple[str, ...] = ()
    wont_do: tuple[str, ...] = ()
    goals: tuple[str, ...] = ()
    monthly_goal_usd: float = 0.0

    @property
    def risk_value(self) -> float:
        return RISK_LEVELS[self.risk_comfort]

    def to_engine_profile(self):
        """Hand the person to the existing money.buddy_hustle_engine scorer."""
        from money.buddy_hustle_engine import HustleProfile

        return HustleProfile(
            skills=self.skills,
            interests=self.interests,
            hours_per_week=self.hours_per_week,
            budget=self.starting_budget_usd,
            target_income=self.monthly_goal_usd,
            location=self.location,
            risk_tolerance=self.risk_value,
        )


KNOWN_FIELDS = frozenset(
    {
        "name",
        "skills",
        "interests",
        "hours_per_week",
        "remote_only",
        "location",
        "has_vehicle",
        "starting_budget_usd",
        "risk_comfort",
        "will_do",
        "wont_do",
        "goals",
        "monthly_goal_usd",
    }
)


def intake(answers: dict) -> PersonProfile:
    """Build a profile from intake answers. Refuses sensitive fields outright."""
    if not isinstance(answers, dict):
        raise TypeError("intake answers must be a dict")
    sensitive = sorted(k for k in answers if str(k).strip().lower() in BANNED_FIELDS)
    if sensitive:
        raise ValueError(f"Buddy never collects these fields: {', '.join(sensitive)}")
    unknown = sorted(str(k) for k in answers if k not in KNOWN_FIELDS)
    if unknown:
        # Only the listed questions are kept; anything else is refused rather
        # than stored, so nothing sensitive can slip in under another name.
        raise ValueError(f"Buddy does not keep these fields: {', '.join(unknown)}")
    hours = float(answers.get("hours_per_week", 5))
    budget = float(answers.get("starting_budget_usd", 0))
    goal = float(answers.get("monthly_goal_usd", 0))
    for label, number in (
        ("hours_per_week", hours),
        ("starting_budget_usd", budget),
        ("monthly_goal_usd", goal),
    ):
        if not math.isfinite(number) or number < 0:
            raise ValueError(f"{label} must be zero or more")
    if hours > 112:
        raise ValueError("hours_per_week above 112 leaves no time to sleep")
    risk = str(answers.get("risk_comfort", "low")).strip().lower()
    if risk not in RISK_LEVELS:
        raise ValueError("risk_comfort must be low, medium or high")
    will, wont = _tags(answers.get("will_do")), _tags(answers.get("wont_do"))
    clash = sorted(set(will) & set(wont))
    if clash:
        raise ValueError(f"listed as both will-do and won't-do: {', '.join(clash)}")
    return PersonProfile(
        name=str(answers.get("name", "")).strip()[:80],
        skills=_words(answers.get("skills")),
        interests=_words(answers.get("interests")),
        hours_per_week=hours,
        remote_only=bool(answers.get("remote_only", False)),
        location=str(answers.get("location", "")).strip()[:120],
        has_vehicle=bool(answers.get("has_vehicle", False)),
        starting_budget_usd=budget,
        risk_comfort=risk,
        will_do=will,
        wont_do=wont,
        goals=_words(answers.get("goals")),
        monthly_goal_usd=goal,
    )


INTAKE_QUESTIONS = (
    ("skills", "What are you good at, or what have people paid you for before?"),
    ("interests", "What do you enjoy doing?"),
    ("hours_per_week", "About how many hours a week can you give this?"),
    ("remote_only", "Do you want to work only from home?"),
    ("location", "What city or area are you in? (only used for local jobs)"),
    ("has_vehicle", "Do you have a car or other way to get around for jobs?"),
    (
        "starting_budget_usd",
        "How much money could you put in to start, if any? $0 is fine.",
    ),
    ("risk_comfort", "How much risk are you OK with: low, medium or high?"),
    ("will_do", "What kinds of work are you happy to do?"),
    (
        "wont_do",
        "What won't you do? (for example driving, selling, being on camera, physical work)",
    ),
    (
        "monthly_goal_usd",
        "How much extra a month would make a real difference for you?",
    ),
    (
        "goals",
        "What's the bigger goal: extra cash, quit a job, start a business, something else?",
    ),
)
