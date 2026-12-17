from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = {
    "master preflight": ROOT / ".github/workflows/master-preflight-gate.yml",
    "Markdown gap audit": ROOT / ".github/workflows/buddy-markdown-gap-audit.yml",
}


class ActionsQueueConcurrencyTests(unittest.TestCase):
    def test_read_only_validation_workflows_cancel_superseded_heads(self) -> None:
        for name, path in WORKFLOWS.items():
            with self.subTest(workflow=name):
                text = path.read_text(encoding="utf-8")
                self.assertIn("concurrency:", text)
                block = text.split("concurrency:", 1)[1].split("\\njobs:", 1)[0]
                self.assertIn("cancel-in-progress: true", block)
                self.assertNotIn("github.run_id", block)
                self.assertRegex(
                    block,
                    re.compile(
                        r"github\\.event\\.pull_request\\.number.*github\\.ref_name.*github\\.event_name",
                        re.DOTALL,
                    ),
                )

    def test_event_type_keeps_manual_and_automatic_runs_in_separate_groups(self) -> None:
        for name, path in WORKFLOWS.items():
            with self.subTest(workflow=name):
                text = path.read_text(encoding="utf-8")
                block = text.split("concurrency:", 1)[1].split("\\njobs:", 1)[0]
                self.assertIn("github.event_name", block)


if __name__ == "__main__":
    unittest.main()
