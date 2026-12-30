"""Focused-test alias so the repository coverage gate maps each Stage 3 module.

The imported TestCase is deliberately reused rather than maintaining a duplicate suite.
"""
from test_media_studio_stage3 import Stage3ContractTests

__all__ = ["Stage3ContractTests"]
