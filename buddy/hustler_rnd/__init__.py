"""Governed revenue discovery, R&D hypothesis and collaboration workflows for Buddy."""
from .contracts import Mode, Opportunity
from .dispatcher import BuddyHustlerAgentDispatcher
from .collaboration import calculate_net_distribution, create_collaboration_plan

__all__ = [
    "Mode", "Opportunity", "BuddyHustlerAgentDispatcher",
    "create_collaboration_plan", "calculate_net_distribution",
]
