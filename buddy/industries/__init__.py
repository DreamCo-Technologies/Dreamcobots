"""Shared industry operating layer modeled on the DreamRealEstate system."""

from buddy.industries.engine import (
    analyze_record,
    build_digest,
    load_industry_pack,
    normalize_signal,
    run_review_workflow,
)

__all__ = [
    "analyze_record",
    "build_digest",
    "load_industry_pack",
    "normalize_signal",
    "run_review_workflow",
]
