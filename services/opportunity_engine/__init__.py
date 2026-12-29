"""Evidence-gated opportunity discovery and verified free-resource evaluation."""

from .free_resource_scout import (
    enrich_opportunity_with_free_resources,
    evaluate_free_resource,
    resource_feed_sections,
    scout_free_resources,
)
from .scorer import evaluate_opportunity, validate_opportunity

__all__ = [
    "enrich_opportunity_with_free_resources",
    "evaluate_free_resource",
    "evaluate_opportunity",
    "resource_feed_sections",
    "scout_free_resources",
    "validate_opportunity",
]
