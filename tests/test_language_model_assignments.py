import json
import shutil
import tempfile
import unittest
from pathlib import Path

from buddy.learning.language_model_assignments import (
    CATALOG,
    FLEET,
    ROOT,
    assignment_page,
)
from buddy.learning.programming_language_registry import curriculum_rows


class LanguageModelAssignmentTests(unittest.TestCase):
    def test_full_exact_inventory_with_bounded_pages(self):
        first = assignment_page()
        page, collected = first, []
        while True:
            self.assertLessEqual(len(page["assignments"]), 200)
            collected.extend(page["assignments"])
            if page["next_cursor"] is None:
                break
            page = assignment_page(cursor=page["next_cursor"])
        self.assertEqual(first["model_count"], 120)
        self.assertEqual(first["language_count"], 121)
        self.assertEqual(len(collected), 120 * 121)
        self.assertEqual(len({r["assignment_id"] for r in collected}), len(collected))
        self.assertEqual(
            len({(r["model_id"], r["language_id"]) for r in collected}), len(collected)
        )
        self.assertEqual(
            {r["language_id"] for r in collected[:600]},
            {"python", "c", "cpp", "rust", "swift"},
        )
        self.assertTrue(all(r["priority"] == "core_language" for r in collected[:600]))
        self.assertTrue(
            all(not r["authorization"] and not r["mastery"] for r in collected)
        )
        self.assertTrue(
            all(r["weight_training"].startswith("BLOCKED") for r in collected)
        )
        self.assertEqual(first["blocked_assignments"], len(collected))
        self.assertEqual(first["verified_learning_assignments"], 0)
        lessons = {f"global-programming-languages:{r['id']}" for r in curriculum_rows()}
        self.assertTrue(all(r["scheduler_resource"] in lessons for r in collected))

    def test_page_replay_and_invalid_input(self):
        first = assignment_page(limit=5)
        self.assertEqual(first, assignment_page(limit=5))
        second = assignment_page(limit=2, cursor=first["next_cursor"])
        self.assertEqual(second["offset"], 5)
        self.assertEqual(second["snapshot"], first["snapshot"])
        self.assertNotEqual(second["assignments"][0], first["assignments"][0])
        for limit in (0, -1, 201, True, 1.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                assignment_page(limit=limit)
        for position in ("-1", "0001", "14520", "1x", "9999999999"):
            with self.subTest(position=position), self.assertRaises(ValueError):
                assignment_page(cursor=f"{first['snapshot']}:{position}")

    def test_stale_cursor_and_ineligible_catalog_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config").mkdir()
            for path in (FLEET, CATALOG):
                shutil.copyfile(ROOT / path, root / path)
            cursor = assignment_page(root, limit=5)["next_cursor"]
            with (root / CATALOG).open("a") as file:
                file.write("\n")
            with self.assertRaisesRegex(ValueError, "stale"):
                assignment_page(root, cursor=cursor)
            catalog = json.loads((root / CATALOG).read_text())
            catalog["languages"][0]["training_eligibility"] = "approved"
            (root / CATALOG).write_text(json.dumps(catalog))
            with self.assertRaisesRegex(ValueError, "cannot grant"):
                assignment_page(root)

    def test_duplicate_and_shared_model_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config").mkdir()
            shutil.copyfile(ROOT / CATALOG, root / CATALOG)
            fleet = json.loads((ROOT / FLEET).read_text())
            model = fleet["masterbot_models"][0]
            model["shared_trainable_weights"] = True
            (root / FLEET).write_text(json.dumps(fleet))
            with self.assertRaisesRegex(ValueError, "non-independent"):
                assignment_page(root)
            model["shared_trainable_weights"] = False
            fleet["masterbot_models"][1]["model_id"] = model["model_id"]
            (root / FLEET).write_text(json.dumps(fleet))
            with self.assertRaisesRegex(ValueError, "unique"):
                assignment_page(root)


if __name__ == "__main__":
    unittest.main()
