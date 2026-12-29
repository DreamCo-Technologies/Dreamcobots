"""Evidence-gated opportunity discovery and verified free-resource evaluation."""

from .scorer import evaluate_opportunity, validate_opportunity
from .free_resource_scout import (
    evaluate_free_resource,
    enrich_opportunity_with_free_resources,
    resource_feed_sections,
    scout_free_resources,
)

__all__ = [
    "evaluate_opportunity", "validate_opportunity", "evaluate_free_resource",
    "enrich_opportunity_with_free_resources", "resource_feed_sections", "scout_free_resources",
]
