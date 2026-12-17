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
    assert text.count('"scripts/build_markdown_knowledge_base.py"') == 2
    assert "workflow_dispatch:" in text


def test_generated_status_snapshots_must_match_committed_files():
    text = WORKFLOW.read_text(encoding="utf-8")
    regenerate = text.index("python3 tools/build_documentation_catalog.py\n")
    committed_gate = text.index("git diff --exit-code -- command-center/data/documentation-status.json website/data/command-center/documentation-status.json")
    verify = text.index("python3 tools/build_documentation_catalog.py --check")
    assert regenerate < committed_gate < verify


def test_knowledge_base_generator_is_checked_in_documentation_workflow():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "scripts/build_markdown_knowledge_base.py --check" in text
    assert "tests.test_markdown_knowledge_base_generator" in text
    assert 'scripts/build_markdown_knowledge_base.py' in text
