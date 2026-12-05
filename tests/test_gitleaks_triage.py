from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
from pathlib import Path

from tools.triage_gitleaks_findings import build_triage, main


class GitleaksTriageTests(unittest.TestCase):
    def finding(self, **overrides):
        value = {
            "RuleID": "generic-api-key",
            "Description": "test detector fixture",
            "StartLine": 7,
            "EndLine": 7,
            "File": "tests/fixture.py",
            "Commit": "a" * 40,
            "Link": "https://example.invalid/commit",
            "Entropy": 2.1,
            "Date": "2026-12-01T00:00:00Z",
            "Tags": [],
            "Fingerprint": "tests/fixture.py:aaaaaaaa:7",
            "Secret": "synthetic-fixture",
            "Match": "synthetic fixture context",
            "Email": "must-not-be-copied@example.invalid",
            "Message": "must not be copied",
        }
        value.update(overrides)
        return value

    def test_groups_identical_secret_values_without_emitting_them(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            (root / "tests" / "fixture.py").write_text("# fixture\n", encoding="utf-8")
            report = [
                self.finding(),
                self.finding(
                    File="tests/other.py",
                    Commit="b" * 40,
                    Fingerprint="tests/other.py:bbbbbbbb:7",
                    Date="2026-12-02T00:00:00Z",
                ),
            ]

            redacted, triage = build_triage(report, root, "c" * 40, "v8.24.2")

            self.assertEqual(triage["finding_count"], 2)
            self.assertEqual(triage["content_identified_secret_count"], 1)
            self.assertEqual(triage["redacted_occurrence_group_count"], 0)
            group = triage["groups"][0]
            self.assertEqual(group["secret_sha256"], hashlib.sha256(b"synthetic-fixture").hexdigest())
            self.assertEqual(group["occurrences"], 2)
            self.assertEqual(group["current_file_presence"], "present")
            self.assertEqual(group["path_presence"]["tests/fixture.py"], True)
            self.assertEqual(group["path_presence"]["tests/other.py"], False)
            self.assertEqual(triage["scanned_commit_sha"], "c" * 40)
            self.assertEqual(triage["tool_version"], "v8.24.2")
            self.assertEqual(redacted[0]["Secret"], "[REDACTED]")
            self.assertEqual(redacted[0]["Match"], "[REDACTED]")
            serialized = json.dumps({"redacted": redacted, "triage": triage})
            self.assertNotIn("synthetic-fixture", serialized)
            self.assertNotIn("synthetic fixture context", serialized)
            self.assertNotIn("must-not-be-copied", serialized)
            self.assertNotIn("must not be copied", serialized)

    def test_redacted_input_does_not_claim_secret_identity(self):
        redacted, triage = build_triage([
            self.finding(Secret="[REDACTED]", Match="[REDACTED]"),
        ])
        self.assertEqual(triage["content_identified_secret_count"], 0)
        self.assertEqual(triage["redacted_occurrence_group_count"], 1)
        self.assertEqual(triage["groups"][0]["identity"], "redacted_occurrence_only")
        self.assertIsNone(triage["groups"][0]["secret_sha256"])
        self.assertEqual(redacted[0]["Secret"], "[REDACTED]")

    def test_every_finding_remains_manual_review_required(self):
        _, triage = build_triage([self.finding(), self.finding(RuleID="stripe-access-token")])
        self.assertEqual(triage["findings_by_rule"], {
            "generic-api-key": 1,
            "stripe-access-token": 1,
        })
        self.assertTrue(all(group["review_status"] == "manual_review_required" for group in triage["groups"]))
        self.assertIn("no finding is auto-classified", triage["release_policy"])

    def test_cli_writes_only_redacted_report_and_safe_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = root / "private-gitleaks.json"
            redacted_path = root / "out" / "gitleaks.json"
            triage_path = root / "out" / "gitleaks-triage.json"
            raw.write_text(json.dumps([self.finding()]), encoding="utf-8")
            stdout = StringIO()
            args = [
                "triage_gitleaks_findings.py",
                str(raw),
                "--repository-root", str(root),
                "--redacted-report-output", str(redacted_path),
                "--triage-output", str(triage_path),
                "--scanned-commit-sha", "d" * 40,
                "--tool-version", "v8.24.2",
            ]
            with patch("sys.argv", args), redirect_stdout(stdout):
                self.assertEqual(main(), 0)
            redacted_text = redacted_path.read_text(encoding="utf-8")
            triage_text = triage_path.read_text(encoding="utf-8")
            self.assertNotIn("synthetic-fixture", redacted_text + triage_text + stdout.getvalue())
            self.assertEqual(json.loads(redacted_text)[0]["Secret"], "[REDACTED]")
            self.assertEqual(json.loads(triage_text)["scanned_commit_sha"], "d" * 40)

    def test_invalid_scanned_commit_sha_fails_closed(self):
        with self.assertRaises(ValueError):
            build_triage([self.finding()], scanned_commit_sha="not-a-commit")

    def test_invalid_report_fails_closed(self):
        with self.assertRaises(ValueError):
            build_triage({"not_findings": []})


if __name__ == "__main__":
    unittest.main()
