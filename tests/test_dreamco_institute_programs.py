import json
import unittest

from tools.build_dreamco_institute_programs import OUTPUT, build


class DreamCoInstituteProgramTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = build()
        cls.programs = cls.payload["programs"]

    def test_every_division_and_masterbot_has_one_program(self):
        kinds = [row["kind"] for row in self.programs]
        self.assertEqual((kinds.count("division"), kinds.count("masterbot")), (55, 65))
        self.assertEqual(len({row["id"] for row in self.programs}), 120)

    def test_study_plans_are_personal_and_complete(self):
        plans = {json.dumps(row["semesters"]) for row in self.programs}
        self.assertEqual(len(plans), 120)
        for row in self.programs:
            stages = [stage["stage"] for stage in row["semesters"]]
            self.assertEqual(stages, [f"G{number}" for number in range(7)])
            self.assertIn(row["boundary"].rstrip("."), row["semesters"][0]["learn"])
            self.assertEqual(len(row["courses"]), 4)
            self.assertNotIn("{", json.dumps(row["semesters"]).replace('{"', ""))

    def test_people_agents_and_robots_can_all_enroll(self):
        self.assertEqual(
            [row["id"] for row in self.payload["learners"]], ["person", "ai", "robot"]
        )
        self.assertIn("not an accredited", self.payload["truth_boundary"])

    def test_published_file_is_current(self):
        self.assertEqual(json.loads(OUTPUT.read_text(encoding="utf-8")), self.payload)


if __name__ == "__main__":
    unittest.main()
