import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.community_repository_audit import AuditError, audit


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


if __name__ == "__main__":
    unittest.main()
