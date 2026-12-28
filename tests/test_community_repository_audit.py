import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.community_repository_audit import (
    AuditError,
    audit,
    discovery_queue,
)
from tools.community_repository_audit import test_lead as run_discovery_lead


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        subprocess.run(
            ["git", "-C", str(self.root), *args], check=True, capture_output=True
        )

    def file(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "synthetic fixture")

    def test_static_and_no_execution(self):
        self.file("tools/run.py", "open('EXECUTED','w').write('unsafe')\n")
        self.file("bots/catalog.json", '{"bad":1,"bad":2}')
        self.file(
            ".github/workflows/test.yml",
            "on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n",
        )
        self.file("skills/SKILL.md", "# Skill")
        (self.root / "outside").symlink_to("/etc/passwd")
        self.commit()
        report = audit(self.root, "bot")
        rows = {r["path"]: r for r in report["items"]}
        self.assertEqual(rows["tools/run.py"]["status"], "PASS")
        self.assertEqual(rows["bots/catalog.json"]["status"], "FAIL")
        self.assertEqual(rows["outside"]["status"], "BLOCKED")
        self.assertEqual(rows["skills/SKILL.md"]["status"], "UNTESTED")
        self.assertEqual(report["search_matches"], ["bots/catalog.json"])
        self.assertFalse((self.root / "EXECUTED").exists())
        self.assertFalse(report["production_ready"])
        self.assertFalse(report["training_eligible"])
        digest = report.pop("receipt_sha256")
        self.assertEqual(
            digest,
            hashlib.sha256(
                json.dumps(
                    report, sort_keys=True, separators=(",", ":"), ensure_ascii=True
                ).encode()
            ).hexdigest(),
        )

    def test_missing_tracked_file_dirty(self):
        self.file("a.py", "pass")
        self.commit()
        (self.root / "a.py").unlink()
        self.assertEqual(audit(self.root)["worktree_status"], "dirty")

    def test_staged_difference_dirty(self):
        self.file("a.py", "pass")
        self.commit()
        self.file("a.py", "def broken(")
        self.git("add", "a.py")
        receipt = audit(self.root)
        self.assertEqual(receipt["worktree_status"], "dirty")
        self.assertEqual(receipt["items"][0]["status"], "PASS")  # committed tree only

    def test_regular_file_replaced_by_symlink_is_dirty(self):
        self.file("a.py", "pass")
        self.commit()
        (self.root / "a.py").unlink()
        (self.root / "a.py").symlink_to("/dev/null")
        self.assertEqual(audit(self.root)["worktree_status"], "dirty")

    def test_corrupt_object_bytes_fail_closed(self):
        from unittest.mock import patch

        from tools.community_repository_audit import git

        self.file("a.py", "pass")
        self.commit()

        def altered(root, *args, **kwargs):
            if args[0] == "cat-file":
                return b"fail"
            return git(root, *args, **kwargs)

        with (
            patch("tools.community_repository_audit.git", side_effect=altered),
            self.assertRaises(AuditError),
        ):
            audit(self.root)

    def test_malformed_yaml_reports_failure(self):
        self.file(".github/workflows/bad.yml", "on: [")
        self.commit()
        self.assertEqual(audit(self.root)["items"][0]["status"], "FAIL")

    def test_external_object_store_rejected(self):
        self.file("a.py", "pass")
        self.commit()
        self.file(".git/objects/info/alternates", "/tmp/outside")
        with self.assertRaises(AuditError):
            audit(self.root)

    def test_git_include_rejected(self):
        self.file("a.py", "pass")
        self.commit()
        with (self.root / ".git/config").open("a") as stream:
            stream.write("\n[include]\n path = /etc/gitconfig\n")
        with self.assertRaises(AuditError):
            audit(self.root)

    def test_malicious_yaml_tag_blocked(self):
        self.file(
            ".github/workflows/bad.yml",
            "!!python/object/apply:os.system ['touch EXECUTED']",
        )
        self.commit()
        self.assertEqual(audit(self.root)["items"][0]["status"], "BLOCKED")
        self.assertFalse((self.root / "EXECUTED").exists())

    def test_discovery_queue_and_actual_clone(self):
        self.file("LICENSE", "Synthetic license fixture")
        self.file("a.py", "open('EXECUTED','w').write('unsafe')")
        self.file("bad.json", "{")
        self.commit()
        self.git("remote", "add", "origin", "https://github.com/example/fixture.git")
        sha = subprocess.check_output(
            ["git", "-C", str(self.root), "rev-parse", "HEAD"], text=True
        ).strip()
        row = {
            "repo": "example/fixture",
            "url": "https://github.com/example/fixture",
            "stars": 3,
            "revision": sha,
            "license": "MIT",
            "license_path": "LICENSE",
        }
        video = {
            "video_id": "aBcDefg1234",
            "url": "https://www.youtube.com/watch?v=aBcDefg1234",
            "repo": "example/fixture",
        }
        queue = discovery_queue({"github": [row, row], "youtube": [video]})
        self.assertEqual(len(queue["candidates"]), 2)
        self.assertTrue(all(x["status"] == "BLOCKED" for x in queue["candidates"]))
        candidate = "github:example/fixture:" + sha
        result = run_discovery_lead(queue, candidate, self.root, authorized=True)
        self.assertEqual(result["static_status"], "FAIL")
        self.assertEqual(result["runtime_status"], "UNTESTED")
        self.assertFalse(result["execution_performed"])
        self.assertFalse((self.root / "EXECUTED").exists())
        for cid, allowed in [(candidate, False), ("youtube:aBcDefg1234", True)]:
            with self.assertRaises(AuditError):
                run_discovery_lead(queue, cid, self.root, authorized=allowed)
        self.git("remote", "set-url", "origin", "https://github.com/example/other")
        with self.assertRaises(AuditError):
            run_discovery_lead(queue, candidate, self.root, authorized=True)

    def test_discovery_actual_cli_static_pass_and_stale_revision(self):
        self.file("LICENSE", "Synthetic license fixture")
        self.file("a.py", "pass")
        self.commit()
        self.git("remote", "add", "origin", "https://github.com/example/fixture")
        sha = subprocess.check_output(
            ["git", "-C", str(self.root), "rev-parse", "HEAD"], text=True
        ).strip()
        row = {
            "repo": "example/fixture",
            "url": "https://github.com/example/fixture",
            "stars": 0,
            "revision": sha,
            "license": "MIT",
            "license_path": "LICENSE",
        }
        self.file("metadata.json", json.dumps({"github": [row], "youtube": []}))
        script = (
            Path(__file__).resolve().parents[1] / "tools/community_repository_audit.py"
        )
        import sys

        cmd = [
            sys.executable,
            str(script),
            str(self.root),
            "--authorized",
            "--discovery",
            str(self.root / "metadata.json"),
            "--candidate",
            "github:example/fixture:" + sha,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["static_status"], "PASS")
        self.file("a.py", "pass\n# new revision")
        self.git("add", "a.py")
        self.git("commit", "-qm", "Changed head")
        self.assertEqual(
            subprocess.run(cmd, capture_output=True, check=False).returncode, 2
        )

    def test_discovery_radar_and_reject_untrusted_fields(self):
        row = {
            "repo": "example/fixture",
            "url": "https://github.com/example/fixture",
            "stars": 10,
        }
        snapshot = {
            "week": "2026-12-28",
            "observed": "2026-12-28",
            "final": False,
            "metric": "stars",
            "top": [row],
        }
        queue = discovery_queue(snapshot)
        self.assertEqual(queue["candidates"][0]["status"], "BLOCKED")
        for bad in [
            dict(row, command="touch EXECUTED"),
            dict(row, url="https://evil.test"),
            dict(row, revision=None, license="MIT", license_path="LICENSE"),
            dict(row, revision="a" * 40, license="MIT", license_path="../../secret"),
        ]:
            with self.assertRaises(AuditError):
                discovery_queue({"github": [bad], "youtube": []})
        with self.assertRaises(AuditError):
            discovery_queue(
                {
                    "github": [],
                    "youtube": [
                        {
                            "video_id": "aBcDefg1234",
                            "url": "https://evil.test",
                            "repo": None,
                        }
                    ],
                }
            )


if __name__ == "__main__":
    unittest.main()
