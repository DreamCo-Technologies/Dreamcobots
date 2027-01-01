"""Everything from the earlier colleges must be carried into the AI College, with nothing dropped."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_ai_college_carryover as carry

REG = json.loads((ROOT / "config/ai-college-carryover.json").read_text())
ITEMS = {i["id"]: i for i in REG["items"]}
PAGE = (ROOT / "docs/AI_COLLEGE_CARRYOVER.md").read_text()
PLAN = (ROOT / "docs/AI_COLLEGE_MASTER_PLAN.md").read_text()
ROADMAP = (ROOT / "docs/FLEET_TRAINING_ROADMAP.md").read_text()


class CarryoverTests(unittest.TestCase):
    def test_generated_files_are_current(self):
        out = subprocess.run(
            [sys.executable, "tools/build_ai_college_carryover.py", "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_every_item_is_complete_and_points_somewhere_real(self):
        self.assertEqual(len(ITEMS), len(REG["items"]), "duplicate ids")
        for cid, item in ITEMS.items():
            self.assertRegex(cid, r"^C-\d{3}$")
            self.assertIn(item["group"], carry.GROUPS, cid)
            self.assertIn(item["before_merge"], {"present", "partial", "missing"}, cid)
            self.assertGreater(len(item["says"]), 20, cid)
            if item["source"] != "memory":
                self.assertTrue(
                    (ROOT / item["source"]).exists(), f"{cid}: {item['source']}"
                )
            if item["enforced_by"]:
                self.assertTrue(
                    (ROOT / item["enforced_by"]).exists(),
                    f"{cid}: {item['enforced_by']}",
                )
            for where in item["now_in"]:
                path, _, _anchor = where.partition("#")
                self.assertTrue((ROOT / path).exists(), f"{cid}: {path}")

    def test_every_item_appears_on_the_page_and_in_the_college(self):
        for cid in ITEMS:
            self.assertIn(f"### {cid}", PAGE)
        # The master plan and roadmap must point at the carried rules, not just exist.
        self.assertIn("## How the earlier colleges fit", PLAN)
        self.assertIn("AI_COLLEGE_CARRYOVER.md", PLAN)
        cited = set(re.findall(r"C-\d{3}", PLAN + ROADMAP))
        groups_cited = {ITEMS[c]["group"] for c in cited if c in ITEMS}
        self.assertEqual(
            groups_cited,
            set(carry.GROUPS),
            "every group must be cited from the college",
        )
        courses = json.loads((ROOT / "config/bot-training-courses.json").read_text())
        self.assertEqual(
            courses["college_standard"], "config/ai-college-carryover.json"
        )

    def test_no_list_from_the_old_curriculum_is_dropped(self):
        bcc = json.loads((ROOT / carry.BCC).read_text())
        self.assertEqual(ITEMS["C-021"]["values"], bcc["learning_loop"])
        self.assertEqual(ITEMS["C-022"]["values"], bcc["teaching_standard"]["sequence"])
        self.assertEqual(
            ITEMS["C-023"]["values"], bcc["teaching_standard"]["artifacts"]
        )
        self.assertEqual(ITEMS["C-024"]["values"], bcc["assessment_types"])
        self.assertEqual(ITEMS["C-025"]["values"], bcc["cross_domain_capabilities"])
        self.assertEqual(ITEMS["C-030"]["values"], bcc["mastery_rules"])
        self.assertEqual(
            [d["id"] for d in ITEMS["C-100"]["values"]],
            [d["id"] for d in bcc["domains"]],
        )
        # Every part of the old curriculum file has a home. A new key there fails this test until it is carried.
        covers = {
            "schema": [],
            "mission": ["C-004"],
            "unlock": ["C-004", "C-015"],
            "learning_loop": ["C-021"],
            "mastery_rules": ["C-030"],
            "domains": ["C-100"],
            "cross_domain_capabilities": ["C-025"],
            "assessment_types": ["C-024"],
            "adaptation": ["C-018"],
            "evidence": ["C-054"],
            "college_scope": ["C-003"],
            "truth_rule": ["C-005"],
            "source_coverage": ["C-053"],
            "progression_policy": ["C-014", "C-015", "C-016"],
            "teaching_standard": ["C-001", "C-002", "C-003", "C-022", "C-023"],
        }
        self.assertEqual(set(bcc), set(covers))
        self.assertEqual(
            set(bcc["progression_policy"]),
            {"parallel_start", "advanced_gate", "professional_practice"},
        )
        self.assertEqual(
            set(bcc["teaching_standard"]),
            {"teacher", "sequence", "artifacts", "evaluation", "no_degree_claim"},
        )
        for ids in covers.values():
            for cid in ids:
                self.assertIn(cid, ITEMS)

    def test_routing_policy_and_subject_program_are_carried_whole(self):
        ftp = json.loads((ROOT / carry.FTP).read_text())
        self.assertEqual(ITEMS["C-006"]["values"], ftp["prohibited_shortcuts"])
        self.assertEqual(ITEMS["C-041"]["values"]["course_rules"], ftp["course_rules"])
        self.assertEqual(set(ITEMS["C-041"]["values"]["tiers"]), set(ftp["tier_order"]))
        sgp = json.loads((ROOT / carry.SGP).read_text())
        for key in (
            "coverage_rules",
            "benchmark_dimensions",
            "initial_subject_families",
        ):
            self.assertEqual(ITEMS["C-101"]["values"][key], sgp[key])

    def test_all_seven_method_colleges_and_100_methods_are_carried(self):
        colleges = ITEMS["C-080"]["values"]
        self.assertEqual([c["college"] for c in colleges], list(range(7)))
        methods = ITEMS["C-081"]["values"]
        self.assertEqual([m["n"] for m in methods], list(range(1, 101)))
        self.assertEqual(methods[0]["method"], "First-order Markov chain.")
        self.assertEqual(methods[-1]["method"], "Active Inference.")

    def test_key_numbers_survive(self):
        text = json.dumps(REG)
        for needle in (
            "54,342,144",
            "18,838",
            "512/12/8/1376/32000",
            "3.0",
            "C or better",
            "at least three",
            "90%",
        ):
            self.assertIn(needle, text, needle)
        self.assertEqual(ITEMS["C-030"]["values"]["minimum_subject_mastery"], 0.9)

    def test_counts_are_honest(self):
        c = REG["counts"]
        self.assertEqual(c["items"], len(ITEMS))
        self.assertEqual(
            c["before_merge_present"]
            + c["before_merge_partial"]
            + c["before_merge_missing"],
            len(ITEMS),
        )
        self.assertEqual(
            c["written_rule_only"],
            sum(1 for i in ITEMS.values() if not i["enforced_by"]),
        )
        self.assertIn(
            f"Of the {len(ITEMS)} items, {c['written_rule_only']} are written rules",
            PLAN,
        )


if __name__ == "__main__":
    unittest.main()
