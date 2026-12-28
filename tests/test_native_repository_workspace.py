import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.native_repository_workspace import (
    NAMES,
    destination,
    git,
    materialize,
    read_pins,
    run_isolated,
    safe_relative,
    verify_tree,
)


class NativeRepositoryWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "python"
        self.root.mkdir()
        self.sources = Path(self.temp.name) / "sources"
        self.sources.mkdir()
        self.source = self.sources / NAMES["c"]
        self.source.mkdir()
        for args in (
            ("init", "--initial-branch=main"),
            ("config", "user.name", "Fixture"),
            ("config", "user.email", "fixture@example.invalid"),
            (
                "remote",
                "add",
                "origin",
                "https://github.com/DreamCo-Technologies/dreamco-c-embedded.git",
            ),
        ):
            git(self.source, *args)
        payload = b"int Original(void) { return 7; }\n"
        (self.source / "main.c").write_bytes(payload)
        git(self.source, "add", "main.c")
        git(self.source, "commit", "-m", "Original synthetic fixture")
        self.pin = {
            "language": "c",
            "repository": "DreamCo-Technologies/dreamco-c-embedded",
            "url": "https://github.com/DreamCo-Technologies/dreamco-c-embedded.git",
            "path": ".buddy-local/native-repositories/c",
            "commit": git(self.source, "rev-parse", "HEAD").decode().strip(),
            "tree": git(self.source, "rev-parse", "HEAD^{tree}").decode().strip(),
            "files": [
                {
                    "path": "main.c",
                    "mode": "100644",
                    "git_blob": git(self.source, "rev-parse", "HEAD:main.c")
                    .decode()
                    .strip(),
                    "size": len(payload),
                    "sha256": hashlib.sha256(payload).hexdigest(),
                }
            ],
        }

    def test_real_registry_exact_count_and_no_redistribution(self):
        pins = read_pins()
        self.assertEqual({row["language"] for row in pins}, set(NAMES))
        self.assertEqual(sum(len(row["files"]) for row in pins), 105)
        self.assertTrue(
            all(
                row["license_status"] == "NO_TRACKED_LICENSE_REDISTRIBUTION_UNVERIFIED"
                for row in pins
            )
        )

    def test_actual_local_clone_and_idempotent_verification(self):
        target = materialize(self.root, self.pin, self.sources, False)
        self.assertTrue((target / ".git").is_dir())
        self.assertEqual(target, destination(self.root, self.pin))
        verify_tree(target, self.pin, working_tree=True)
        self.assertEqual(materialize(self.root, self.pin, self.sources, False), target)
        self.assertEqual(
            git(target, "config", "--local", "--get", "remote.origin.url")
            .decode()
            .strip(),
            self.pin["url"],
        )
        self.assertFalse((self.root / "main.c").exists())

    def test_dirty_or_extra_files_never_overwritten(self):
        target = materialize(self.root, self.pin, self.sources, False)
        (target / "main.c").write_text("changed")
        with self.assertRaisesRegex(ValueError, "differs"):
            materialize(self.root, self.pin, self.sources, False)
        self.assertEqual((target / "main.c").read_text(), "changed")
        git(target, "restore", "main.c")
        (target / "extra.txt").write_text("private local file")
        with self.assertRaisesRegex(ValueError, "extra files"):
            verify_tree(target, self.pin, working_tree=True)

    def test_wrong_hash_tree_and_origin_fail(self):
        with self.assertRaises(ValueError):
            verify_tree(self.source, {**self.pin, "tree": "0" * 40}, working_tree=False)
        with self.assertRaises(ValueError):
            verify_tree(
                self.source,
                {**self.pin, "files": [{**self.pin["files"][0], "sha256": "0" * 64}]},
                working_tree=False,
            )
        git(
            self.source,
            "remote",
            "set-url",
            "origin",
            "https://example.com/unrelated.git",
        )
        with self.assertRaisesRegex(ValueError, "origin"):
            materialize(self.root, self.pin, self.sources, False)

    def test_malformed_paths_and_destination_symlink_fail(self):
        for path in ("../outside", "/etc/passwd", "a/.git/config", "a//b", "a\\b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                safe_relative(path)
        (self.root / ".buddy-local").symlink_to(self.sources, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            destination(self.root, self.pin)

    def test_private_clone_excluded_from_repository_and_public_inventory(self):
        from tools import (
            build_superbot_repository_inventory,
            generate_command_center_data,
        )

        target = materialize(self.root, self.pin, self.sources, False)
        git(self.root, "init", "--initial-branch=main")
        (self.root / ".gitignore").write_text("/.buddy-local/native-repositories/\n")
        (self.root / "README.md").write_text("Python orchestrator remains canonical")
        git(self.root, "add", ".gitignore", "README.md")
        self.assertTrue(
            git(
                self.root, "check-ignore", str(target.relative_to(self.root) / "main.c")
            )
        )
        with patch.object(generate_command_center_data, "ROOT", self.root):
            public_paths = generate_command_center_data.repository_files()
        self.assertFalse(any(".buddy-local" in path.parts for path in public_paths))
        self.assertIn(self.root / "README.md", public_paths)
        inventory = self.root / "inventory.json"
        report = self.root / "inventory.md"
        with (
            patch.object(build_superbot_repository_inventory, "ROOT", self.root),
            patch.object(build_superbot_repository_inventory, "OUT", inventory),
            patch.object(build_superbot_repository_inventory, "REPORT", report),
        ):
            self.assertEqual(build_superbot_repository_inventory.main(), 0)
        records = json.loads(inventory.read_text())["records"]
        self.assertFalse(
            any(row["path"].startswith(".buddy-local/") for row in records)
        )
        self.assertIn("README.md", {row["path"] for row in records})

    def test_immutable_sandbox_required_and_missing_docker_is_blocked(self):
        target = materialize(self.root, self.pin, self.sources, False)
        with self.assertRaises(ValueError):
            run_isolated(target, self.pin, "latest")
        with patch("tools.native_repository_workspace.shutil.which", return_value=None):
            self.assertEqual(
                run_isolated(target, self.pin, "sha256:" + "a" * 64),
                "BLOCKED_DOCKER_UNAVAILABLE",
            )

    def test_sandbox_command_disables_network_and_never_mounts_git(self):
        target = materialize(self.root, self.pin, self.sources, False)
        image = "sha256:" + "b" * 64
        commands = []

        def fake_run(args, **kwargs):
            commands.append(args)
            if "image" in args and "inspect" in args:
                return subprocess.CompletedProcess(
                    args, 0, stdout=(image + "\n").encode()
                )
            mount = args[args.index("--mount") + 1]
            source = Path(mount.split("src=", 1)[1].split(",dst=", 1)[0])
            self.assertTrue((source / "main.c").is_file())
            self.assertFalse((source / ".git").exists())
            return subprocess.CompletedProcess(args, 0)

        with (
            patch(
                "tools.native_repository_workspace.shutil.which",
                return_value="/usr/bin/docker",
            ),
            patch("tools.native_repository_workspace.verify_tree"),
            patch(
                "tools.native_repository_workspace.subprocess.run", side_effect=fake_run
            ),
        ):
            self.assertEqual(run_isolated(target, self.pin, image), "PASS_NATIVE_TESTS")
        run = commands[-1]
        self.assertIn("--pull=never", run)
        self.assertEqual(run[run.index("--host") + 1], "unix:///var/run/docker.sock")
        self.assertIn("--read-only", run)
        self.assertEqual(run[run.index("--network") + 1], "none")
        self.assertIn("no-new-privileges:true", run)
        self.assertIn("ctest", run[-1])


if __name__ == "__main__":
    unittest.main()
