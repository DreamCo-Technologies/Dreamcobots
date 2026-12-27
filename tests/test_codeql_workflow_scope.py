import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/codeql.yml"


class CodeQLWorkflowScopeTests(unittest.TestCase):
    def test_pull_request_scan_paths_match_code_security_scope(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        push = source.split("  push:\n", 1)[1].split("  pull_request:", 1)[0]
        pull_request = source.split("  pull_request:\n", 1)[1].split("  schedule:", 1)[0]
        expected = (
            "server/**", "shared/**", "client/**", "website/**", "tools/**",
            "script/**", "scripts/**", "tests/**", "*.ts", "*.js", "*.mjs", "*.py",
            ".github/workflows/codeql.yml",
        )
        for pattern in expected:
            self.assertIn(f'"{pattern}"', push)
            self.assertIn(f'"{pattern}"', pull_request)

    def test_codeql_keeps_weekly_security_scan_and_write_permission(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('cron: "37 8 * * 2"', source)
        self.assertIn("security-events: write", source)
        self.assertIn("queries: security-extended", source)


if __name__ == "__main__":
    unittest.main()
