import unittest
from scripts.arena_teacher_distill import approved_providers, build_preferences, build_repair_prompt, clean_room_check, compiler_error_text, extract_code, load_tasks, merge_hidden_tests, teacher_prompt, validate_task

class ArenaTeacherDistillTests(unittest.TestCase):
    def setUp(self):
        self.task = {
            "task_id": "VC-TEST-001", "domain": "vibe_coding",
            "prompt": "Read one line and print it unchanged.",
            "source_rights_status": "dreamco_owned", "permission_to_derive": True,
            "holdout": False, "contains_answer_key": False, "sensitive": False,
            "languages": ["python", "c", "rust", "swift"],
            "examples": [{"stdin": "hello\n", "expected_stdout": "hello\n"}],
            "hidden_test_cases": [{"stdin": "secret\n", "expected_stdout": "secret\n"}],
        }

    def test_valid_task(self):
        self.assertEqual(validate_task(self.task), [])

    def test_hidden_assertions_are_not_sent_to_teachers(self):
        system, user = teacher_prompt(self.task, "python")
        self.assertNotIn("secret", user)
        self.assertIn("hello", user)

    def test_private_hidden_tests_merge_without_entering_teacher_prompt(self):
        import json
        import tempfile
        from pathlib import Path
        task = {**self.task, "hidden_test_cases": []}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "hidden.json"
            path.write_text(json.dumps({"VC-TEST-001": [{"stdin": "secret\n", "expected_stdout": "secret\n"}]}))
            merge_hidden_tests([task], path)
        self.assertEqual(len(task["hidden_test_cases"]), 1)
        self.assertNotIn("secret", teacher_prompt(task, "python")[1])

    def test_prompt_paths_outside_approved_directories_are_rejected(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prompts.jsonl"
            path.write_text("{}\n")
            with self.assertRaises(PermissionError):
                load_tasks(path, 1)

    def test_compiler_repair_only_uses_compiler_errors(self):
        self.assertIn("expected ';'", compiler_error_text({"cases": [{"compiled": False, "repair_error": "error: expected ';'"}]}))
        self.assertIsNone(compiler_error_text({"cases": [{"compiled": False, "repair_error": "SANDBOX_REQUIRED"}]}))

    def test_compiler_repair_prompt_omits_hidden_assertions(self):
        system, user = build_repair_prompt(self.task, "c", "int main(void) { return 0; }", "error: expected ';'")
        self.assertIn("hello", user)
        self.assertNotIn("secret", user)

    def test_known_license_markers_fail_closed(self):
        self.assertFalse(clean_room_check("/* MIT License */\nint main(void) { return 0; }")[0])
        self.assertFalse(clean_room_check("// Copyright (c) 2026\nint main(void) { return 0; }")[0])
        self.assertTrue(clean_room_check("int main(void) { return 0; }")[0])

    def test_holdout_and_unknown_rights_are_rejected(self):
        self.assertIn("holdout_or_answer_key_not_excluded", validate_task({**self.task, "holdout": True}))
        self.assertIn("source_rights_not_approved", validate_task({**self.task, "source_rights_status": "unknown"}))

    def test_unhashable_language_values_fail_closed(self):
        self.assertIn("invalid_languages", validate_task({**self.task, "languages": [{}]}))

    def test_missing_permission_is_rejected(self):
        self.assertIn("permission_to_derive_missing", validate_task({**self.task, "permission_to_derive": False}))

    def test_multiple_code_blocks_are_rejected(self):
        fence = chr(96) * 3
        with self.assertRaises(ValueError):
            extract_code(fence + "python\nprint(1)\n" + fence + "\n" + fence + "python\nprint(2)\n" + fence, "python")

    def test_language_fence_is_extracted(self):
        fence = chr(96) * 3
        self.assertEqual(extract_code(fence + "rust\nfn main() {}\n" + fence, "rust"), "fn main() {}")

    def test_provider_policy_fails_closed_until_both_approved(self):
        policy = {"providers": {"openai": {"enabled": False}, "xai": {"enabled": False}}}
        with self.assertRaises(PermissionError):
            approved_providers(policy, {})

    def test_canonical_teacher_permissions_default_deny_blocks_all(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            permissions = Path(tmp) / "permissions.json"
            permissions.write_text(json.dumps({
                "schema": "dreamco.buddy_teacher_permissions.v1",
                "default": "DENY",
                "blocked_teachers": ["*"],
                "approved_teachers": [],
            }))
            with self.assertRaises(PermissionError):
                approved_providers({"providers": {}}, {}, permissions)

    def test_preference_pair_is_only_provisional_and_not_trainable(self):
        base = {
            "task_id": "VC-TEST-001", "language": "python",
            "sandbox": {"passed": True, "mean_score": 90, "environment": "same"},
            "code_sha256": "a" * 64, "teacher": "openai",
        }
        other = {**base, "teacher": "xai", "sandbox": {"passed": False, "mean_score": 0, "environment": "same"}, "code_sha256": "b" * 64}
        pair = build_preferences([base, other])[0]
        self.assertEqual(pair["status"], "preference_candidate_requires_human_review")
        self.assertFalse(pair["training_eligible"])


if __name__ == "__main__":
    unittest.main()
