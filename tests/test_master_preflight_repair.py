from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch

from scripts import master_preflight_repair as preflight
from scripts.master_preflight_repair import rewrite_markdown_links
from tools.build_buddy_public_site import is_archival_repository_reconciliation_snapshot


class MarkdownLinkRepairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "docs").mkdir()
        (self.root / "reference").mkdir()
        (self.root / "docs" / "guide.md").write_text("", encoding="utf-8")
        (self.root / "reference" / "PRODUCT_ROADMAP.md").write_text("# Roadmap\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_unique_basename_is_rewritten_to_correct_relative_path(self):
        source = self.root / "docs" / "guide.md"
        text = "[roadmap](../missing/PRODUCT_ROADMAP.md#goals)"
        updated, repairs, unresolved = rewrite_markdown_links(text, source, self.root, apply=True)
        self.assertEqual(updated, "[roadmap](../reference/PRODUCT_ROADMAP.md#goals)")
        self.assertEqual(len(repairs), 1)
        self.assertEqual(unresolved, [])

    def test_ambiguous_basename_is_never_rewritten(self):
        source = self.root / "docs" / "guide.md"
        (self.root / "other").mkdir()
        (self.root / "other" / "PRODUCT_ROADMAP.md").write_text("# Other\n", encoding="utf-8")
        text = "[roadmap](../missing/PRODUCT_ROADMAP.md)"
        updated, repairs, unresolved = rewrite_markdown_links(text, source, self.root, apply=True)
        self.assertEqual(updated, text)
        self.assertEqual(repairs, [])
        self.assertEqual(unresolved, ["../missing/PRODUCT_ROADMAP.md"])

    def test_external_and_fragment_only_links_are_untouched(self):
        source = self.root / "docs" / "guide.md"
        text = "[site](https://example.com) [section](#part)"
        updated, repairs, unresolved = rewrite_markdown_links(text, source, self.root, apply=True)
        self.assertEqual(updated, text)
        self.assertEqual(repairs, [])
        self.assertEqual(unresolved, [])

    def test_truthful_zero_bug_boundary_is_not_flagged_as_a_claim(self):
        source = self.root / "policy.json"
        source.write_text(
            '{"truth_boundary":"No software process can guarantee zero bugs."}',
            encoding="utf-8",
        )
        with patch.object(preflight, "ROOT", self.root):
            result = preflight.check_trust([source])
        self.assertEqual(result.status, "PASS")

    def test_positive_zero_bug_claim_remains_blocked(self):
        source = self.root / "claim.md"
        source.write_text("Our product guarantees zero bugs.", encoding="utf-8")
        with patch.object(preflight, "ROOT", self.root):
            result = preflight.check_trust([source])
        self.assertEqual(result.status, "BLOCKED")

    def test_private_key_marker_without_key_material_is_not_a_secret(self):
        source = self.root / "marker.py"
        private_key_label = "PRIVATE" + " KEY"
        begin = "-----BEGIN " + private_key_label + "-----"
        source.write_text(f'SECRET_MARKER = "{begin}"\n', encoding="utf-8")
        with patch.object(preflight, "ROOT", self.root):
            result = preflight.check_trust([source])
        self.assertEqual(result.status, "PASS")

    def test_complete_private_key_pem_material_remains_blocked(self):
        source = self.root / "private.md"
        private_key_label = "PRIVATE" + " KEY"
        begin = "-----BEGIN " + private_key_label + "-----"
        end = "-----END " + private_key_label + "-----"
        body = "A" * 80  # base64-shaped test payload, not a real private key
        source.write_text("\n".join((begin, body, end, "")), encoding="utf-8")
        with patch.object(preflight, "ROOT", self.root):
            result = preflight.check_trust([source])
        self.assertEqual(result.status, "BLOCKED")

    def test_quoted_on_key_is_recognized_as_a_workflow_trigger(self):
        workflows = self.root / ".github" / "workflows"
        workflows.mkdir(parents=True)
        (workflows / "valid.yml").write_text(
            'name: Valid workflow\n"on":\n  workflow_dispatch:\njobs:\n  check:\n    runs-on: ubuntu-latest\n',
            encoding="utf-8",
        )
        with patch.object(preflight, "ROOT", self.root):
            result = preflight.check_workflows()
        self.assertEqual(result.status, "PASS")
        self.assertFalse(any("missing on trigger" in item for item in result.details))

    def test_branch_health_workflow_declares_read_only_resolve_input(self):
        workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "branch-health-daily.yml"
        source = workflow.read_text(encoding="utf-8")
        self.assertIn('"on":', source)
        self.assertIn("resolve:", source)
        self.assertIn("default: false", source)
        self.assertIn("contents: read", source)

    def test_only_dated_internal_reconciliation_snapshots_are_exempt(self):
        self.assertTrue(is_archival_repository_reconciliation_snapshot(
            "reports/reconciliation/repository-reconciliation-2026-12-15.json"
        ))
        self.assertFalse(is_archival_repository_reconciliation_snapshot(
            "reports/reconciliation/current.json"
        ))
        self.assertFalse(is_archival_repository_reconciliation_snapshot(
            "website/data/repository-reconciliation-2026-12-15.json"
        ))
        self.assertFalse(is_archival_repository_reconciliation_snapshot(
            "reports/reconciliation/repository-reconciliation-2026-02-30.json"
        ))


if __name__ == "__main__":
    unittest.main()
