"""Expose the standalone offline-bench regression suite to existing CI."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "offline-bench"
sys.path.insert(0, str(BENCH))


class OfflineBenchIntegrationTests(unittest.TestCase):
    def test_config_has_five_explicit_native_targets(self):
        import harness

        data = harness.validate_config(json.loads((BENCH / "targets.json").read_text()))
        self.assertEqual(
            {repo["language"] for repo in data["repos"]},
            {"c", "cpp", "python", "rust", "swift"},
        )
        self.assertTrue(
            all(repo["checks"] and repo["workloads"] for repo in data["repos"])
        )


def load_tests(loader, tests, pattern):
    spec = importlib.util.spec_from_file_location(
        "offline_bench_local_tests", BENCH / "test_harness.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("offline harness tests are unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tests.addTests(loader.loadTestsFromModule(module))
    return tests
