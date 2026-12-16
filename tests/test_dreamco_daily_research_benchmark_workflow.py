from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_daily_research_benchmark_installs_declared_python_ci_tools():
    workflow = (ROOT / ".github/workflows/dreamco-daily-research-benchmark.yml").read_text(encoding="utf-8")
    requirements = (ROOT / "requirements-ci-tools.txt").read_text(encoding="utf-8")
    assert "python -m pip install -r requirements-ci-tools.txt" in workflow
    assert "PyYAML" in requirements
    assert "python3 tools/audit_actions_health.py" in workflow
