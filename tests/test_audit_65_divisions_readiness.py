"""Tests for the 65-division readiness audit."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1] / "scripts" / "audit_65_divisions_readiness.py"
)
SPEC = importlib.util.spec_from_file_location("division_readiness_audit", SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(AUDIT)


class ReadinessAuditTests(unittest.TestCase):
    def test_frontmatter_requires_exact_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "division.md"
            path.write_text(
                "---\ndivision_id: 07\nlane_number: 07\nowner_repo: DreamCo-Technologies/Dreamcobots\ninput_schema: schema.json\n---\n",
                encoding="utf-8",
            )
            self.assertEqual(AUDIT.parse_frontmatter(path)["lane_number"], "07")

    def test_markdown_without_frontmatter_is_unmapped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.md"
            path.write_text("# Legacy spec\n", encoding="utf-8")
            self.assertIsNone(AUDIT.parse_frontmatter(path))

    def test_real_repository_audit_preserves_65_lane_boundaries(self) -> None:
        report = AUDIT.audit()
        self.assertRegex(report["source_commit_sha"], r"^[0-9a-f]{40}$")
        self.assertEqual(report["canonical_division_count"], 65)
        self.assertEqual(report["audited_division_count"], 65)
        self.assertEqual(report["domain_division_count"], 45)
        self.assertEqual(report["shared_platform_masterbot_count"], 20)
        runtime_states = {"TESTED", "CONNECTED", "VERIFIED", "PRODUCTION"}
        tested = [
            row for row in report["divisions"] if row["runtime_state"] in runtime_states
        ]
        self.assertEqual(report["runtime_tested_count"], len(tested))
        self.assertTrue(all(row["division_id"] <= 45 for row in tested))
        if not report["fleet_manifest_digest_matches"]:
            self.assertEqual(report["runtime_tested_count"], 0)
            self.assertEqual(report["blockers_by_code"]["RUNTIME_EVIDENCE_STALE"], 45)
        self.assertEqual(report["platform_profile_only_count"], 20)
        self.assertEqual(report["production_ready_count"], 0)
        self.assertEqual(report["status"], "BLOCKED")
        self.assertEqual(report["blockers_by_code"]["MODEL_WEIGHTS_NOT_TRAINED"], 65)
        self.assertEqual(
            report["blockers_by_code"]["PRIVATE_HOLDOUT_EVIDENCE_MISSING"], 65
        )

    def test_markdown_report_is_bound_to_the_same_audit_snapshot(self) -> None:
        report = AUDIT.audit()
        markdown = AUDIT.render_markdown(report)
        self.assertIn(report["source_commit_sha"], markdown)
        self.assertIn("Per-division status", markdown)
        self.assertEqual(
            markdown.count("| PRODUCTION_READY |"), report["production_ready_count"]
        )


if __name__ == "__main__":
    unittest.main()
