from __future__ import annotations

import unittest

from buddy.review.code_reviewer import audit_content, audit_python, protected_path


class CodeReviewerTests(unittest.TestCase):
    def test_protected_paths_are_detected(self):
        self.assertTrue(protected_path(".github/workflows/release.yml"))
        self.assertTrue(protected_path("tools/pr_recovery_engine.py"))
        findings = audit_content(".github/workflows/release.yml", "name: release\n")
        self.assertEqual(findings[0].rule, "policy.protected_path")
        self.assertEqual(findings[0].severity, "BLOCKING")

    def test_secret_values_are_not_echoed(self):
        token = "ghp_" + "a" * 36
        findings = audit_content("buddy/example.py", f"TOKEN = '{token}'\n")
        self.assertEqual(findings[0].rule, "security.secret_pattern")
        self.assertNotIn(token, findings[0].message)
        self.assertNotIn(token, repr(findings[0]))

    def test_python_syntax_and_shell_true_are_blocking(self):
        syntax = audit_python("broken.py", "def broken(:\n")
        self.assertEqual(syntax[0].rule, "python.syntax")
        shell = audit_python("unsafe.py", "import subprocess\nsubprocess.run('echo hi', shell=True)\n")
        self.assertTrue(any(item.rule == "python.shell_true" and item.severity == "BLOCKING" for item in shell))

    def test_bare_except_is_warning(self):
        findings = audit_python("broad.py", "try:\n    work()\nexcept:\n    pass\n")
        self.assertTrue(any(item.rule == "python.bare_except" and item.severity == "WARNING" for item in findings))


if __name__ == "__main__":
    unittest.main()
