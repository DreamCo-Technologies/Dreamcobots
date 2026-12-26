from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/documentation-catalog.yml"


def test_documentation_catalog_workflow_is_scoped_to_documentation_inputs():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert 'pull_request:\n    paths:' in text
    assert 'push:\n    branches: [main]\n    paths:' in text
    assert text.count('"**/*.md"') == 2
    assert text.count('"**/*.mdx"') == 2
    assert text.count('"docs/knowledge-base/**"') == 2
    assert text.count('"config/markdown-requirements-audit.json"') == 2
    assert text.count('"config/documentation-status-overrides.json"') == 2
    assert text.count('"tools/verify_documentation_evidence.py"') == 2
    assert text.count('"tests/test_documentation_catalog_workflow.py"') == 2
    assert "workflow_dispatch:" in text
    assert "publish-markdown-audit-snapshots" in text
    assert "contents: write" in text
    assert 'git push origin "HEAD:${HEAD_BRANCH}"' in text
    assert "git push --force" not in text
