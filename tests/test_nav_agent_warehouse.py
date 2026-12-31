"""Agent Warehouse page and nav link stay honest about live versus seed status."""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "website" / "agent-warehouse.html"
NAV = ROOT / "website" / "nav.js"


class AgentWarehousePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = PAGE.read_text(encoding="utf-8")
        cls.nav = NAV.read_text(encoding="utf-8")
        match = re.search(r"<script>(.*)</script>", cls.html, re.S)
        if not match:
            raise AssertionError("inline script missing")
        cls.script = match.group(1)

    def test_nav_links_the_warehouse_without_replacing_buddy_command_center(self) -> None:
        self.assertIn("agent-warehouse.html", self.nav)
        self.assertIn("buddy-command-center.html", self.nav)
        self.assertNotIn("sk-", self.html)
        self.assertNotIn("ghp_", self.html)
        self.assertNotIn("github_pat_", self.html)

    def test_floor_names_every_station_and_states_the_control_boundary(self) -> None:
        for name in ("Muse", "ChatGPT / Codex", "Claude", "Google Antigravity", "Grok"):
            self.assertIn(name, self.html)
        self.assertIn("does not press anyone's buttons", self.html)
        self.assertIn("Muse executes its assigned task directly", self.html)
        self.assertIn("Sample assignment — live GitHub data unavailable", self.html)
        self.assertIn("localStorage", self.script)
        self.assertIn("api.github.com", self.script)
        self.assertNotRegex(self.script, r"""['"`]/api/""")

    def test_team_rules_are_visible_and_embedded_for_prompts(self) -> None:
        for snippet in (
            "One issue, one owner, one branch, one pull request",
            "No overlapping batch merges",
            "Reviewer is not the author",
            "exact head commit",
            "Never merge a draft as-is",
        ):
            self.assertIn(snippet, self.html)
        self.assertIn("rulesText()", self.script)
        self.assertIn("buildPrompt", self.script)

    def test_controls_are_wired_and_script_parses(self) -> None:
        for control in ("refresh-btn", "reset-btn", "copy-prompt-btn", "close-detail-btn", "assignment-search", "prompt-text", "github-assign-link"):
            self.assertIn(control, self.html)
            self.assertIn(control, self.script)
        import tempfile
        path = Path(tempfile.gettempdir()) / "agent-warehouse-check.js"
        path.write_text(self.script, encoding="utf-8")
        try:
            subprocess.run(["node", "--check", str(path)], check=True, capture_output=True, text=True)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
