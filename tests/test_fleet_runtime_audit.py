"""Tests for tools/fleet_runtime_audit.py (bot states, regression gate, folder verdicts)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import fleet_runtime_audit as audit

from buddy.fleet_runtime.contract import PIECE_IDS, load_fixtures, load_manifests

FULL_EVIDENCE = {
    "connections": [
        {"id": "model_router", "status": "ok", "checked_at": "2026-10-06T00:00:00Z"}
    ],
    "benchmark_results": [{"label": "x", "value": 1}],
    "test_reference": "t",
    "security_result": "s",
    "build_result": "b",
    "runtime_result": "r",
    "approval_reference": "a",
    "deployment_reference": "d",
    "health_result": "h",
    "observability_reference": "o",
}


class ReportFormattingTests(unittest.TestCase):
    def test_generated_report_has_no_trailing_whitespace(self):
        status = {
            "summary": {
                "by_state": {},
                "bots": 0,
                "duplicates": 0,
                "placeholders": 0,
                "flags": {},
                "missing_pieces": {},
                "by_engine": {},
                "by_division": {},
            },
            "engine_unit_tests_passed": True,
            "deferred_generated_artifact_tests": list(
                audit.DEFERRED_GENERATED_ARTIFACT_TESTS
            ),
            "divisions": [],
            "code_folders": [],
            "bot_folders": [],
            "links": {
                "files_scanned": 0,
                "links_checked": 0,
                "broken_count": 0,
                "server_api_refs": [],
                "broken": [],
            },
        }
        report = audit.render_report(status, [])
        self.assertTrue(all(line == line.rstrip() for line in report.splitlines()))
        self.assertIn("tests/test_run_prospectus.py", report)
        self.assertIn("tests/test_file_prospectus.py", report)


class BotStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.audit_bots(unit_ok=True)["rows"]
        cls.by_slug = {r["slug"]: r for r in cls.rows}

    def test_every_bot_classified_with_all_pieces(self):
        self.assertEqual(len(self.rows), len(load_manifests()["bots"]))
        for r in self.rows:
            self.assertEqual(list(r["pieces"]), list(PIECE_IDS))
            self.assertIn(r["state"], audit.STATES_ALL)

    def test_no_production_without_evidence(self):
        counts = audit.summarise_bots(self.rows)["by_state"]
        self.assertEqual(counts["PRODUCTION"], 0)
        self.assertEqual(counts["VERIFIED"], 0)
        self.assertEqual(counts["CONNECTED"], 0)

    def test_tested_requires_hand_written_bot_specific_fixture(self):
        fixtures = load_fixtures(include_generated=False)["fixtures"]
        expected = {
            r["slug"]
            for r in self.rows
            if r["fixture_origin"] == "hand-written"
            and r["pieces"]["smoke_test"] is True
        }
        tested = {r["slug"] for r in self.rows if r["state"] == "TESTED"}
        self.assertEqual(tested, expected)
        self.assertTrue(
            all(
                fixtures[slug].get("origin", "hand-written") == "hand-written"
                for slug in tested
            )
        )

    def test_generated_fixture_never_promotes_bot_to_tested(self):
        generated = {
            slug
            for slug, fixture in load_fixtures()["fixtures"].items()
            if fixture.get("origin") == "generated"
        }
        self.assertTrue(generated)
        self.assertFalse(
            {r["slug"] for r in self.rows if r["state"] == "TESTED"} & generated
        )

    def test_generated_fixture_cannot_promote_even_with_complete_evidence(self):
        with mock.patch.object(audit, "load_evidence", return_value=FULL_EVIDENCE):
            rows = audit.audit_bots(unit_ok=True)["rows"]
        generated = [r for r in rows if r["fixture_origin"] == "generated"]
        self.assertTrue(generated)
        self.assertTrue(
            all(
                audit.STATE_RANK[r["state"]] < audit.STATE_RANK["TESTED"]
                for r in generated
            )
        )

    def test_unmapped_is_spec_only(self):
        for r in self.rows:
            if r["engine"] == "unmapped":
                self.assertEqual(r["state"], "SPEC_ONLY", r["slug"])

    def test_generated_fixture_does_not_promote_division_to_tested(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmp:
            divisions_path = Path(tmp) / "divisions.json"
            divisions_path.write_text(
                json.dumps(
                    {
                        "divisions": [
                            {
                                "name": "GeneratedOnly",
                                "bots": 1,
                                "smoke_bots": ["generated-bot"],
                                "run_policy": {"allowed": 1},
                                "triggerable": True,
                                "blocked_reason": None,
                                "sources": [],
                                "engines": ["workflow"],
                            }
                        ]
                    }
                )
            )
            rows = [
                {
                    "division": "GeneratedOnly",
                    "state": "IMPLEMENTED",
                    "fixture_origin": "generated",
                    "pieces": {"smoke_test": False},
                }
            ]
            with (
                mock.patch.object(audit, "DIVISIONS_PATH", divisions_path),
                mock.patch.object(audit, "FleetExecutor"),
                mock.patch.object(
                    audit, "load_fixtures", return_value={"fixtures": {}}
                ),
                mock.patch(
                    "buddy.fleet_runtime.divisions.division_smoke",
                    return_value={
                        "ran": 1,
                        "passed": True,
                        "results": [],
                    },
                ),
            ):
                result = audit.audit_divisions(rows, unit_ok=True)
        self.assertEqual(result[0]["state"], "IMPLEMENTED")

    def test_unit_test_failure_caps_at_implemented(self):
        rows = audit.audit_bots(unit_ok=False)["rows"]
        self.assertFalse(any(r["state"] == "TESTED" for r in rows))

    def test_evidence_ladder(self):
        slug = "ad-copy"  # drafting bot with a passing fixture
        cases = [
            ({}, "TESTED"),
            ({"connections": FULL_EVIDENCE["connections"]}, "CONNECTED"),
            (
                {
                    k: v
                    for k, v in FULL_EVIDENCE.items()
                    if k not in {"approval_reference"}
                },
                "VERIFIED",
            ),
            (FULL_EVIDENCE, "PRODUCTION"),
            ({**FULL_EVIDENCE, "benchmark_results": []}, "CONNECTED"),
            (
                {
                    **FULL_EVIDENCE,
                    "connections": [
                        {"id": "model_router", "status": "failed", "checked_at": "x"}
                    ],
                },
                "TESTED",
            ),
            ({"_invalid": True}, "BLOCKED"),
        ]
        for record, expected in cases:
            with mock.patch.object(
                audit,
                "load_evidence",
                lambda s, r=record: (r or None) if s == slug else None,
            ):
                rows = audit.audit_bots(unit_ok=True)["rows"]
            state = next(r["state"] for r in rows if r["slug"] == slug)
            self.assertEqual(state, expected, record.keys())

    def test_committed_baseline_has_no_regressions(self):
        baseline = json.loads(audit.BASELINE.read_text())
        links = {"broken": []}
        result = audit.compare_baseline(baseline, self.rows, links, drift=False)
        self.assertEqual(result["state_drops"], [])


class RegressionGateTests(unittest.TestCase):
    rows: ClassVar = [
        {"slug": "a", "state": "TESTED", "blocked_reasons": []},
        {"slug": "b", "state": "BLOCKED", "blocked_reasons": ["x"]},
    ]

    def test_detects_drop_new_link_and_drift(self):
        base = {
            "bots": {"a": "TESTED", "b": "IMPLEMENTED", "gone": "SPEC_ONLY"},
            "links_broken": ["old.html -> x"],
        }
        links = {
            "broken": [
                {"source": "old.html", "href": "x"},
                {"source": "new.html", "href": "y"},
            ]
        }
        result = audit.compare_baseline(base, self.rows, links, drift=True)
        self.assertEqual([d["slug"] for d in result["state_drops"]], ["b"])
        self.assertEqual(result["new_broken_links"], ["new.html -> y"])
        self.assertEqual(result["removed_bots"], ["gone"])
        self.assertFalse(result["ok"])

    def test_pre_existing_debt_passes(self):
        base = {
            "bots": {"a": "TESTED", "b": "BLOCKED"},
            "links_broken": ["old.html -> x"],
        }
        links = {"broken": [{"source": "old.html", "href": "x"}]}
        self.assertTrue(
            audit.compare_baseline(base, self.rows, links, drift=False)["ok"]
        )


class FolderVerdictTests(unittest.TestCase):
    def test_unit_test_runner_uses_discovery_for_non_package_tests_directory(self):
        with mock.patch.object(audit, "run", return_value={"code": 0}) as run:
            self.assertTrue(audit.unit_tests_pass(skip=False))
        command = run.call_args.args[0]
        self.assertEqual(command[1:4], ["-m", "unittest", "discover"])
        self.assertIn("test_fleet_runtime_executor.py", command)

    def test_unit_test_runner_reports_failure(self):
        with mock.patch.object(audit, "run", return_value={"code": 1}):
            self.assertFalse(audit.unit_tests_pass(skip=False))

    def test_generated_python_artifact_suites_are_deferred_for_every_importing_folder(
        self,
    ):
        probe = json.dumps(
            {"modules": 0, "failed": {}, "missing_deps": {}, "script_style": {}}
        )
        with mock.patch.object(
            audit,
            "run",
            return_value={"code": 0, "out": probe, "err": "", "timeout": False},
        ):
            result = audit.python_checks("tools", timeout=1, skip_tests=True)
        self.assertNotIn("tests/test_run_prospectus.py", result["test_files"])
        self.assertIn("tests/test_run_prospectus.py", result["deferred_tests"])
        self.assertIn(
            "tests/test_buddy_learning_os_connections.py", result["deferred_tests"]
        )

    def test_generated_node_catalog_suites_are_deferred_until_post_audit_refresh(self):
        tools_deferred = audit.deferred_node_tests_for("tools")
        website_deferred = audit.deferred_node_tests_for("website")
        self.assertIn("tests/bot-fleet-catalog.test.ts", tools_deferred)
        self.assertIn("tests/dreamco-search.test.ts", website_deferred)
        self.assertIn("tests/dream-search-page.test.mjs", website_deferred)
        self.assertNotIn(
            "tests/bot-fleet-catalog.test.ts", audit.node_tests_for("tools")
        )
        self.assertNotIn(
            "tests/dream-search-page.test.mjs", audit.node_tests_for("website")
        )

    def test_deferred_generated_artifact_tests_prevent_fully_tested_verdict(self):
        entry = {
            "code_files": 4,
            "tests": {"ran": True, "passed": 8, "failed": 0},
            "deferred_tests": [
                "tests/test_run_prospectus.py",
                "tests/test_file_prospectus.py",
            ],
        }
        self.assertEqual(audit.verdict(entry), "partial")

    def test_report_discloses_deferred_generated_artifact_tests(self):
        status = {
            "summary": {
                "by_state": {},
                "bots": 0,
                "duplicates": 0,
                "placeholders": 0,
                "flags": {},
                "missing_pieces": {},
                "by_engine": {},
                "by_division": {},
            },
            "engine_unit_tests_passed": True,
            "divisions": [],
            "code_folders": [
                {
                    "folder": "tools",
                    "verdict": "partial",
                    "code_files": 4,
                    "deferred_tests": [
                        "tests/test_run_prospectus.py",
                        "tests/test_file_prospectus.py",
                    ],
                    "tests": {
                        "ran": True,
                        "passed": 10,
                        "failed": 2,
                        "errors": 0,
                        "summary": "2 failed, 10 passed",
                        "failure_examples": [
                            "FAILED tests/test_example.py::test_one",
                            "FAILED tests/test_example.py::test_two",
                        ],
                    },
                }
            ],
            "bot_folders": [],
            "links": {
                "files_scanned": 0,
                "links_checked": 0,
                "broken_count": 0,
                "server_api_refs": [],
                "broken": [],
            },
        }
        report = audit.render_report(status, [])
        self.assertIn("deferred tests not run", report)
        self.assertIn("tests/test_run_prospectus.py", report)
        self.assertIn("tests/test_file_prospectus.py", report)
        self.assertIn("pytest failures:", report)
        self.assertIn("tests/test_example.py::test_one", report)

    def test_verdicts(self):
        v = audit.verdict
        self.assertEqual(v({"code_files": 0}), "empty")
        self.assertEqual(v({"code_files": 4}), "untested")
        self.assertEqual(
            v({"code_files": 4, "tests": {"ran": True, "passed": 5, "failed": 0}}),
            "working",
        )
        self.assertEqual(
            v({"code_files": 4, "tests": {"ran": True, "passed": 5, "failed": 1}}),
            "partial",
        )
        self.assertEqual(
            v({"code_files": 4, "tests": {"ran": True, "passed": 1, "failed": 4}}),
            "broken",
        )
        self.assertEqual(
            v({"code_files": 2, "import_probe": {"modules": 2, "failed": 2}}), "broken"
        )
        self.assertEqual(
            v({"code_files": 4, "tests": {"ran": True, "passed": 5}, "type_errors": 3}),
            "partial",
        )
        self.assertEqual(
            v(
                {
                    "code_files": 4,
                    "tests": {"ran": False, "reason": "no tests collected"},
                }
            ),
            "untested",
        )

    def test_parse_pytest(self):
        res = {
            "code": 1,
            "out": (
                "FAILED tests/test_buddy_example.py::test_repair - AssertionError: mismatch\n"
                "ERROR tests/test_buddy_os_example.py::test_import - ImportError: missing dependency\n"
                "== 1 failed, 107 passed, 1 error in 2.65s =="
            ),
            "err": "",
            "timeout": False,
        }
        parsed = audit.parse_pytest(res)
        self.assertEqual(parsed["failed"], 1)
        self.assertEqual(parsed["errors"], 1)
        self.assertEqual(len(parsed["failure_examples"]), 2)
        self.assertIn("test_repair", parsed["failure_examples"][0])
        self.assertFalse(
            audit.parse_pytest(
                {"code": 5, "out": "no tests ran in 0.00s", "err": "", "timeout": False}
            )["ran"]
        )
        self.assertTrue(
            audit.parse_pytest(
                {"code": None, "out": "", "err": "timeout", "timeout": True}
            )["timeout"]
        )


class StatusFileTests(unittest.TestCase):
    def test_committed_status_is_consistent(self):
        status = json.loads(audit.STATUS.read_text())
        self.assertEqual(status["schema"], "dreamco.fleet_runtime_status.v1")
        self.assertEqual(len(status["bots"]), status["summary"]["bots"])
        self.assertEqual(
            sum(status["summary"]["by_state"].values()), status["summary"]["bots"]
        )
        self.assertEqual(status["summary"]["by_state"]["PRODUCTION"], 0)
        self.assertEqual(status["bot_columns"], audit.BOT_COLUMNS)
        self.assertEqual(status["contract_pieces"], list(PIECE_IDS))
        self.assertNotIn("generated_at", status)

    def test_dashboard_page_wired(self):
        html = (ROOT / "website" / "fleet-runtime.html").read_text()
        js = (ROOT / "website" / "fleet-runtime.js").read_text()
        nav = (ROOT / "website" / "nav.js").read_text()
        self.assertIn('src="nav.js"', html)
        self.assertIn("fleet-runtime.js", html)
        self.assertIn("data/fleet-runtime-status.json", js)
        self.assertIn("'bot-' + slug", js)
        self.assertIn("fleet-runtime.html", nav)
        for control in (
            "fr-search",
            "fr-state-filter",
            "fr-division-filter",
            "fr-engine-filter",
            "fr-bot-table",
            "fr-division-table",
        ):
            self.assertIn(f'id="{control}"', html)


if __name__ == "__main__":
    unittest.main()
