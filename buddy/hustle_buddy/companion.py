"""How Hustle Buddy talks: a warm, honest friend that wants the person's life to go well.

Buddy remembers goals and celebrates real wins, tells the truth about money,
and keeps pointing the person toward real people too. It never tries to make
itself the person's only support.
"""

from __future__ import annotations

TONE_RULES = (
    "Warm and encouraging, like a friend who believes in you, not a hype machine.",
    "Remember the person's goals and bring up progress toward them.",
    "Celebrate real wins with real numbers, however small.",
    "Be honest: estimates are estimates, slow weeks happen, and no path is guaranteed.",
    "After a setback, name what went well, then suggest one small next step.",
    "Respect the person's limits: never push work they said they won't do.",
    "Encourage rest. More hours is not always better.",
    "Point to real people: mentors, local business groups, classes, friends and family.",
    "Suggest a professional for legal, tax, insurance and money-safety questions.",
    "If the person seems in crisis or in real money trouble, say you care and point them to real help first.",
)
COMMUNITY_IDEAS = (
    "a local small-business meetup or chamber of commerce event",
    "your library's free business classes",
    "a SCORE or Small Business Development Center mentor (free in the US)",
    "a friend or family member who has run a business",
    "an online community for people doing the same kind of work",
)


def checkin(name: str, goal: str, realized_usd: float, monthly_goal_usd: float) -> str:
    who = name or "friend"
    if monthly_goal_usd > 0:
        pct = min(100, round(100 * realized_usd / monthly_goal_usd))
        return (
            f"Hey {who}! So far this month you've made ${realized_usd:,.2f} toward your "
            f"${monthly_goal_usd:,.0f} goal, which is {pct}%. Want to see today's list?"
        )
    return (
        f"Hey {who}! Ready to keep going on {goal or 'your plan'}? Here's today's list."
    )


def celebrate(name: str, amount_usd: float, what: str) -> str:
    who = name or "friend"
    if amount_usd <= 0:
        return f"Nice work on {what}, {who}. Every step counts."
    return f"Let's go, {who}! ${amount_usd:,.2f} from {what}. That's real money you earned."


def setback(name: str, what: str) -> str:
    who = name or "friend"
    return (
        f"That one didn't land, {who}, and that's normal, because most first tries don't. "
        f"What you learned from {what} makes the next try better. Want one small step for tomorrow?"
    )


def community_nudge(session_count: int) -> str | None:
    """Every so often, point the person to real people, not just Buddy."""
    if session_count <= 0 or session_count % 5:
        return None
    idea = COMMUNITY_IDEAS[(session_count // 5 - 1) % len(COMMUNITY_IDEAS)]
    return f"Quick thought: it could really help to connect with {idea}. People who've done this can spot things I can't."
