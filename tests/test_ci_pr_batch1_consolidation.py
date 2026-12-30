"""Regression contracts for the approved first consolidation batch."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

import yaml

from tools.ci_pr_batch1_route import POLICY, changed_paths, path_matches, route

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"
GROUPS = json.loads(POLICY.read_text())["groups"]


def workflow(name):
    return yaml.safe_load((WORKFLOWS / name).read_text())


def triggers(value):
    return value.get(True, value.get("on"))


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class ConsolidationTests(unittest.TestCase):
    def test_exact_original_job_bodies_and_permissions_retained(self):
        for group in GROUPS.values():
            owner = workflow(group["owner"])
            actual_paths = set(triggers(owner)["pull_request"]["paths"])
            expected_paths = set(group["infrastructure"])
            for name, lane in group["lanes"].items():
                expected_paths.update(lane["paths"])
                original_entry = workflow(lane["workflow"])
                self.assertEqual(
                    digest(
                        {
                            k: v
                            for k, v in triggers(original_entry).items()
                            if k != "pull_request"
                        }
                    ),
                    lane["non_pr_events_sha256"],
                )
                job = dict(owner["jobs"][lane["job"]])
                self.assertEqual(job.pop("needs"), "route-batch1")
                condition = job.pop("if")
                self.assertIn("needs.route-batch1.result == 'success'", condition)
                self.assertIn(f"needs.route-batch1.outputs.{name} == 'true'", condition)
                if lane["workflow"] != group["owner"]:
                    self.assertIn("github.event_name == 'pull_request'", condition)
                    self.assertEqual(job.pop("permissions"), lane["permissions"])
                    if lane["concurrency"]:
                        self.assertEqual(job.pop("concurrency"), lane["concurrency"])
                    standalone = workflow(lane["workflow"])
                    self.assertNotIn("pull_request", triggers(standalone))
                    self.assertEqual(
                        digest(standalone["jobs"][lane["job"]]), lane["job_sha256"]
                    )
                else:
                    self.assertIn("github.event_name != 'pull_request'", condition)
                    self.assertEqual(owner["permissions"], lane["permissions"])
                self.assertEqual(digest(job), lane["job_sha256"], lane["workflow"])
            self.assertEqual(actual_paths, expected_paths)
            router = owner["jobs"]["route-batch1"]
            self.assertEqual(router["permissions"], {"contents": "read"})
            self.assertEqual(router["if"], "github.event_name == 'pull_request'")
            self.assertFalse(router["steps"][0]["with"]["persist-credentials"])

    def test_preserve_exact_special_write_job_protection(self):
        group = GROUPS["documentation"]
        job = dict(
            workflow(group["owner"])["jobs"]["refresh-markdown-audit-review-branch"]
        )
        self.assertEqual(job.pop("needs"), "route-batch1")
        condition = job["if"]
        new_prefix = (
            "${{ !cancelled() && needs.route-batch1.result == 'success' &&\n"
            "    needs.route-batch1.outputs.docs_original == 'true' &&\n"
            "    github.event_name"
        )
        self.assertTrue(condition.startswith(new_prefix), condition)
        job["if"] = condition.replace(new_prefix, "${{ github.event_name", 1)
        self.assertEqual(digest(job), group["privileged_job_sha256"])
        values = route(group, ["tools/ci_pr_batch1_route.py"], "main")
        self.assertTrue(values["docs"])
        self.assertFalse(values["docs_original"])

    def test_branch_scope_and_positive_glob_semantics(self):
        self.assertTrue(path_matches("**/*.md", "README.md"))
        self.assertTrue(path_matches("**/*.md", "docs/deep/README.md"))
        self.assertFalse(
            path_matches("website/actions-*.json", "website/deep/actions-a.json")
        )
        self.assertTrue(
            path_matches("website/actions-*.json", "website/actions-a.json")
        )
        with self.assertRaises(ValueError):
            path_matches("!config/**", "config/a.py")
        self.assertEqual(
            route(GROUPS["actions"], ["website/actions.js"], "main"),
            {"actions": False, "page": True},
        )
        self.assertEqual(
            route(GROUPS["fleet"], ["App_bots/demo.py"], "dev"),
            {"map": True, "fleet": False, "success": True},
        )
        self.assertEqual(
            route(GROUPS["fleet"], ["App_bots/demo.py"], "main"),
            {"map": True, "fleet": True, "success": True},
        )
        self.assertEqual(
            route(GROUPS["documentation"], ["website/models.html"], "main"),
            {"docs": False, "command": True, "docs_original": False},
        )

    def test_missing_path_evidence_fails_closed_and_migration_tests_all_applicable_lanes(
        self,
    ):
        with self.assertRaises(ValueError):
            route(GROUPS["actions"], [], "main")
        with self.assertRaises(ValueError):
            route(GROUPS["actions"], ["not/a/scoped/file"], "main")
        with self.assertRaises(ValueError):
            changed_paths("main", "HEAD")
        for group in GROUPS.values():
            result = route(group, ["tools/ci_pr_batch1_route.py"], "main")
            self.assertTrue(all(result[lane] for lane in group["lanes"]))
