"""Local-first auction, event and opportunity tools."""

from .catalog import (
    Opportunity,
    OpportunityCatalog,
    normalize_opportunity,
    score_opportunity,
)
from .feeds import parse_ics_calendar, parse_json_opportunity_feed
from .sources import default_registry, validate_source_registry

__all__ = [
    "Opportunity",
    "OpportunityCatalog",
    "default_registry",
    "normalize_opportunity",
    "parse_ics_calendar",
    "parse_json_opportunity_feed",
    "score_opportunity",
    "validate_source_registry",
]
