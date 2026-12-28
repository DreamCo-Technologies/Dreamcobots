#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_updates_now as pipeline

ROOT = Path(__file__).resolve().parents[1]


class BuildUpdatesNowTest(unittest.TestCase):
    def test_pipeline_script_exists(self):
        self.assertTrue((ROOT / "tools" / "build_updates_now.py").exists())

    def test_required_builders_exist(self):
        for name in (
            "scan_bot_fleet.py",
            "compile_md_bots.py",
            "build_dream_systems.py",
            "place_original_bots.py",
            "register_grok_team.py",
            "build_grok_bot_twins.py",
            "route_grok_twins.py",
            "prove_buddy_learning.py",
        ):
            self.assertTrue((ROOT / "tools" / name).exists(), name)

    def test_pipeline_never_routes_after_failed_current_builder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stale = root / "config/generated/grok-twin-route.json"
            stale.parent.mkdir(parents=True)
            stale.write_text('{"ok":true}')
            stages = [("build_grok_bot_twins", []), ("route_grok_twins", [])]
            with (
                patch.object(pipeline, "ROOT", root),
                patch.object(pipeline, "STEPS", stages),
                patch.object(
                    pipeline,
                    "run_step",
                    return_value={"name": stages[0][0], "ok": False},
                ) as step,
            ):
                results = pipeline.run_pipeline()
                self.assertFalse(results[1]["ok"])
                self.assertEqual(step.call_count, 1)
                self.assertFalse(stale.exists())

    def test_pipeline_steps_place_route_after_current_builder(self):
        names = [name for name, _ in pipeline.STEPS]
        self.assertLess(
            names.index("build_grok_bot_twins"), names.index("route_grok_twins")
        )
        self.assertLess(
            names.index("route_grok_twins"), names.index("prove_buddy_learning")
        )

    def test_pipeline_calls_router_after_successful_current_builder(self):
        stages = [("build_grok_bot_twins", []), ("route_grok_twins", [])]
        with (
            patch.object(pipeline, "STEPS", stages),
            patch.object(
                pipeline,
                "run_step",
                side_effect=lambda name, _: {"name": name, "ok": True},
            ) as step,
        ):
            self.assertEqual(len(pipeline.run_pipeline()), 2)
            self.assertEqual(step.call_count, 2)

    def test_pipeline_timeout_is_non_success(self):
        with patch.object(
            pipeline.subprocess, "run", side_effect=subprocess.TimeoutExpired([], 180)
        ):
            self.assertEqual(
                pipeline.run_step("router", ["python", "tools/route_grok_twins.py"])[
                    "exit_code"
                ],
                124,
            )


if __name__ == "__main__":
    unittest.main()
