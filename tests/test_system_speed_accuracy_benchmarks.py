from __future__ import annotations

import unittest

from tools.run_system_speed_accuracy_benchmarks import summarize_failures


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

    def test_deduplicates_and_bounds_failure_identifiers(self) -> None:
        output = "\n".join(f"not ok {i} - same failure" for i in range(1, 45))
        result = summarize_failures(output, "", limit=5)
        self.assertEqual(result, ["same failure"])

    def test_returns_empty_for_successful_output(self) -> None:
        self.assertEqual(summarize_failures("ok 1 - passed", ""), [])


if __name__ == "__main__":
    unittest.main()
