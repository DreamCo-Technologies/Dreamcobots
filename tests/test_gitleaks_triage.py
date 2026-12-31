from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from tools.triage_gitleaks_findings import build_triage, main


class GitleaksTriageTests(unittest.TestCase):
    def test_supply_chain_workflow_scans_current_tree_and_full_history(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github"
            / "workflows"
            / "release-supply-chain-evidence.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("fetch-depth: 0", workflow)
        self.assertIn("timeout-minutes: 120", workflow)
        for step in (
            "Generate CycloneDX SBOM",
            "Validate generated supply-chain artifacts",
        ):
            self.assertIn(
                f"name: {step}\n        if: ${{{{ !cancelled() }}}}", workflow
            )
        self.assertIn("python -m tools.review_gitleaks_findings", workflow)
        self.assertIn("vars.DREAMCO_GITLEAKS_OWNER_PUBLIC_KEYS", workflow)
        self.assertIn("tests.test_review_gitleaks_findings", workflow)
        self.assertNotIn("continue-on-error", workflow)
        self.assertNotIn("--exit-code 0", workflow)
        self.assertNotIn("paths:", workflow)

    def test_gitleaks_allowlist_is_limited_to_exact_redaction_marker(self):
        root = Path(__file__).resolve().parents[1]
        config = (root / ".gitleaks.toml").read_text(encoding="utf-8")
        self.assertIn("useDefault = true", config)
        self.assertIn('regexTarget = "secret"', config)
        self.assertIn(r"^\[REDACTED\]$", config)
        self.assertNotIn("paths =", config)
        self.assertEqual(
            hashlib.sha256(config.encode()).hexdigest(),
            "9a019c7809909a9a7eac1434e4c267865896662a1a1c4748fa57a544393f9bde",
        )

    def test_gitleaks_allowlist_is_limited_to_exact_redaction_marker(self):
        root = Path(__file__).resolve().parents[1]
        config = (root / ".gitleaks.toml").read_text(encoding="utf-8")
        self.assertIn("useDefault = true", config)
        self.assertIn('regexTarget = "secret"', config)
        self.assertIn(r"^\[REDACTED\]$", config)
        self.assertNotIn("paths =", config)

    def finding(self, **overrides):
        value = {
            "RuleID": "generic-api-key",
            "Description": "test detector fixture",
            "StartLine": 7,
            "EndLine": 7,
            "StartColumn": 3,
            "EndColumn": 16,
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

    def test_groups_only_by_nonsecret_fingerprint_without_emitting_secret_values(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            (root / "tests" / "fixture.py").write_text("# fixture\n", encoding="utf-8")
            report = [
                self.finding(),
                self.finding(Date="2026-12-02T00:00:00Z"),
            ]

            redacted, triage = build_triage(report, root, "c" * 40, "v8.24.2")

            self.assertEqual(triage["finding_count"], 2)
            self.assertEqual(triage["redacted_occurrence_group_count"], 1)
            self.assertEqual(triage["secret_values_redacted_count"], 2)
            group = triage["groups"][0]
            self.assertEqual(group["identity"], "redacted_occurrence_only")
            self.assertRegex(group["group_id"], r"^occurrence:[0-9a-f]{64}$")
            self.assertEqual(redacted[0]["TriageGroupId"], group["group_id"])
            self.assertNotIn("secret_sha256", group)
            self.assertEqual(group["occurrences"], 2)
            self.assertEqual(group["current_file_presence"], "present")
            self.assertEqual(group["path_presence"]["tests/fixture.py"], True)
            self.assertEqual(triage["scanned_commit_sha"], "c" * 40)
            self.assertEqual(triage["tool_version"], "v8.24.2")
            self.assertEqual(redacted[0]["Secret"], "[REDACTED]")
            self.assertEqual(
                (redacted[0]["StartColumn"], redacted[0]["EndColumn"]), (3, 16)
            )
            self.assertEqual(redacted[0]["Match"], "[REDACTED]")
            serialized = json.dumps({"redacted": redacted, "triage": triage})
            self.assertNotIn("synthetic-fixture", serialized)
            self.assertNotIn("synthetic fixture context", serialized)
            self.assertNotIn("must-not-be-copied", serialized)
            self.assertNotIn("must not be copied", serialized)

    def test_identical_secret_values_at_distinct_fingerprints_are_not_correlated(self):
        _, triage = build_triage(
            [
                self.finding(),
                self.finding(
                    Fingerprint="tests/other.py:bbbbbbbb:7", File="tests/other.py"
                ),
            ]
        )
        self.assertEqual(triage["finding_count"], 2)
        self.assertEqual(triage["redacted_occurrence_group_count"], 2)
        self.assertEqual(len({group["group_id"] for group in triage["groups"]}), 2)
        self.assertTrue(all("secret_sha256" not in group for group in triage["groups"]))

    def test_redacted_input_does_not_claim_secret_identity(self):
        redacted, triage = build_triage(
            [
                self.finding(Secret="[REDACTED]", Match="[REDACTED]"),
            ]
        )
        self.assertEqual(triage["redacted_occurrence_group_count"], 1)
        self.assertEqual(triage["groups"][0]["identity"], "redacted_occurrence_only")
        self.assertRegex(triage["groups"][0]["group_id"], r"^occurrence:[0-9a-f]{64}$")
        self.assertEqual(redacted[0]["TriageGroupId"], triage["groups"][0]["group_id"])
        self.assertEqual(triage["secret_values_redacted_count"], 0)
        self.assertNotIn("secret_sha256", triage["groups"][0])
        self.assertEqual(redacted[0]["Secret"], "[REDACTED]")

    def test_every_finding_remains_manual_review_required(self):
        _, triage = build_triage(
            [self.finding(), self.finding(RuleID="stripe-access-token")]
        )
        self.assertEqual(
            triage["findings_by_rule"],
            {
                "generic-api-key": 1,
                "stripe-access-token": 1,
            },
        )
        self.assertTrue(
            all(
                group["review_status"] == "manual_review_required"
                for group in triage["groups"]
            )
        )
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
                "--repository-root",
                str(root),
                "--redacted-report-output",
                str(redacted_path),
                "--triage-output",
                str(triage_path),
                "--scanned-commit-sha",
                "d" * 40,
                "--tool-version",
                "v8.24.2",
            ]
            with patch("sys.argv", args), redirect_stdout(stdout):
                self.assertEqual(main(), 0)
            redacted_text = redacted_path.read_text(encoding="utf-8")
            triage_text = triage_path.read_text(encoding="utf-8")
            self.assertNotIn(
                "synthetic-fixture", redacted_text + triage_text + stdout.getvalue()
            )
            self.assertNotIn("secret_sha256", triage_text)
            self.assertRegex(
                json.loads(triage_text)["groups"][0]["group_id"],
                r"^occurrence:[0-9a-f]{64}$",
            )
            self.assertEqual(json.loads(redacted_text)[0]["Secret"], "[REDACTED]")
            self.assertEqual(json.loads(triage_text)["scanned_commit_sha"], "d" * 40)

    def test_invalid_scanned_commit_sha_fails_closed(self):
        with self.assertRaises(ValueError):
            build_triage([self.finding()], scanned_commit_sha="not-a-commit")

    def test_invalid_report_fails_closed(self):
        with self.assertRaises(TypeError):
            build_triage({"not_findings": []})


if __name__ == "__main__":
    unittest.main()
