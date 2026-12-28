"""GIS data providers for GameTitan."""
from .osm import OverpassClient, build_bbox_query
__all__ = ["OverpassClient", "build_bbox_query"]
