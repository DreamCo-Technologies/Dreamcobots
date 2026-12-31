from __future__ import annotations

import json
from collections import Counter

from tools import build_manufacturing_productivity_benchmarks as manufacturing
from tools import build_parallel_benchmark_gap_registry as registry
from tools import build_universal_capability_benchmark as universal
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


def test_manufacturing_and_universal_benchmark_case_ids_are_unique(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(manufacturing, "ROOT", tmp_path)
    monkeypatch.setattr(manufacturing, "OUT", tmp_path / "manufacturing.json")
    monkeypatch.setattr(universal, "ROOT", tmp_path)
    monkeypatch.setattr(universal, "WORK", tmp_path / "missing.json")
    monkeypatch.setattr(universal, "OUT", tmp_path / "universal.json")
    monkeypatch.setattr(universal, "GAPS", tmp_path / "gaps.json")
    assert manufacturing.main() == 0
    assert universal.main() == 0
    for name in ("manufacturing.json", "universal.json"):
        cases = json.loads((tmp_path / name).read_text())["cases"]
        counts = Counter(case["case_id"] for case in cases)
        assert cases
        assert [case for case, count in counts.items() if count > 1] == []
