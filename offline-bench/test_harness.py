from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard
import harness


def fixture_config(path="."):
    return {
        "default_runs": 2,
        "warmup_runs": 1,
        "timeout_seconds": 10,
        "regression_threshold_pct": 10.0,
        "repos": [
            {
                "name": "fixture",
                "path": path,
                "language": "python",
                "checks": [
                    {
                        "name": "version",
                        "phase": "readiness",
                        "cmd": [sys.executable, "--version"],
                    },
                    {
                        "name": "test",
                        "phase": "test",
                        "cmd": [sys.executable, "-c", "assert 1+1==2"],
                    },
                ],
                "workloads": [
                    {
                        "name": "one",
                        "cmd": [sys.executable, "-c", "assert sum(range(10))==45"],
                    },
                ],
            }
        ],
    }


class LocalBenchmarkTests(unittest.TestCase):
    def test_config_rejects_empty_and_duplicate_targets(self):
        cfg = fixture_config()
        cfg["repos"].append(cfg["repos"][0])
        with self.assertRaises(ValueError):
            harness.validate_config(cfg)
        cfg = fixture_config()
        cfg["default_runs"] = 0
        with self.assertRaises(ValueError):
            harness.validate_config(cfg)

    def test_rejects_shell_string_and_duplicate_workload(self):
        cfg = fixture_config()
        cfg["repos"][0]["workloads"][0]["cmd"] = "echo no"
        with self.assertRaises(ValueError):
            harness.validate_config(cfg)
        cfg = fixture_config()
        cfg["repos"][0]["workloads"] *= 2
        with self.assertRaises(ValueError):
            harness.validate_config(cfg)

    def test_environment_does_not_copy_api_keys(self):
        with patch.dict(os.environ, {"GITHUB_TOKEN": "fake", "OPENAI_API_KEY": "fake"}):
            env = harness.offline_env()
        self.assertNotIn("GITHUB_TOKEN", env)
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertEqual(env["CARGO_NET_OFFLINE"], "true")

    def test_wait4_resource_accounting_and_timeout(self):
        env = harness.offline_env()
        cwd = Path.cwd()
        big = harness.run_once(
            [sys.executable, "-c", "x=bytearray(256*1024*1024)"], cwd, env, [], 10
        )
        small = harness.run_once([sys.executable, "-c", "pass"], cwd, env, [], 10)
        self.assertEqual(big["status"], "EXECUTED")
        self.assertEqual(small["exit_code"], 0)
        if sys.platform.startswith("linux") or sys.platform == "darwin":
            self.assertGreater(big["peak_rss_bytes"], small["peak_rss_bytes"])
            self.assertGreaterEqual(small["cpu_ms"], 0)
        timed = harness.run_once(
            [sys.executable, "-c", "import time;time.sleep(3)"], cwd, env, [], 0.04
        )
        self.assertEqual(timed["status"], "TIMEOUT")
        self.assertLess(timed["wall_ms"], 2500)

    def test_missing_tool_and_input(self):
        env = harness.offline_env()
        self.assertEqual(
            harness.run_once(["dreamco-missing-tool-12345"], Path.cwd(), env, [], 1)[
                "status"
            ],
            "MISSING_TOOL",
        )
        work = {
            "name": "x",
            "cmd": [sys.executable, "-c", "pass"],
            "stdin_path": "missing-file-12345",
        }
        self.assertEqual(
            harness.benchmark(work, Path.cwd(), Path.cwd(), env, [], 1, 0, 1, "tool")[
                "status"
            ],
            "MISSING_INPUT",
        )

    def test_p95_nearest_rank_and_missing_metrics(self):
        samples = [
            {"wall_ms": float(i), "cpu_ms": None, "peak_rss_bytes": None}
            for i in range(1, 21)
        ]
        stats = harness.summarize(samples)
        self.assertEqual(stats["wall_p95_ms"], 19.0)
        self.assertEqual(stats["wall_median_ms"], 10.5)
        self.assertIsNone(stats["cpu_median_ms"])
        self.assertIsNone(stats["peak_rss_bytes"])

    def test_regression_and_comparability(self):
        def report(value, identity="a", environment="host"):
            return {
                "environment": environment,
                "repos": [
                    {
                        "name": "repo",
                        "workloads": [
                            {
                                "name": "work",
                                "status": "PASS",
                                "wall_median_ms": value,
                                "workload_identity": identity,
                            }
                        ],
                    }
                ],
            }

        old, new = report(100), report(112)
        harness.compare(new, old, 10)
        self.assertEqual(new["repos"][0]["workloads"][0]["comparison"], "REGRESSION")
        new = report(80, identity="changed")
        harness.compare(new, old, 10)
        self.assertEqual(new["repos"][0]["workloads"][0]["comparison"], "INCOMPARABLE")
        new = report(80, environment="other")
        harness.compare(new, old, 10)
        self.assertEqual(new["repos"][0]["workloads"][0]["comparison"], "INCOMPARABLE")

    def test_missing_guard_blocks_before_any_command(self):
        args = argparse.Namespace(
            allow_unisolated=False,
            environment_id="fixture",
            repo=None,
            skip_build=False,
            skip_tests=False,
        )
        with (
            patch.object(harness, "select_guard", return_value=([], "unverified")),
            patch.object(harness, "run_once") as runner,
        ):
            report = harness.run_report(fixture_config(), Path.cwd(), args)
        self.assertEqual(report["status"], "BLOCKED_NETWORK_GUARD")
        runner.assert_not_called()

    def test_failed_workload_does_not_hide_independent_workload(self):
        cfg = fixture_config()
        cfg["repos"][0]["workloads"].insert(
            0, {"name": "bad", "cmd": [sys.executable, "-c", "raise SystemExit(3)"]}
        )
        args = argparse.Namespace(
            allow_unisolated=True,
            environment_id="fixture",
            repo=None,
            skip_build=False,
            skip_tests=False,
        )
        with patch.object(harness, "select_guard", return_value=([], "unverified")):
            report = harness.run_report(cfg, Path.cwd(), args)
        self.assertEqual(report["repos"][0]["workloads"][0]["status"], "FAIL")
        self.assertEqual(report["repos"][0]["workloads"][1]["status"], "PASS")
        self.assertEqual(report["status"], "INCOMPLETE_UNVERIFIED_NETWORK")

    def test_dashboard_escapes_target_names(self):
        report = {
            "timestamp": "2026-12-28T00:00:00Z",
            "status": "FAIL",
            "environment": {"network_guard": "unverified"},
            "repos": [
                {
                    "name": "<script>alert(1)</script>",
                    "status": "MISSING_PATH",
                    "checks": [],
                    "workloads": [],
                }
            ],
        }
        page = dashboard.render([report])
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)

    def test_full_cli_with_verified_guard_and_no_baseline_on_skips(self):
        prefix, guard = harness.select_guard(harness.offline_env())
        if not shutil.which("git"):
            self.assertEqual(
                harness.git_state(Path.cwd(), harness.offline_env(), prefix)["state"],
                "UNAVAILABLE",
            )
            return
        if not prefix:
            args = argparse.Namespace(
                allow_unisolated=False,
                environment_id="test-host",
                repo=None,
                skip_build=False,
                skip_tests=False,
            )
            self.assertEqual(
                harness.run_report(fixture_config(), Path.cwd(), args)["status"],
                "BLOCKED_NETWORK_GUARD",
            )
            return
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "fixture"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / "fixture.txt").write_text("synthetic\n")
            subprocess.run(["git", "-C", str(repo), "add", "fixture.txt"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "-c",
                    "user.name=Test Fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "commit",
                    "-qm",
                    "fixture",
                ],
                check=True,
            )
            config = root / "targets.json"
            config.write_text(json.dumps(fixture_config("fixture")))
            out = root / "reports"
            args = [
                "--config",
                str(config),
                "--reports-dir",
                str(out),
                "--environment-id",
                "test-host",
                "--trusted-local",
                "--save-baseline",
            ]
            self.assertEqual(harness.main(args), 0)
            baseline = (out / "baseline.json").read_bytes()
            self.assertTrue(baseline)
            report = json.loads(baseline)
            self.assertEqual(report["environment"]["network_guard"], guard)
            self.assertEqual(report["repos"][0]["source_before"]["state"], "CLEAN")
            self.assertEqual(report["repos"][0]["workloads"][0]["runs"], 2)
            self.assertIsNotNone(report["repos"][0]["workloads"][0]["wall_median_ms"])
            self.assertEqual(harness.main(args + ["--skip-tests"]), 1)
            self.assertEqual((out / "baseline.json").read_bytes(), baseline)
            html = dashboard.render(dashboard.load_reports(out))
            self.assertIn("fixture", html)
            self.assertIn("FAIL", html)


if __name__ == "__main__":
    unittest.main()
