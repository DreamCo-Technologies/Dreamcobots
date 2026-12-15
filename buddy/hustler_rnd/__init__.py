"""Governed revenue discovery and R&D hypothesis workflows for Buddy."""
from .contracts import Mode, Opportunity
from .dispatcher import BuddyHustlerAgentDispatcher

__all__ = ["Mode", "Opportunity", "BuddyHustlerAgentDispatcher"]
