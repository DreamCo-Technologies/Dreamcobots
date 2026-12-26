from __future__ import annotations

import json
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
from pathlib import Path

from tools.triage_gitleaks_findings import build_triage, main


class GitleaksTriageTests(unittest.TestCase):
    def test_supply_chain_workflow_scans_current_tree_and_full_history(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release-supply-chain-evidence.yml").read_text(encoding="utf-8")
        self.assertIn("gitleaks detect --source . --no-git --config .gitleaks.toml", workflow)
        self.assertIn("gitleaks-current-triage.json", workflow)
        self.assertIn("gitleaks detect --source . --config .gitleaks.toml --report-format json", workflow)
        self.assertIn("Gitleaks found unresolved history findings", workflow)
        self.assertIn(".github/workflows/release-supply-chain-evidence.yml", workflow)


    def test_gitleaks_allowlists_are_narrow_and_path_scoped(self):
        import tomllib

        root = Path(__file__).resolve().parents[1]
        config = tomllib.loads((root / ".gitleaks.toml").read_text(encoding="utf-8"))
        self.assertTrue(config["extend"]["useDefault"])
        allowlists = config["allowlists"]
        self.assertTrue(allowlists)

        # The only global exception is the exact sanitized redaction marker.
        redaction = allowlists[0]
        self.assertEqual(redaction["regexTarget"], "secret")
        self.assertEqual(redaction["regexes"], [r"^\\[REDACTED\\]$"])
        self.assertNotIn("paths", redaction)

        # Every additional exception is secret-targeted, exact, and path-scoped.
        for rule in allowlists[1:]:
            self.assertEqual(rule.get("regexTarget"), "secret")
            self.assertEqual(rule.get("condition"), "AND")
            self.assertTrue(rule.get("paths"))
            self.assertTrue(rule.get("regexes"))
            for path in rule["paths"]:
                self.assertTrue(path.startswith("^") and path.endswith("$"), path)
            for pattern in rule["regexes"]:
                self.assertTrue(pattern.startswith("^") and pattern.endswith("$"), pattern)
                if ".*" in pattern:
                    self.assertIn(
                        pattern,
                        {"^https://github\\\\.com/.*$", "^https://api\\\\.github\\\\.com/.*$"},
                    )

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
            self.assertEqual(redacted[0]["Match"], "[REDACTED]")
            serialized = json.dumps({"redacted": redacted, "triage": triage})
            self.assertNotIn("synthetic-fixture", serialized)
            self.assertNotIn("synthetic fixture context", serialized)
            self.assertNotIn("must-not-be-copied", serialized)
            self.assertNotIn("must not be copied", serialized)

    def test_identical_secret_values_at_distinct_fingerprints_are_not_correlated(self):
        _, triage = build_triage([
            self.finding(),
            self.finding(
                Fingerprint="tests/other.py:bbbbbbbb:7", File="tests/other.py"
            ),
        ])
        self.assertEqual(triage["finding_count"], 2)
        self.assertEqual(triage["redacted_occurrence_group_count"], 2)
        self.assertEqual(len({group["group_id"] for group in triage["groups"]}), 2)
        self.assertTrue(all("secret_sha256" not in group for group in triage["groups"]))

    def test_redacted_input_does_not_claim_secret_identity(self):
        redacted, triage = build_triage([
            self.finding(Secret="[REDACTED]", Match="[REDACTED]"),
        ])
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
        self.assertEqual(triage["findings_by_rule"], {
            "generic-api-key": 1,
            "stripe-access-token": 1,
        })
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
        with self.assertRaises(ValueError):
            build_triage({"not_findings": []})


if __name__ == "__main__":
    unittest.main()
