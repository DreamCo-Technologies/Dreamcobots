from __future__ import annotations

import unittest

from tools.run_system_speed_accuracy_benchmarks import (
    artifact_diagnostics,
    summarize_failure_diagnostics,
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
        stripe_token = "sk" + "_live_" + "A" * 16
        output = f"not ok 3 - fixture {stripe_token} must not leak"
        self.assertEqual(
            summarize_failures(output, ""),
            ["fixture [REDACTED_CREDENTIAL] must not leak"],
        )

    def test_redacts_common_credential_families(self) -> None:
        aws_key = "A" + "K" + "I" + "A" + "A" * 16
        gcp_key = "A" + "I" + "z" + "a" + "A" * 24
        slack_token = "xoxb-" + "A" * 20
        api_key_value = "private" + "-value"
        pem_header = "-----BEGIN " + "RSA " + "PRIVATE" + " " + "KEY-----"
        output = "\n".join(
            [
                f"not ok 1 - aws {aws_key}",
                f"not ok 2 - gcp {gcp_key}",
                f"not ok 3 - slack {slack_token}",
                f"not ok 4 - api_key={api_key_value}",
                f"not ok 5 - {pem_header}",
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

    def test_failure_diagnostics_capture_only_safe_metadata(self) -> None:
        github_token = "ghp_" + "A" * 36
        aws_key = "A" + "K" + "I" + "A" + "A" * 16
        output = "\n".join(
            [
                "not ok 1 - governed route",
                "  failureType: testCodeFailure",
                "  code: ERR_ASSERTION",
                "  location: tests/example.test.ts:12:3",
                f"  error: Expected token={github_token} to be redacted",
                f"  expected: {aws_key}",
                "  actual: private response body",
            ]
        )
        diagnostics = summarize_failure_diagnostics(output, "")
        self.assertEqual(
            diagnostics,
            [
                "failureType: testCodeFailure",
                "code: ERR_ASSERTION",
                "location: tests/example.test.ts:12:3",
            ],
        )
        self.assertNotIn(github_token, " ".join(diagnostics))
        self.assertNotIn(aws_key, " ".join(diagnostics))
        self.assertNotIn("private response body", " ".join(diagnostics))

    def test_diagnostics_ignore_multiline_payloads_and_redact_every_metadata_field(
        self,
    ) -> None:
        stripe_token = "sk" + "_live_" + "A" * 16
        aws_key = "A" + "K" + "I" + "A" + "B" * 16
        output = "\\n".join(
            [
                f"  failureType: {stripe_token}",
                f"  code: {aws_key}",
                "  location: tests/safe.test.ts:12:3",
                "  actual: |-",
                "    location: private-token-value",
                "    failureType: private-response",
                "  expected: >-",
                "    code: ERR_SECRET_PRIVATE_VALUE",
            ]
        )
        diagnostics = summarize_failure_diagnostics(output, "")
        self.assertEqual(
            diagnostics,
            [
                "failureType: [REDACTED_CREDENTIAL]",
                "code: [REDACTED_CREDENTIAL]",
                "location: tests/safe.test.ts:12:3",
            ],
        )
        self.assertNotIn(stripe_token, " ".join(diagnostics))
        self.assertNotIn(aws_key, " ".join(diagnostics))
        self.assertNotIn("private-token-value", " ".join(diagnostics))
        self.assertNotIn("ERR_SECRET_PRIVATE_VALUE", " ".join(diagnostics))

    def test_artifact_diagnostics_never_persist_raw_command_output(self) -> None:
        diagnostics = artifact_diagnostics(
            {
                "stdout_tail": "private response body",
                "stderr_tail": "traceback with sensitive context",
                "failure_summary": ["test_expected_failure"],
            }
        )
        self.assertEqual(
            diagnostics,
            {
                "failure_summary": ["test_expected_failure"],
                "failure_diagnostics": [],
            },
        )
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
