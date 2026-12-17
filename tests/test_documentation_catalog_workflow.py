from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/documentation-catalog.yml"


def test_documentation_catalog_workflow_is_scoped_to_documentation_inputs():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert 'pull_request:\n    paths: &documentation_catalog_paths' in text
    assert 'push:\n    branches: [main]\n    paths: *documentation_catalog_paths' in text
    assert '"**/*.md"' in text
    assert '"**/*.mdx"' in text
    assert '"docs/knowledge-base/**"' in text
    assert '"config/markdown-requirements-audit.json"' in text
    assert '"config/documentation-status-overrides.json"' in text
    assert '"tools/verify_documentation_evidence.py"' in text
    assert "workflow_dispatch:" in text
