"""Honesty checks on anything Buddy drafts for a customer or the public.

A draft with a blocking issue never reaches the person's approval queue.
"""

from __future__ import annotations

import re

BLOCKING = (
    (
        "guaranteed_income",
        r"\b(guarantee[ds]?|guaranteed)\b.{0,40}\b(income|money|earn|profit|returns?|results?)\b|\b(risk[- ]free|can'?t lose|get rich)\b",
    ),
    (
        "fake_review",
        r"\b(fake|made[- ]up|invented)\s+(reviews?|testimonials?)\b|\bwrite (?:a |some )?reviews? (?:as|for) (?:a )?customers?\b",
    ),
    (
        "pretend_identity",
        r"\b(pose|posing|pretend(?:ing)?) (?:as|to be) (?:a )?(customer|buyer|someone else)\b",
    ),
    (
        "spam",
        r"\b(buy|scraped|bought) (?:an? )?(email|phone|contact) lists?\b|\bmass[- ](dm|message|email)\b",
    ),
    ("fake_urgency", r"\bonly \d+ (?:left|spots?)\b(?!.*\btrue\b)|\bact now or\b"),
    (
        "investment_advice",
        r"\b(buy|sell|short) (?:this )?(stock|shares|crypto|coin|option)s?\b|\b(trading|investment) (?:signal|tip)s?\b",
    ),
)
ADVISORY = (
    (
        "affiliate_disclosure",
        r"\baffiliate\b|\bref(?:erral)? link\b",
        r"\b(disclos|i (?:may )?earn|commission)\w*",
    ),
    ("health_or_legal_claim", r"\b(cures?|treats?|diagnos\w+|legal advice)\b", None),
)


def check_draft(text: str) -> dict:
    if not isinstance(text, str):
        raise TypeError("draft must be text")
    # Line breaks and extra spaces must not hide a claim.
    low = re.sub(r"\s+", " ", text).lower()
    blocking = [name for name, pattern in BLOCKING if re.search(pattern, low)]
    advisory = []
    for name, pattern, cure in ADVISORY:
        if re.search(pattern, low) and (cure is None or not re.search(cure, low)):
            advisory.append(name)
    return {"ok": not blocking, "blocking": blocking, "advisory": advisory}


def outgoing_texts(details: dict) -> list[str]:
    """Every piece of text in an outgoing step, however deeply it is nested."""
    found: list[str] = []

    def walk(value):
        if isinstance(value, str):
            found.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(details)
    return found


def estimate_label(low: float, high: float, unit: str = "per hour") -> str:
    """Money estimates are always shown as a range and labelled as an estimate."""
    return f"about ${low:,.0f} to ${high:,.0f} {unit} (estimate, not a promise)"
