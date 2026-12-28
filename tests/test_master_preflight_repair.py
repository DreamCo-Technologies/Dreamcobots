from __future__ import annotations

import json
import subprocess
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
        (self.root / "reference" / "PRODUCT_ROADMAP.md").write_text(
            "# Roadmap\n", encoding="utf-8"
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_unique_basename_is_rewritten_to_correct_relative_path(self):
        source = self.root / "docs" / "guide.md"
        text = "[roadmap](../missing/PRODUCT_ROADMAP.md#goals)"
        updated, repairs, unresolved = rewrite_markdown_links(
            text, source, self.root, apply=True
        )
        self.assertEqual(updated, "[roadmap](../reference/PRODUCT_ROADMAP.md#goals)")
        self.assertEqual(len(repairs), 1)
        self.assertEqual(unresolved, [])

    def test_ambiguous_basename_is_never_rewritten(self):
        source = self.root / "docs" / "guide.md"
        (self.root / "other").mkdir()
        (self.root / "other" / "PRODUCT_ROADMAP.md").write_text(
            "# Other\n", encoding="utf-8"
        )
        text = "[roadmap](../missing/PRODUCT_ROADMAP.md)"
        updated, repairs, unresolved = rewrite_markdown_links(
            text, source, self.root, apply=True
        )
        self.assertEqual(updated, text)
        self.assertEqual(repairs, [])
        self.assertEqual(unresolved, ["../missing/PRODUCT_ROADMAP.md"])

    def test_external_and_fragment_only_links_are_untouched(self):
        source = self.root / "docs" / "guide.md"
        text = "[site](https://example.com) [section](#part)"
        updated, repairs, unresolved = rewrite_markdown_links(
            text, source, self.root, apply=True
        )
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
        begin = "-----BEGIN " + "PRIVATE KEY-----"
        source.write_text(f'SECRET_MARKER = "{begin}"\n', encoding="utf-8")
        with patch.object(preflight, "ROOT", self.root):
            result = preflight.check_trust([source])
        self.assertEqual(result.status, "PASS")

    def test_complete_private_key_pem_material_remains_blocked(self):
        source = self.root / "private.md"
        begin = "-----BEGIN " + "PRIVATE KEY-----"
        end = "-----END " + "PRIVATE KEY-----"
        body = "A" * 80  # base64-shaped test payload, not a real private key
        source.write_text(f"{begin}\n{body}\n{end}\n", encoding="utf-8")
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
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github"
            / "workflows"
            / "branch-health-daily.yml"
        )
        source = workflow.read_text(encoding="utf-8")
        self.assertIn('"on":', source)
        self.assertIn("resolve:", source)
        self.assertIn("default: false", source)
        self.assertIn("contents: read", source)

    def test_only_dated_internal_reconciliation_snapshots_are_exempt(self):
        self.assertTrue(
            is_archival_repository_reconciliation_snapshot(
                "reports/reconciliation/repository-reconciliation-2026-12-15.json"
            )
        )
        self.assertFalse(
            is_archival_repository_reconciliation_snapshot(
                "reports/reconciliation/current.json"
            )
        )
        self.assertFalse(
            is_archival_repository_reconciliation_snapshot(
                "website/data/repository-reconciliation-2026-12-15.json"
            )
        )
        self.assertFalse(
            is_archival_repository_reconciliation_snapshot(
                "reports/reconciliation/repository-reconciliation-2026-02-30.json"
            )
        )


class ContinuousAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, text=True
            ).strip()

        self.git = git
        git("init", "-q", "-b", "main")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.invalid")
        (self.root / "initial.txt").write_text("base", encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "base")
        self.base = git("rev-parse", "HEAD")

    def test_change_inventory_is_nul_delimited_untruncated_and_includes_deletions(self):
        files = {
            f"long folder/test file {i:03d} " + "x" * 65 + ".py" for i in range(140)
        }
        for name in files:
            target = self.root / name
            target.parent.mkdir(exist_ok=True)
            target.write_text("# fixture", encoding="utf-8")
        (self.root / "initial.txt").unlink()
        self.git("add", "-A")
        self.git("commit", "-qm", "many changed paths")
        head = self.git("rev-parse", "HEAD")
        actual = preflight.changed_files(self.base, head, root=self.root)
        self.assertEqual(actual, files | {"initial.txt"})
        self.assertGreater(sum(len(name) for name in actual), 8000)

    def test_exact_input_rejects_missing_mismatched_or_dirty_revision(self):
        clean = preflight.validate_input_revision(
            self.base, self.base, None, changed_only=True, root=self.root
        )
        self.assertEqual(clean.status, "PASS")
        missing = preflight.validate_input_revision(
            None, self.base, None, changed_only=True, root=self.root
        )
        self.assertEqual(missing.status, "BLOCKED")
        (self.root / "initial.txt").write_text("changed", encoding="utf-8")
        dirty = preflight.validate_input_revision(
            self.base, self.base, None, changed_only=True, root=self.root
        )
        self.assertEqual(dirty.status, "BLOCKED")
        self.assertFalse(dirty.evidence["tracked_tree_clean"])
        self.git("add", ".")
        self.git("commit", "-qm", "updated")
        mismatch = preflight.validate_input_revision(
            self.base, self.base, None, changed_only=True, root=self.root
        )
        self.assertEqual(mismatch.status, "BLOCKED")
        self.assertNotEqual(mismatch.evidence["checked_head_sha"], self.base)

    def test_merge_pr_input_requires_exact_both_parents(self):
        self.git("switch", "-qc", "feature")
        (self.root / "feature.txt").write_text("feature", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "feature")
        pr_head = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "main")
        self.git("merge", "--no-ff", "-qm", "integration", "feature")
        merged = self.git("rev-parse", "HEAD")
        validated = preflight.validate_input_revision(
            self.base, merged, pr_head, changed_only=True, root=self.root
        )
        self.assertEqual(validated.status, "PASS")
        rejected = preflight.validate_input_revision(
            self.base, merged, self.base, changed_only=True, root=self.root
        )
        self.assertEqual(rejected.status, "BLOCKED")

    def test_privileged_event_checkout_is_blocked_even_if_branch_name_is_main(self):
        workflows = self.root / ".github/workflows"
        workflows.mkdir(parents=True)
        (workflows / "unsafe.yml").write_text(
            "name: unsafe\non:\n  workflow_run:\n    branches: [main]\n"
            "jobs:\n  repair:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - uses: actions/checkout@v7\n        with:\n"
            "          ref: ${{ github.event.workflow_run.head_sha }}\n",
            encoding="utf-8",
        )
        with patch.object(preflight, "ROOT", self.root):
            result = preflight.check_workflows()
        self.assertEqual(result.status, "BLOCKED")
        self.assertEqual(
            result.evidence["privileged_checkout_findings"], ["unsafe.yml:repair"]
        )

    def test_offline_default_never_queries_advisory_registry(self):
        with patch.object(preflight, "execute_check") as execute:
            result = preflight.check_network_advisories(False)
        self.assertEqual(result.status, "SKIPPED")
        self.assertFalse(result.required_for_admission)
        execute.assert_not_called()

    def test_online_advisory_invalid_evidence_and_high_findings_fail_closed(self):
        high = subprocess.CompletedProcess(
            [],
            1,
            json.dumps({"metadata": {"vulnerabilities": {"high": 2, "critical": 0}}}),
            "",
        )
        invalid = subprocess.CompletedProcess([], 0, "not json", "")
        with (
            patch.object(preflight.shutil, "which", return_value="/tool/npm"),
            patch.object(preflight, "execute_check", side_effect=[high, invalid]),
        ):
            result = preflight.check_network_advisories(True)
            unavailable = preflight.check_network_advisories(True)
        self.assertEqual(result.status, "BLOCKED")
        self.assertEqual(result.evidence["high"], 2)
        self.assertEqual(unavailable.status, "UNAVAILABLE")
        self.assertTrue(unavailable.required_for_admission)

    def test_dependency_inventory_records_hash_not_manifest_contents(self):
        manifest = self.root / "requirements-test.txt"
        manifest.write_text("fixture-dependency==1.0\n", encoding="utf-8")
        completed = subprocess.CompletedProcess(
            [],
            0,
            json.dumps(
                {
                    "ok": True,
                    "errors": [],
                    "direct_node_dependencies": 1,
                    "python_files_parsed": 2,
                }
            ),
            "",
        )
        with (
            patch.object(preflight, "ROOT", self.root),
            patch.object(preflight, "execute_check", return_value=completed),
        ):
            result = preflight.check_dependencies([manifest])
        self.assertEqual(result.status, "PASS")
        self.assertEqual(
            result.evidence["manifests"][0]["path"], "requirements-test.txt"
        )
        self.assertRegex(result.evidence["manifests"][0]["sha256"], r"^[a-f0-9]{64}$")
        self.assertNotIn("fixture-dependency", str(result.evidence))

    def test_regression_runner_does_not_count_reported_skips_as_passes(self):
        completed = subprocess.CompletedProcess([], 0, "1 passed, 1 skipped", "")
        with (
            patch.object(preflight.importlib.util, "find_spec", return_value=True),
            patch.object(preflight, "execute_check", return_value=completed),
        ):
            result = preflight.check_regressions(
                {"python": ["tests/test_changed.py"], "node": [], "typescript": []},
                True,
            )
        self.assertEqual(result[0].status, "BLOCKED")
        self.assertEqual(result[0].evidence["reported_skips"], 1)
        self.assertEqual(result[1].status, "SKIPPED")
        self.assertFalse(result[1].required_for_admission)

    def test_postgres_integration_requires_exact_head_matrix_not_fake_pass(self):
        self.assertTrue(preflight.verify_governed_matrix_integration())
        plan = {
            "python": [],
            "node": [],
            "typescript": [preflight.MATRIX_INTEGRATION_TEST],
        }
        with patch.object(preflight, "execute_check") as run:
            results = preflight.check_regressions(plan, True)
        run.assert_not_called()
        self.assertEqual(results[0].status, "REQUIRES_MATRIX")
        self.assertTrue(results[0].evidence["required_for_release"])
        self.assertFalse(results[0].evidence["execution_verified"])
        with patch.object(
            preflight, "verify_governed_matrix_integration", return_value=False
        ):
            blocked = preflight.check_regressions(plan, True)
        self.assertEqual(blocked[0].status, "BLOCKED")

    def test_filtered_environment_does_not_inherit_provider_or_git_tokens(self):
        with patch.dict(
            "os.environ", {"GH_TOKEN": "fixture", "OPENAI_API_KEY": "fixture"}
        ):
            environment = preflight.test_environment()
        self.assertNotIn("GH_TOKEN", environment)
        self.assertNotIn("OPENAI_API_KEY", environment)
        self.assertEqual(environment["DREAMCO_NETWORK"], "off")

    def test_native_trainer_regression_uses_conditional_cpu_only_dependency(self):
        from yaml import BaseLoader, load

        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github/workflows/master-preflight-gate.yml"
        )
        steps = load(workflow.read_text(), Loader=BaseLoader)["jobs"]["preflight"][
            "steps"
        ]
        planner = next(step for step in steps if step.get("id") == "regression-tools")
        dependency = next(
            step
            for step in steps
            if step.get("name")
            == "Install CPU-only native trainer regression dependencies"
        )
        self.assertIn("tests/test_native_local_scratch_trainer.py", planner["run"])
        self.assertIn("native_trainer=", planner["run"])
        self.assertEqual(
            dependency["if"], "steps.regression-tools.outputs.native_trainer == 'true'"
        )
        self.assertIn(
            "https://download.pytorch.org/whl/cpu torch==2.13.0", dependency["run"]
        )
        self.assertIn("safetensors", dependency["run"])

    def test_master_preflight_workflow_checks_exact_revision_without_regeneration(self):
        text = (
            Path(__file__).resolve().parents[1]
            / ".github/workflows/master-preflight-gate.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("branches: [main]", text)
        self.assertIn("schedule:", text)
        self.assertIn("ref: ${{ github.sha }}", text)
        self.assertIn("--changed-only --base", text)
        self.assertIn("--pr-head", text)
        self.assertIn("--run-regressions", text)
        self.assertNotIn("python3 tools/generate_command_center_data.py", text)
        self.assertNotIn("contents: write", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("if-no-files-found: error", text)
        self.assertIn("npm ci --ignore-scripts --no-audit --no-fund", text)
        self.assertIn("cryptography>=50.0.0,<51", text)
        self.assertIn("get_language_cache_only", text)
        self.assertIn("sha256sum -c -", text)
        self.assertIn("tree-sitter-language-pack==1.29.0", text)


if __name__ == "__main__":
    unittest.main()
