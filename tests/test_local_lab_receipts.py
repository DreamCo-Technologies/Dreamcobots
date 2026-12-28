import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.local_lab_receipts import digest, inspect, path_id

REV = "a" * 40


def fixtures():
    lab = {
        "schema": "dreamco.offline_component_lab.v1",
        "revision": REV,
        "rows": [
            {
                "path": "private/tool.py",
                "path_sha256": path_id("private/tool.py"),
                "categories": ["tools", "skill"],
                "static_status": "FAIL",
                "static_check": "python_ast",
                "execution_status": "UNTESTED",
                "sha256": "b" * 64,
            }
        ],
        "counts": {"FAIL": 1},
        "production_ready": False,
        "training_verified": False,
    }
    local = {"component_lab": lab, "component_lab_sha256": digest(lab)}
    community = {
        "schema_version": 1,
        "kind": "community-repository-static-audit",
        "commit": REV,
        "tree": "b" * 40,
        "worktree_status": "unknown",
        "complete": True,
        "items": [
            {
                "path": "private/SKILL.md",
                "kind": "skill",
                "status": "PASS",
                "check": "utf8",
                "remediation": "none",
            }
        ],
        "production_ready": False,
        "execution_performed": False,
        "training_eligible": False,
    }
    community["receipt_sha256"] = hashlib.sha256(
        json.dumps(community, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return local, community


class LabTests(unittest.TestCase):
    def test_local_search_no_private_paths_or_authority(self):
        local, community = fixtures()
        for doc in (local, community):
            result = inspect(doc, REV, digest(doc), True, "skill")
            self.assertEqual(result["matching_count"], 1)
            self.assertFalse(result["rights_verified"])
            self.assertFalse(result["production_ready"])
            self.assertFalse(result["training_verified"])
            self.assertFalse(result["coverage_complete"])
            self.assertEqual(result["rows"][0]["execution_status"], "UNTESTED")
            self.assertNotIn("private", json.dumps(result))
            self.assertEqual(
                inspect(doc, REV, digest(doc), True, "bot")["matching_count"], 0
            )

    def test_mismatch_and_unapproved(self):
        for doc in fixtures():
            for rev, pinned, auth in (
                ("c" * 40, digest(doc), True),
                (REV, "d" * 64, True),
                (REV, digest(doc), False),
            ):
                with self.assertRaises(ValueError):
                    inspect(doc, rev, pinned, auth)

    def test_mutation_or_forged_execution(self):
        local, community = fixtures()
        changed = copy.deepcopy(local)
        changed["component_lab"]["rows"][0]["execution_status"] = "PASS"
        changed["component_lab_sha256"] = digest(changed["component_lab"])
        with self.assertRaises(ValueError):
            inspect(changed, REV, digest(changed), True)
        community["items"][0]["status"] = "FAIL"
        with self.assertRaises(ValueError):
            inspect(community, REV, digest(community), True)

    def test_unsafe_path_rejected(self):
        for path in (
            "/etc/passwd",
            "../secret",
            "x/../../secret",
            "C:/secret",
            "x\\secret",
        ):
            with self.assertRaises(ValueError):
                path_id(path)

    def test_cli_search(self):
        local, _ = fixtures()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "receipt.json"
            path.write_text(json.dumps(local))
            run = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "scripts.recovery_controller",
                    "--lab-receipt",
                    str(path),
                    "--lab-revision",
                    REV,
                    "--lab-digest",
                    digest(local),
                    "--lab-authorized",
                    "--lab-status",
                    "FAIL",
                ],
                capture_output=True,
                check=True,
                text=True,
            )
            self.assertEqual(json.loads(run.stdout)["matching_count"], 1)
