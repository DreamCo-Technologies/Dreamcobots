import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "config" / "change-impact-test-policy.json"
EXEMPTIONS = ROOT / "config" / "change-impact-test-exemptions.json"


class ChangeImpactTestPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = json.loads(POLICY.read_text(encoding="utf-8"))
        cls.exemptions = json.loads(EXEMPTIONS.read_text(encoding="utf-8"))

    def test_executable_extensions_cover_repo_languages(self):
        extensions = set(self.policy["executable_extensions"])
        for ext in {".py", ".ts", ".tsx", ".js", ".mjs", ".cjs"}:
            self.assertIn(ext, extensions)

    def test_high_risk_paths_cover_money_auth_security_and_data(self):
        words = set(self.policy["high_risk_path_keywords"])
        for word in {"stripe", "payment", "billing", "auth", "security", "secret", "privacy", "webhook", "migration", "database", "deploy", "permission", "tenant", "delete"}:
            self.assertIn(word, words)
        aliases = self.policy["high_risk_test_aliases"]
        self.assertIn("stripe", aliases)
        self.assertIn("auth", aliases)
        self.assertIn("database", aliases)

    def test_changed_executable_code_requires_relevant_evidence(self):
        blockers = " ".join(self.policy["release_blockers"]).lower()
        self.assertIn("no relevant verification evidence", blockers)
        self.assertIn("domain-relevant stronger evidence", blockers)
        self.assertIn("shared-core change lacks dependent-system regression evidence", blockers)

    def test_focused_mappings_reference_owned_sources_and_changed_test_paths(self):
        mappings = self.policy["focused_test_mappings"]
        self.assertGreaterEqual(len(mappings), 2)
        sources = []
        for mapping in mappings:
            self.assertTrue(mapping["sources"])
            self.assertTrue(mapping["tests"])
            self.assertTrue(all(test.startswith("tests/") for test in mapping["tests"]))
            sources.extend(mapping["sources"])
        self.assertEqual(len(sources), len(set(sources)))
        self.assertIn("client/src/components/ui/calendar.tsx", sources)
        self.assertIn("website/nav.js", sources)

    def test_focused_mappings_cover_non_matching_source_and_test_names(self):
        by_source = {
            source: set(mapping["tests"])
            for mapping in self.policy["focused_test_mappings"]
            for source in mapping["sources"]
        }
        self.assertIn("tests/test_decision_planning.py", by_source["buddy_os/intelligence/planner_arbitration.py"])
        self.assertIn("tests/test_decision_planning.py", by_source["buddy_os/intelligence/prediction_error.py"])
        self.assertIn("tests/buddy-expert-mode-page.test.mjs", by_source["server/routes.ts"])
        self.assertIn("tests/oauth-login-policy.test.mjs", by_source["website/sign-in.js"])
        self.assertIn("tests/test_repository_browser.py", by_source["tools/generate_command_center_data.py"])
        self.assertIn("tests/lead-engine-storage-contract.test.mjs", by_source["server/routes.ts"])
        self.assertIn("tests/lead-engine-storage-contract.test.mjs", by_source["shared/schema.ts"])
        self.assertIn("tests/command-center-page.test.mjs", by_source["website/buddy-command-center.js"])
        for source in ("website/nav.js", "website/desk-chrome.js"):
            self.assertIn("tests/shared-repository-controls.test.mjs", by_source[source])


    def test_conversation_ownership_changes_have_domain_specific_evidence(self):
        mappings = self.policy["focused_test_mappings"]
        by_source = {
            source: set(mapping["tests"])
            for mapping in mappings
            for source in mapping["sources"]
        }
        sources = {
            "server/routes.ts",
            "server/storage.ts",
            "shared/schema.ts",
            "shared/routes.ts",
            "server/provider_integrations/chat/routes.ts",
            "server/provider_integrations/chat/storage.ts",
            "server/provider_integrations/audio/routes.ts",
            "client/src/lib/conversation-auth.ts",
            "client/src/lib/queryClient.ts",
            "client/src/hooks/use-conversations.ts",
            "client/provider_integrations/audio/useVoiceStream.ts",
            "website/sign-in.js",
            "migrations/0004_conversation_ownership.sql",
        }
        for source in sources:
            self.assertTrue(
                {"tests/conversation-ownership-contract.test.mjs", "tests/conversation-ownership.integration.test.ts"}
                .issubset(by_source[source]),
                source,
            )
        for risk in {"auth", "security", "privacy", "migration", "schema", "database", "permission", "delete", "identity"}:
            self.assertIn("ownership", self.policy["high_risk_test_aliases"][risk])

    def test_colocated_learning_tests_are_explicitly_recognized(self):
        expected = {
            "buddy/learning/continuous_learning_controller_test.py",
            "buddy/learning/registered_runner_test.py",
            "buddy/learning/workflow_benchmark_readiness_test.py",
        }
        self.assertTrue(expected.issubset(set(self.policy["test_paths"])))
        mappings = self.policy["focused_test_mappings"]
        self.assertTrue(any(
            "tools/audit_change_test_coverage.py" in row["sources"]
            and "tests/test_change_impact_test_policy.py" in row["tests"]
            for row in mappings
        ))

    def test_silent_test_bypasses_are_explicit_blockers(self):
        blockers = " ".join(self.policy["release_blockers"]).lower()
        self.assertIn("test file deleted", blockers)
        self.assertIn("test skip marker", blockers)
        anti = " ".join(self.policy["evidence_rules"]["anti_bypass"]).lower()
        self.assertIn("deleted", anti)
        self.assertIn("skip", anti)
        self.assertIn("unrelated", anti)
        self.assertGreaterEqual(len(self.policy["skip_markers"]), 6)

    def test_exemptions_are_explicit_and_temporary(self):
        required = set(self.policy["exemptions"]["required_fields"])
        self.assertEqual(required, {"path", "reason", "owner", "expires"})
        self.assertIn("temporary", self.policy["exemptions"]["rule"].lower())
        self.assertIn("cannot be used for critical", self.policy["exemptions"]["rule"].lower())
        self.assertIsInstance(self.exemptions["exemptions"], list)

    def test_policy_does_not_claim_bug_free_proof(self):
        self.assertIn("cannot prove absence of every defect", self.policy["truth_rule"].lower())


if __name__ == "__main__":
    unittest.main()
