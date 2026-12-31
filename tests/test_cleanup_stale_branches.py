from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import cleanup_stale_branches


class CleanupStaleBranchesTests(unittest.TestCase):
    def audit(self):
        return {
            "schema_version": "1.1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "default_branch": "main",
            "default_branch_sha": "a" * 40,
            "inventory_complete": True,
            "completed_full_cycle": True,
            "pending_count": 0,
            "branch_heads": {"feature/old": "b" * 40},
            "results": {
                "feature/old": {
                    "name": "feature/old",
                    "head_sha": "b" * 40,
                    "ahead_by": 0,
                    "behind_by": 600,
                    "status": "BEHIND_ONLY_NO_UNIQUE_COMMITS",
                }
            },
        }

    def run_cli(self, path: Path, *args: str) -> int:
        argv = ["cleanup_stale_branches.py", "--audit-json", str(path), *args]
        with (
            patch.object(sys, "argv", argv),
            patch.dict(
                os.environ,
                {
                    "GH_TOKEN": "test-token",
                    "GITHUB_REPOSITORY": "DreamCo-Technologies/Dreamcobots",
                },
            ),
        ):
            return cleanup_stale_branches.main()

    def test_open_pr_inventory_includes_both_head_and_base_refs(self):
        class FakeResponse:
            headers = {}  # noqa: RUF012

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def read(self):
                return json.dumps(
                    [
                        {
                            "head": {"ref": "feature/head"},
                            "base": {"ref": "feature/old"},
                        }
                    ]
                ).encode("utf-8")

        with patch.object(
            cleanup_stale_branches,
            "same_origin_open",
            return_value=FakeResponse(),
        ):
            refs = cleanup_stale_branches.open_pr_refs(
                "https://api.github.com/repos/DreamCo-Technologies/Dreamcobots",
                "test-token",
            )
        self.assertEqual(refs, {"feature/head", "feature/old"})

    def test_default_dry_run_never_creates_archive_or_deletes_branch(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            with (
                patch.object(
                    cleanup_stale_branches, "open_pr_refs", return_value=set()
                ),
                patch.object(
                    cleanup_stale_branches,
                    "request",
                    side_effect=[[], {"protected": False}],
                ) as request,
            ):
                self.assertEqual(self.run_cli(path, "--min-behind", "500"), 0)
            self.assertEqual(request.call_count, 2)
            self.assertEqual(request.call_args_list[0].args[0], "GET")
            self.assertIn(
                "/deployments?ref=feature%2Fold", request.call_args_list[0].args[1]
            )

    def test_open_pr_base_is_never_a_cleanup_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            with (
                patch.object(
                    cleanup_stale_branches,
                    "open_pr_refs",
                    return_value={"feature/old"},
                ),
                patch.object(cleanup_stale_branches, "request") as request,
            ):
                self.assertEqual(self.run_cli(path), 0)
            request.assert_not_called()

    def test_deployment_referenced_branch_is_never_a_cleanup_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            with (
                patch.object(
                    cleanup_stale_branches, "open_pr_refs", return_value=set()
                ),
                patch.object(
                    cleanup_stale_branches,
                    "request",
                    return_value=[{"id": 123, "ref": "feature/old"}],
                ) as request,
            ):
                self.assertEqual(self.run_cli(path), 0)
            self.assertEqual(request.call_count, 1)
            self.assertIn("/deployments?ref=feature%2Fold", request.call_args.args[1])

    def test_open_pr_head_is_never_a_cleanup_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            with (
                patch.object(
                    cleanup_stale_branches,
                    "open_pr_refs",
                    return_value={"feature/old"},
                ),
                patch.object(cleanup_stale_branches, "request") as request,
            ):
                self.assertEqual(self.run_cli(path), 0)
            request.assert_not_called()

    def test_execute_requires_git_native_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            with self.assertRaises(SystemExit):
                self.run_cli(
                    path,
                    "--execute",
                    "--confirm-repository",
                    "DreamCo-Technologies/Dreamcobots",
                )

    def test_execute_rejects_branch_when_git_native_head_disagrees(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            git_inventory = Path(temp) / "git-inventory.json"
            git_inventory.write_text(
                json.dumps(
                    {
                        "schema": "dreamco.buddy.branch_recovery_inventory.v1",
                        "repository": "DreamCo-Technologies/Dreamcobots",
                        "main_branch": "main",
                        "main_sha": "a" * 40,
                        "inventory_complete": True,
                        "branches": [
                            {
                                "branch": "feature/old",
                                "head_sha": "d" * 40,
                                "main_sha": "a" * 40,
                                "inventory_complete": True,
                                "ahead_by": 0,
                                "behind_by": 600,
                                "status": "ALREADY_INTEGRATED_OLD_REF",
                                "has_open_pr": False,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with (
                patch.object(
                    cleanup_stale_branches, "open_pr_refs", return_value=set()
                ),
                patch.object(cleanup_stale_branches, "request") as request,
            ):
                self.assertEqual(
                    self.run_cli(
                        path,
                        "--execute",
                        "--confirm-repository",
                        "DreamCo-Technologies/Dreamcobots",
                        "--git-inventory-json",
                        str(git_inventory),
                    ),
                    0,
                )
            request.assert_not_called()

    def test_git_inventory_must_match_exact_main_snapshot(self):
        inventory = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "main_branch": "main",
            "main_sha": "a" * 40,
            "inventory_complete": True,
            "branches": [
                {
                    "branch": "feature/old",
                    "head_sha": "b" * 40,
                    "main_sha": "a" * 40,
                }
            ],
        }
        rows = cleanup_stale_branches.validate_git_inventory(
            inventory, "DreamCo-Technologies/Dreamcobots", self.audit()
        )
        self.assertEqual(rows["feature/old"]["head_sha"], "b" * 40)

        inventory["main_sha"] = "c" * 40
        with self.assertRaisesRegex(ValueError, "pinned main SHA"):
            cleanup_stale_branches.validate_git_inventory(
                inventory, "DreamCo-Technologies/Dreamcobots", self.audit()
            )

    def test_git_inventory_from_another_repository_is_rejected(self):
        inventory = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "someone/else",
            "main_branch": "main",
            "main_sha": "a" * 40,
            "inventory_complete": True,
            "branches": [],
        }
        with self.assertRaisesRegex(ValueError, "pinned main SHA"):
            cleanup_stale_branches.validate_git_inventory(
                inventory, "DreamCo-Technologies/Dreamcobots", self.audit()
            )

    def test_git_inventory_requires_explicit_no_open_pr_evidence(self):
        inventory = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "main_branch": "main",
            "main_sha": "a" * 40,
            "inventory_complete": True,
            "branches": [
                {
                    "branch": "feature/old",
                    "head_sha": "b" * 40,
                    "main_sha": "a" * 40,
                    "inventory_complete": True,
                    "ahead_by": 0,
                    "behind_by": 600,
                    "status": "ALREADY_INTEGRATED_OLD_REF",
                }
            ],
        }
        rows = cleanup_stale_branches.validate_git_inventory(
            inventory, "DreamCo-Technologies/Dreamcobots", self.audit()
        )
        self.assertNotIn("has_open_pr", rows["feature/old"])

    def test_git_inventory_rejects_duplicate_or_malformed_branch_rows(self):
        audit = self.audit()
        valid = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "main_branch": "main",
            "main_sha": "a" * 40,
            "inventory_complete": True,
            "branches": [
                {
                    "branch": "feature/old",
                    "head_sha": "b" * 40,
                    "main_sha": "a" * 40,
                    "inventory_complete": True,
                }
            ],
        }
        rows = cleanup_stale_branches.validate_git_inventory(
            valid, "DreamCo-Technologies/Dreamcobots", audit
        )
        self.assertEqual(rows["feature/old"]["head_sha"], "b" * 40)
        duplicate = dict(valid)
        duplicate["branches"] = valid["branches"] * 2
        with self.assertRaises(ValueError):
            cleanup_stale_branches.validate_git_inventory(
                duplicate, "DreamCo-Technologies/Dreamcobots", audit
            )

    def test_delete_uses_exact_remote_and_atomic_sha_lease(self):
        remote = subprocess.CompletedProcess(
            ["git", "remote", "get-url", "origin"],
            0,
            stdout="https://github.com/DreamCo-Technologies/Dreamcobots.git\n",
            stderr="",
        )
        pushed = subprocess.CompletedProcess(
            ["git", "push"],
            0,
            stdout="",
            stderr="",
        )
        with patch.object(
            cleanup_stale_branches.subprocess,
            "run",
            side_effect=[remote, pushed],
        ) as run:
            cleanup_stale_branches.delete_branch_with_lease(
                "DreamCo-Technologies/Dreamcobots",
                "feature/old",
                "b" * 40,
                "test-token",
            )
        command = run.call_args_list[1].args[0]
        self.assertIn(
            "--force-with-lease=refs/heads/feature/old:" + "b" * 40,
            command,
        )
        self.assertIn(":refs/heads/feature/old", command)
        self.assertNotIn("test-token", " ".join(command))
        self.assertIn(
            "AUTHORIZATION: basic ",
            run.call_args_list[1].kwargs["env"]["GIT_CONFIG_VALUE_0"],
        )

    def test_delete_refuses_an_unrelated_origin_remote(self):
        remote = subprocess.CompletedProcess(
            ["git", "remote", "get-url", "origin"],
            0,
            stdout="https://github.com/other/repository.git\n",
            stderr="",
        )
        with (
            patch.object(
                cleanup_stale_branches.subprocess,
                "run",
                return_value=remote,
            ) as run,
            self.assertRaises(RuntimeError),
        ):
            cleanup_stale_branches.delete_branch_with_lease(
                "DreamCo-Technologies/Dreamcobots",
                "feature/old",
                "b" * 40,
                "test-token",
            )
        run.assert_called_once()

    def test_execute_skips_when_open_pr_state_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            inventory_path = Path(temp) / "git-inventory.json"
            inventory_path.write_text(
                json.dumps(
                    {
                        "schema": "dreamco.buddy.branch_recovery_inventory.v1",
                        "repository": "DreamCo-Technologies/Dreamcobots",
                        "main_branch": "main",
                        "main_sha": "a" * 40,
                        "inventory_complete": True,
                        "branches": [
                            {
                                "branch": "feature/old",
                                "head_sha": "b" * 40,
                                "main_sha": "a" * 40,
                                "inventory_complete": True,
                                "ahead_by": 0,
                                "behind_by": 600,
                                "status": "ALREADY_INTEGRATED_OLD_REF",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with (
                patch.object(
                    cleanup_stale_branches, "open_pr_refs", return_value=set()
                ),
                patch.object(cleanup_stale_branches, "request") as request,
            ):
                self.assertEqual(
                    self.run_cli(
                        path,
                        "--execute",
                        "--confirm-repository",
                        "DreamCo-Technologies/Dreamcobots",
                        "--git-inventory-json",
                        str(inventory_path),
                    ),
                    0,
                )
            request.assert_not_called()

    def test_execute_skips_when_git_and_api_behind_counts_disagree(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            path.write_text(json.dumps(self.audit()), encoding="utf-8")
            inventory_path = Path(temp) / "git-inventory.json"
            inventory_path.write_text(
                json.dumps(
                    {
                        "schema": "dreamco.buddy.branch_recovery_inventory.v1",
                        "repository": "DreamCo-Technologies/Dreamcobots",
                        "main_branch": "main",
                        "main_sha": "a" * 40,
                        "inventory_complete": True,
                        "branches": [
                            {
                                "branch": "feature/old",
                                "head_sha": "b" * 40,
                                "main_sha": "a" * 40,
                                "inventory_complete": True,
                                "ahead_by": 0,
                                "behind_by": 601,
                                "status": "ALREADY_INTEGRATED_OLD_REF",
                                "has_open_pr": False,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with (
                patch.object(
                    cleanup_stale_branches, "open_pr_refs", return_value=set()
                ),
                patch.object(cleanup_stale_branches, "request") as request,
            ):
                self.assertEqual(
                    self.run_cli(
                        path,
                        "--execute",
                        "--confirm-repository",
                        "DreamCo-Technologies/Dreamcobots",
                        "--git-inventory-json",
                        str(inventory_path),
                    ),
                    0,
                )
            request.assert_not_called()

    def test_git_inventory_without_complete_flag_is_rejected(self):
        inventory = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "main_branch": "main",
            "main_sha": "a" * 40,
            "branches": [],
        }
        with self.assertRaisesRegex(ValueError, "complete"):
            cleanup_stale_branches.validate_git_inventory(
                inventory, "DreamCo-Technologies/Dreamcobots", self.audit()
            )

    def test_git_inventory_with_incomplete_branch_inspection_is_rejected(self):
        inventory = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "main_branch": "main",
            "main_sha": "a" * 40,
            "inventory_complete": True,
            "branches": [
                {
                    "branch": "feature/unavailable",
                    "head_sha": "b" * 40,
                    "main_sha": "a" * 40,
                    "status": "INSPECTION_INCOMPLETE",
                }
            ],
        }
        with self.assertRaisesRegex(ValueError, "incomplete branch inspection"):
            cleanup_stale_branches.validate_git_inventory(
                inventory, "DreamCo-Technologies/Dreamcobots", self.audit()
            )

    def test_open_pr_pagination_rejects_untrusted_next_link(self):
        response = type(
            "Response",
            (),
            {
                "__enter__": lambda self: self,
                "__exit__": lambda self, *args: None,
                "read": lambda self: b"[]",
                "headers": {
                    "Link": '<https://attacker.invalid/pulls?page=2>; rel="next"'
                },
            },
        )()
        with (
            patch.object(
                cleanup_stale_branches, "same_origin_open", return_value=response
            ),
            self.assertRaisesRegex(RuntimeError, "different or non-HTTPS"),
        ):
            cleanup_stale_branches.open_pr_refs(
                "https://api.github.com/repos/DreamCo-Technologies/Dreamcobots",
                "token",
            )

    def test_legacy_or_incomplete_audit_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.json"
            audit = self.audit()
            audit["schema_version"] = "1.0"
            path.write_text(json.dumps(audit), encoding="utf-8")
            with self.assertRaises(SystemExit):
                self.run_cli(path)


if __name__ == "__main__":
    unittest.main()
