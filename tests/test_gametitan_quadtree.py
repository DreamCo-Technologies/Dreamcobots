from __future__ import annotations

import random
import unittest

from buddy.gaming.spatial import Bounds, Quadtree, SpatialItem


class QuadtreeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tree: Quadtree[str] = Quadtree(
            Bounds(0, 0, 100, 100),
            capacity=2,
            max_depth=8,
        )

    def test_insert_query_and_deterministic_order(self) -> None:
        items = (("z", 10, 10), ("b", 50, 50), ("a", 90, 90), ("m", 51, 49))
        for item_id, x, y in items:
            self.tree.insert(SpatialItem(item_id, x, y, item_id))

        found = self.tree.query(Bounds(45, 45, 55, 55))
        self.assertEqual([item.item_id for item in found], ["b", "m"])

    def test_split_line_and_root_edges_are_inclusive(self) -> None:
        items = (("origin", 0, 0), ("mid", 50, 50), ("edge", 100, 100))
        for item_id, x, y in items:
            self.tree.insert(SpatialItem(item_id, x, y, item_id))

        found = self.tree.query(Bounds(50, 50, 100, 100))
        self.assertEqual({item.item_id for item in found}, {"mid", "edge"})
        self.assertEqual(len(self.tree.query(Bounds(0, 0, 0, 0))), 1)

    def test_duplicate_and_out_of_bounds_are_rejected(self) -> None:
        self.tree.insert(SpatialItem("one", 1, 1, "first"))

        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.tree.insert(SpatialItem("one", 2, 2, "second"))

        with self.assertRaisesRegex(ValueError, "outside"):
            self.tree.insert(SpatialItem("outside", 101, 1, "bad"))

    def test_remove_update_and_clear(self) -> None:
        self.tree.insert(SpatialItem("one", 10, 10, "old"))
        removed = self.tree.remove("one")
        self.assertIsNotNone(removed)
        self.assertEqual(removed.payload, "old")
        self.assertIsNone(self.tree.remove("missing"))

        self.tree.insert(SpatialItem("two", 10, 10, "before"))
        self.tree.update(SpatialItem("two", 90, 90, "after"))
        found = self.tree.query(Bounds(80, 80, 100, 100))
        self.assertEqual(found[0].payload, "after")

        with self.assertRaises(ValueError):
            self.tree.update(SpatialItem("two", 101, 90, "invalid"))

        self.assertEqual(len(self.tree), 1)
        self.tree.clear()
        self.assertEqual(len(self.tree), 0)

    def test_randomized_queries_match_linear_scan(self) -> None:
        rng = random.Random(20261215)
        values = []

        for index in range(500):
            item = SpatialItem(
                f"item-{index:04d}",
                rng.uniform(0, 100),
                rng.uniform(0, 100),
                index,
            )
            values.append(item)
            self.tree.insert(item)

        for _ in range(40):
            x1, x2 = sorted((rng.uniform(0, 100), rng.uniform(0, 100)))
            y1, y2 = sorted((rng.uniform(0, 100), rng.uniform(0, 100)))
            area = Bounds(x1, y1, x2, y2)
            expected = {
                item.item_id for item in values if area.contains(item.x, item.y)
            }
            actual = {item.item_id for item in self.tree.query(area)}
            self.assertEqual(actual, expected)

    def test_invalid_bounds_and_configuration_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            Bounds(2, 0, 1, 1)

        with self.assertRaises(ValueError):
            Quadtree(Bounds(0, 0, 1, 1), capacity=0)

        with self.assertRaises(ValueError):
            Quadtree(Bounds(0, 0, 1, 1), max_depth=-1)


if __name__ == "__main__":
    unittest.main()
