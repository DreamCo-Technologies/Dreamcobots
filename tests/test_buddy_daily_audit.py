from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "buddy_daily_audit.py"
SPEC = importlib.util.spec_from_file_location("buddy_daily_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class BuddyDailyAuditPathTests(unittest.TestCase):
    def test_audit_uses_the_actual_repository_and_media_studio_roots(self):
        self.assertEqual(MODULE.REPO_ROOT, REPO_ROOT)
        self.assertEqual(MODULE.PACKAGE_ROOT, REPO_ROOT / "media_studio")
        self.assertEqual(MODULE.TEST_ROOT, REPO_ROOT / "media_studio" / "tests")
        self.assertTrue(MODULE.TEST_ROOT.is_dir())

    def test_daily_workflow_installs_media_server_auth_dependencies(self):
        workflow = (REPO_ROOT / ".github/workflows/buddy-daily-audit.yml").read_text()
        match = re.search(
            r'python -m pip install -e "\./media_studio\[([^]]+)\]"',
            workflow,
        )
        self.assertIsNotNone(match)
        installed_extras = set(match.group(1).split(","))
        self.assertTrue({"media", "server"} <= installed_extras)
        pyproject = tomllib.loads(
            (REPO_ROOT / "media_studio/pyproject.toml").read_text()
        )
        extras = pyproject["project"]["optional-dependencies"]
        dependencies = [
            requirement.lower()
            for extra in installed_extras
            for requirement in extras[extra]
        ]
        self.assertTrue(any(req.startswith("pyjwt[crypto]") for req in dependencies))

    def test_audit_environment_resolves_media_service_not_root_namespace(self):
        # The repository also has a top-level namespace named services. Run
        # the same import in a fresh process, before test collection can
        # accidentally repair sys.path or cache the wrong package.
        env = MODULE.media_test_environment()
        self.assertEqual(
            env["PYTHONPATH"].split(os.pathsep)[:2],
            [str(MODULE.PACKAGE_ROOT), str(REPO_ROOT)],
        )
        subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import services; from pathlib import Path; "
                    "assert services.__doc__; assert Path(services.__file__).resolve() == "
                    "Path('media_studio/services/__init__.py').resolve()"
                ),
            ],
            cwd=REPO_ROOT,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )


if __name__ == "__main__":
    unittest.main()
