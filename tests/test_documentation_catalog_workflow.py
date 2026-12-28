import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/documentation-catalog.yml"


class DocumentationCatalogWorkflowTests(unittest.TestCase):
    def test_workflow_is_scoped_to_documentation_inputs(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("pull_request:\n    paths:", text)
        self.assertIn("push:\n    branches: [main]\n    paths:", text)
        for path in (
            "**/*.md",
            "**/*.mdx",
            "docs/knowledge-base/**",
            "config/markdown-requirements-audit.json",
            "config/documentation-status-overrides.json",
            "tools/verify_documentation_evidence.py",
            "tests/test_documentation_catalog_workflow.py",
            "scripts/build_markdown_knowledge_base.py",
            "tools/audit_markdown_implementation_gaps.py",
            "config/buddy/markdown-implementation-gap-policy.json",
            "tests/test_markdown_implementation_gaps.py",
        ):
            with self.subTest(path=path):
                self.assertEqual(text.count(f'"{path}"'), 2)

    def test_exact_head_validation_cannot_publish_or_switch_branches(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("contents: read", text)
        self.assertIn("actions: read", text)
        self.assertIn(
            "ref: ${{ github.event.pull_request.head.sha || github.sha }}", text
        )
        self.assertIn("persist-credentials: false", text)
        self.assertNotIn("contents: write", text)
        self.assertNotIn("pull-requests: write", text)
        self.assertNotIn("persist-credentials: true", text)
        self.assertNotIn("git push", text)
        self.assertNotIn("git rebase", text)
        self.assertNotIn("git checkout", text)

    def test_committed_snapshots_must_match_generated_evidence(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        for required_check in (
            "git diff --exit-code -- docs/knowledge-base/",
            "git status --porcelain -- docs/knowledge-base/",
            "python3 scripts/build_markdown_knowledge_base.py --check",
            "python3 tools/audit_markdown_implementation_gaps.py --check",
            "git diff --exit-code -- config/markdown-requirements-audit.json website/data/markdown-requirements-audit.json",
            "git diff --exit-code -- command-center/data/documentation-status.json website/data/command-center/documentation-status.json",
            "python3 tools/build_documentation_catalog.py --check",
            "python3 tools/verify_documentation_evidence.py",
        ):
            with self.subTest(check=required_check):
                self.assertIn(required_check, text)


if __name__ == "__main__":
    unittest.main()
