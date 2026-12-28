from __future__ import annotations

import unittest

from tools.run_system_speed_accuracy_benchmarks import (
    artifact_diagnostics,
    summarize_failures,
)


class SystemSpeedAccuracyFailureSummaryTests(unittest.TestCase):
    def test_extracts_tap_failure_names_without_tracebacks(self) -> None:
        output = """not ok 17 - persona generation requires consent
  ---
  error: unexpected response
  stack: do not persist this
"""
        self.assertEqual(
            summarize_failures(output, ""),
            ["persona generation requires consent"],
        )

    def test_extracts_python_unittest_failure_identifiers(self) -> None:
        output = """FAIL: test_owner_scope (tests.test_persona.PersonaTests)
ERROR: test_revocation (tests.test_persona.PersonaTests)
"""
        self.assertEqual(
            summarize_failures(output, ""),
            [
                "test_owner_scope (tests.test_persona.PersonaTests)",
                "test_revocation (tests.test_persona.PersonaTests)",
            ],
        )

    def test_redacts_credential_shaped_text_in_test_identifier(self) -> None:
        output = "not ok 3 - fixture sk_live_sensitive_value must not leak"
        self.assertEqual(
            summarize_failures(output, ""),
            ["fixture [REDACTED_CREDENTIAL] must not leak"],
        )

    def test_redacts_common_credential_families(self) -> None:
        aws_key = "".join(
            chr(code)
            for code in (
                65,
                75,
                73,
                65,
                49,
                50,
                51,
                52,
                53,
                54,
                55,
                56,
                57,
                48,
                65,
                66,
                67,
                68,
                69,
                70,
            )
        )
        gcp_key = "AIza" + "1234567890" + "abcdefghijkl"
        slack_key = "xoxb-" + "1234567890" + "-abcdef"
        private_key_header = "-" * 5 + "BEGIN RSA PRIVATE KEY" + "-" * 5
        output = "\n".join(
            [
                f"not ok 1 - aws {aws_key}",
                f"not ok 2 - gcp {gcp_key}",
                f"not ok 3 - slack {slack_key}",
                "not ok 4 - api_key=" + "private" + "-value",
                "not ok 5 - " + private_key_header,
                "not ok 6 - " + private_key_header,
            ]
        )
        self.assertEqual(
            summarize_failures(output, ""),
            [
                "aws [REDACTED_CREDENTIAL]",
                "gcp [REDACTED_CREDENTIAL]",
                "slack [REDACTED_CREDENTIAL]",
                "[REDACTED_CREDENTIAL]",
                "[REDACTED_CREDENTIAL]",
            ],
        )

    def test_artifact_diagnostics_never_persist_raw_command_output(self) -> None:
        diagnostics = artifact_diagnostics(
            {
                "stdout_tail": "private response body",
                "stderr_tail": "traceback with sensitive context",
                "failure_summary": ["test_expected_failure"],
            }
        )
        self.assertEqual(diagnostics, {"failure_summary": ["test_expected_failure"]})
        self.assertNotIn("stdout_tail", diagnostics)
        self.assertNotIn("stderr_tail", diagnostics)

    def test_deduplicates_and_bounds_failure_identifiers(self) -> None:
        output = "\n".join(
            [f"not ok {i} - failure {i}" for i in range(1, 8)]
            + ["not ok 8 - failure 1"]
        )
        result = summarize_failures(output, "", limit=5)
        self.assertEqual(result, [f"failure {i}" for i in range(1, 6)])

    def test_returns_empty_for_successful_output(self) -> None:
        self.assertEqual(summarize_failures("ok 1 - passed", ""), [])


if __name__ == "__main__":
    unittest.main()
