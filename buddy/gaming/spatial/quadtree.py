"""Deterministic point quadtree for 2D game and simulation worlds."""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Any, Generic, Iterable, TypeVar
T = TypeVar("T")

@dataclass(frozen=True, slots=True)
class Bounds:
    min_x: float
    min_y: float
    max_x: float
    max_y: float
    def __post_init__(self) -> None:
        if not all(math.isfinite(v) for v in (self.min_x, self.min_y, self.max_x, self.max_y)):
            raise ValueError("bounds must contain finite coordinates")
        if self.min_x > self.max_x or self.min_y > self.max_y:
            raise ValueError("minimum bounds must not exceed maximum bounds")
    def contains(self, x: float, y: float) -> bool:
        return self.min_x <= x <= self.max_x and self.min_y <= y <= self.max_y
    def intersects(self, other: "Bounds") -> bool:
        return not (self.max_x < other.min_x or other.max_x < self.min_x or self.max_y < other.min_y or other.max_y < self.min_y)

@dataclass(frozen=True, slots=True)
class SpatialItem(Generic[T]):
    item_id: str
    x: float
    y: float
    payload: T

class _Node(Generic[T]):
    __slots__ = ("bounds", "depth", "items", "children")
    def __init__(self, bounds: Bounds, depth: int) -> None:
        self.bounds, self.depth = bounds, depth
        self.items: list[SpatialItem[T]] = []
        self.children: tuple[_Node[T], ...] | None = None

class Quadtree(Generic[T]):
    """Bounded point index with inclusive bounds and deterministic query order."""
    def __init__(self, bounds: Bounds, *, capacity: int = 16, max_depth: int = 12) -> None:
        if capacity < 1 or max_depth < 0:
            raise ValueError("capacity must be positive and max_depth non-negative")
        self.bounds, self.capacity, self.max_depth = bounds, capacity, max_depth
        self._root: _Node[T] = _Node(bounds, 0)
        self._items: dict[str, SpatialItem[T]] = {}
    def __len__(self) -> int:
        return len(self._items)
    def insert(self, item: SpatialItem[T]) -> None:
        if not item.item_id.strip():
            raise ValueError("item_id must be a non-empty string")
        if not math.isfinite(item.x) or not math.isfinite(item.y):
            raise ValueError("item coordinates must be finite")
        if not self.bounds.contains(item.x, item.y):
            raise ValueError("item lies outside quadtree bounds")
        if item.item_id in self._items:
            raise ValueError(f"duplicate item_id: {item.item_id}")
        self._insert(self._root, item)
        self._items[item.item_id] = item
    def _insert(self, node: _Node[T], item: SpatialItem[T]) -> None:
        if node.children is not None:
            self._insert(self._child_for(node, item.x, item.y), item)
            return
        if len(node.items) < self.capacity or node.depth >= self.max_depth:
            node.items.append(item)
            return
        children = self._split(node)
        if children is None:
            node.items.append(item)
            return
        node.children, existing, node.items = children, node.items, []
        for old in existing:
            self._insert(self._child_for(node, old.x, old.y), old)
        self._insert(self._child_for(node, item.x, item.y), item)
    def _split(self, node: _Node[T]) -> tuple[_Node[T], ...] | None:
        b = node.bounds
        mx, my = (b.min_x + b.max_x) / 2.0, (b.min_y + b.max_y) / 2.0
        if mx in (b.min_x, b.max_x) or my in (b.min_y, b.max_y):
            return None
        d = node.depth + 1
        return (_Node(Bounds(b.min_x,b.min_y,mx,my),d), _Node(Bounds(mx,b.min_y,b.max_x,my),d), _Node(Bounds(b.min_x,my,mx,b.max_y),d), _Node(Bounds(mx,my,b.max_x,b.max_y),d))
    @staticmethod
    def _child_for(node: _Node[T], x: float, y: float) -> _Node[T]:
        assert node.children is not None
        b = node.bounds
        east, north = x >= (b.min_x+b.max_x)/2.0, y >= (b.min_y+b.max_y)/2.0
        return node.children[(2 if north else 0) + (1 if east else 0)]
    def query(self, area: Bounds) -> list[SpatialItem[T]]:
        found: list[SpatialItem[T]] = []
        self._query(self._root, area, found)
        return sorted(found, key=lambda item: item.item_id)
    def _query(self, node: _Node[T], area: Bounds, found: list[SpatialItem[T]]) -> None:
        if not node.bounds.intersects(area):
            return
        found.extend(item for item in node.items if area.contains(item.x, item.y))
        if node.children is not None:
            for child in node.children:
                self._query(child, area, found)
    def remove(self, item_id: str) -> SpatialItem[T] | None:
        item = self._items.get(item_id)
        if item is None:
            return None
        self._remove(self._root, item)
        del self._items[item_id]
        self._collapse(self._root)
        return item
    def _remove(self, node: _Node[T], item: SpatialItem[T]) -> None:
        if node.children is None:
            node.items = [candidate for candidate in node.items if candidate.item_id != item.item_id]
            return
        self._remove(self._child_for(node, item.x, item.y), item)
    def _collapse(self, node: _Node[T]) -> None:
        if node.children is None:
            return
        for child in node.children:
            self._collapse(child)
        if all(child.children is None for child in node.children):
            combined = [item for child in node.children for item in child.items]
            if len(combined) <= self.capacity:
                node.items, node.children = combined, None
    def update(self, item: SpatialItem[T]) -> None:
        if not self.bounds.contains(item.x, item.y):
            raise ValueError("updated item lies outside quadtree bounds")
        if item.item_id not in self._items:
            raise KeyError(item.item_id)
        self.remove(item.item_id)
        self.insert(item)
    def clear(self) -> None:
        self._root = _Node(self.bounds, 0)
        self._items.clear()
    def items(self) -> Iterable[SpatialItem[T]]:
        return tuple(self._items[key] for key in sorted(self._items))
