import unittest
from scripts.arena_teacher_task_factory import (
    build_adversarial_test_prompt, build_task_generation_prompt,
    parse_json_response, validate_challenge_provenance, validate_generated_payload,
)

class ArenaTeacherTaskFactoryTests(unittest.TestCase):
    def setUp(self):
        self.challenge = {
            "id": "RE-BIN-001", "track": "reverse_engineering",
            "title": "Binary header parser",
            "objective": "Parse a bounded fixed-width header and reject invalid lengths.",
            "input_contract": "Hex-encoded bytes on stdin.",
            "output_contract": "Print normalized fields or a stable error code.",
            "correctness_dimensions": ["length validation", "endianness", "truncation"],
            "source_rights_status": "dreamco_owned",
            "permission_to_derive": True,
            "provenance_reference": "dreamco://approved-challenge/RE-BIN-001",
            "owner_approval_id": "DREAMCO-OWNER-APPROVAL-001",
        }

    def test_challenge_provenance_requires_explicit_rights_and_owner_approval(self):
        self.assertEqual(
            validate_challenge_provenance(self.challenge),
            ("dreamco_owned", "dreamco://approved-challenge/RE-BIN-001", "DREAMCO-OWNER-APPROVAL-001"),
        )
        for patch in (
            {"source_rights_status": "unknown"},
            {"permission_to_derive": False},
            {"provenance_reference": ""},
            {"owner_approval_id": ""},
        ):
            with self.subTest(patch=patch), self.assertRaises(PermissionError):
                validate_challenge_provenance({**self.challenge, **patch})

    def test_parse_json_object_from_fenced_response(self):
        fence = chr(96) * 3
        parsed = parse_json_response(fence + "json\n{\"prompt\":\"p\"}\n" + fence)
        self.assertEqual(parsed["prompt"], "p")

    def test_task_prompt_requests_four_standard_library_references(self):
        system, user = build_task_generation_prompt(self.challenge)
        self.assertIn("python, c, rust, swift", user)
        self.assertIn("standard library", system.lower())

    def test_adversarial_prompt_does_not_include_reference_code_or_hidden_tests(self):
        task = {
            "prompt": "parse a header",
            "examples": [{"stdin": "00", "expected_stdout": "bad"}],
            "reference_solutions": {"python": "REFERENCE-SENTINEL"},
            "hidden_test_cases": [{"stdin": "HIDDEN-SENTINEL", "expected_stdout": "x"}],
        }
        system, user = build_adversarial_test_prompt(task)
        self.assertIn("Public examples", user)
        self.assertNotIn("reference_solutions", user)
        self.assertNotIn("REFERENCE-SENTINEL", system + user)
        self.assertNotIn("HIDDEN-SENTINEL", system + user)

    def test_reference_solutions_must_cover_all_four_languages(self):
        payload = {
            "prompt": "p",
            "examples": [{"stdin": "", "expected_stdout": ""}],
            "reference_solutions": {"python": "print(1)"},
        }
        with self.assertRaises(ValueError):
            validate_generated_payload(payload)


if __name__ == "__main__":
    unittest.main()
