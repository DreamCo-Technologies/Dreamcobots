from __future__ import annotations

import json
import sys

from tools import gpu_job_scheduler


def test_queue_plan_file_is_valid_json_and_never_dispatches(tmp_path, monkeypatch):
    jobs = tmp_path / "jobs.json"
    jobs.write_text(json.dumps([{"job_id": "unsigned"}]), encoding="utf-8")
    out = tmp_path / "plan" / "queue.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["gpu_job_scheduler", "--jobs", str(jobs), "--provider", "self_hosted", "--budget-usd", "0", "--out", str(out)],
    )
    gpu_job_scheduler.main()
    text = out.read_text(encoding="utf-8")
    plan = json.loads(text)
    assert text.endswith("}\n")
    assert plan["selected"] == []
    assert plan["blocked"][0]["job_id"] == "unsigned"
    assert plan["truth_boundary"]["jobs_dispatched"] is False
