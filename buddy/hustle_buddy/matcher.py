"""Rank concrete money paths for one person.

Score factors (all shown to the person): estimated hourly value, start-up cost
against budget, days to first dollar, skill fit, risk fit, and the existing
money.buddy_hustle_engine score for the related opportunity. Every dollar
figure is an estimate.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .profile import PersonProfile

CATALOG_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "hustle_buddy" / "money_paths.json"
)
WEIGHTS = {
    "hourly": 0.30,
    "cost": 0.15,
    "speed": 0.15,
    "fit": 0.20,
    "risk": 0.10,
    "engine": 0.10,
}


@lru_cache(maxsize=1)
def load_catalog(path: str = str(CATALOG_PATH)) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = [p["id"] for p in data["paths"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate money path ids")
    for p in data["paths"]:
        if p["category"] not in data["categories"]:
            raise ValueError(f"{p['id']}: unknown category")
        if p["hourly_usd_low"] > p["hourly_usd_high"] or p["startup_cost_usd"] < 0:
            raise ValueError(f"{p['id']}: bad estimate range")
        if not p["first_week"]:
            raise ValueError(f"{p['id']}: needs a first-week task list")
    return data


def _engine_scores(profile: PersonProfile) -> dict[str, float]:
    try:
        from money.buddy_hustle_engine import CATALOG, score
    except ImportError:
        return {}
    engine_profile = profile.to_engine_profile()
    return {o.id: score(engine_profile, o) / 100 for o in CATALOG}


def blocked_reasons(profile: PersonProfile, path: dict) -> list[str]:
    reasons = []
    tags = set(path["tags"])
    wont = set(profile.wont_do)
    hits = sorted(tags & wont)
    if hits:
        reasons.append(f"you said you won't do: {', '.join(hits)}")
    if profile.remote_only and not path["remote_ok"]:
        reasons.append("needs in-person work and you asked for remote only")
    if "needs_vehicle" in tags and not profile.has_vehicle:
        reasons.append("needs a vehicle")
    missing = sorted(set(path["required_skills"]) - set(profile.skills))
    if missing:
        reasons.append(f"needs skills you didn't list: {', '.join(missing)}")
    return reasons


def _parts(
    profile: PersonProfile, path: dict, engine: dict[str, float]
) -> dict[str, float]:
    mid = (path["hourly_usd_low"] + path["hourly_usd_high"]) / 2
    cost = path["startup_cost_usd"]
    budget = profile.starting_budget_usd
    helpful = set(path["required_skills"]) | set(path.get("helpful_skills", []))
    mine = set(profile.skills) | set(profile.interests) | set(profile.will_do)
    fit = 0.5 + 0.5 * (len(helpful & mine) / len(helpful)) if helpful else 0.6
    if set(path["tags"]) & set(profile.will_do):
        fit = min(1.0, fit + 0.1)
    return {
        "hourly": min(1.0, mid / 60),
        "cost": 1.0 if cost <= budget else max(0.0, budget / cost) * 0.5,
        "speed": max(0.0, 1.0 - path["days_to_first_dollar"] / 120),
        "fit": fit,
        "risk": max(0.0, 1.0 - max(0.0, path["risk"] - profile.risk_value) * 2),
        "engine": engine.get(path.get("engine_id", ""), 0.5),
    }


def match(
    profile: PersonProfile, limit: int = 5, include_blocked: bool = False
) -> dict:
    catalog = load_catalog()
    engine = _engine_scores(profile)
    ranked, skipped = [], []
    for path in catalog["paths"]:
        reasons = blocked_reasons(profile, path)
        if reasons:
            skipped.append({"id": path["id"], "name": path["name"], "why_not": reasons})
            if not include_blocked:
                continue
        parts = _parts(profile, path, engine)
        total = round(100 * sum(WEIGHTS[k] * v for k, v in parts.items()), 1)
        weekly_low = round(path["hourly_usd_low"] * profile.hours_per_week)
        weekly_high = round(path["hourly_usd_high"] * profile.hours_per_week)
        ranked.append(
            {
                "id": path["id"],
                "name": path["name"],
                "category": path["category"],
                "score": total,
                "score_parts": {k: round(v, 3) for k, v in parts.items()},
                "estimated_hourly_usd": [
                    path["hourly_usd_low"],
                    path["hourly_usd_high"],
                ],
                "estimated_weekly_usd": [weekly_low, weekly_high],
                "startup_cost_usd": path["startup_cost_usd"],
                "over_budget": path["startup_cost_usd"] > profile.starting_budget_usd,
                "days_to_first_dollar": path["days_to_first_dollar"],
                "first_week": path["first_week"],
                "blocked": bool(reasons),
                "note": path.get("note", ""),
            }
        )
    ranked.sort(key=lambda r: (r["blocked"], -r["score"], r["startup_cost_usd"]))
    return {
        "estimate_notice": catalog["estimate_notice"],
        "matches": ranked[:limit],
        "skipped": skipped,
    }
