from __future__ import annotations

import subprocess
import unittest
from unittest import mock

from tools import pr_recovery_engine as engine


def result(
    code: int, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["gh"], code, stdout, stderr)


class GhJsonTests(unittest.TestCase):
    def call(self, *results):
        with (
            mock.patch.object(engine.subprocess, "run", side_effect=results) as run,
            mock.patch.object(engine.time, "sleep") as sleep,
        ):
            try:
                return engine.gh_json(["pr", "list"]), run, sleep
            except engine.GitHubCliError as error:
                return error, run, sleep

    def test_success_is_parsed_without_retry(self):
        value, run, sleep = self.call(result(0, "[1]"))
        self.assertEqual(value, [1])
        self.assertEqual(run.call_count, 1)
        sleep.assert_not_called()

    def test_gateway_error_is_retried(self):
        value, run, sleep = self.call(
            result(1, stderr="HTTP 502: Bad Gateway"), result(0, "[]")
        )
        self.assertEqual(value, [])
        self.assertEqual(run.call_count, 2)
        self.assertEqual(sleep.call_count, 1)

    def test_persistent_gateway_error_still_fails_with_its_cause(self):
        error, run, _ = self.call(*[result(1, stderr="HTTP 504")] * engine.GH_ATTEMPTS)
        self.assertIsInstance(error, engine.GitHubCliError)
        self.assertIn("HTTP 504", str(error))
        self.assertEqual(run.call_count, engine.GH_ATTEMPTS)

    def test_rate_limit_fails_immediately_with_its_cause(self):
        error, run, sleep = self.call(
            result(1, stderr="API rate limit exceeded for installation")
        )
        self.assertIsInstance(error, engine.GitHubCliError)
        self.assertIn("rate limited", str(error))
        self.assertNotIn("installation", str(error))
        self.assertEqual(run.call_count, 1)
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
