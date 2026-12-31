from __future__ import annotations

import json

from tools import build_parallel_benchmark_gap_registry as registry
from tools import build_work_platform_benchmarks as work_platform


def test_one_task_on_many_platforms_keeps_every_case(tmp_path, monkeypatch):
    task = {
        "task_id": "onet-1",
        "task": "Design, write and develop software for customer service",
        "automation_level": "assisted",
    }
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({"task_count": 1, "tasks": [task]}))
    generated = tmp_path / "config/generated"
    backlog = generated / "work-platform-benchmark-backlog.json"
    monkeypatch.setattr(work_platform, "ROOT", tmp_path)
    monkeypatch.setattr(work_platform, "WORK", catalog)
    monkeypatch.setattr(work_platform, "OUT", backlog)
    assert work_platform.main() == 0
    cases = json.loads(backlog.read_text())["cases"]
    assert len(cases) > 1
    assert {case["task_id"] for case in cases} == {"onet-1"}

    monkeypatch.setattr(registry, "ROOT", tmp_path)
    monkeypatch.setattr(registry, "GEN", generated)
    monkeypatch.setattr(registry, "OUT", generated / "registry.json")
    monkeypatch.setattr(registry, "REPORT", tmp_path / "reports/registry.md")
    assert registry.main() == 0
    result = json.loads((generated / "registry.json").read_text())
    assert result["source_errors"] == []
    assert result["benchmark_case_count"] == len(cases)
