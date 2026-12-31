import copy
import json
import subprocess
import sys
from pathlib import Path

from tools import build_end_to_end_plan as plan

ROOT = Path(__file__).resolve().parents[1]


def source():
    return json.loads(plan.SOURCE.read_text(encoding="utf-8"))


def test_outputs_are_current():
    result = subprocess.run(
        [sys.executable, "tools/build_end_to_end_plan.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_the_plan_follows_its_own_rules():
    assert plan.problems(source()) == []


def test_broken_plans_are_caught():
    broken = copy.deepcopy(source())
    broken["tasks"][0]["owner"] = "nobody"
    broken["tasks"][1]["after"] = [broken["tasks"][1]["id"]]
    broken["areas"][0]["evidence"] = ["no/such/file.py"]
    broken["areas"][1]["state"] = "DONE"
    found = "\n".join(plan.problems(broken))
    for words in ("unknown owner", "loop", "evidence path missing", "unknown state"):
        assert words in found


def test_no_helper_carries_too_much():
    heavy = copy.deepcopy(source())
    for task in heavy["tasks"]:
        task["owner"] = "claude"
    assert any("share limit" in problem for problem in plan.problems(heavy))


def test_nothing_is_called_real_without_code_tests_and_a_page():
    for area in source()["areas"]:
        if area["state"] == "REAL":
            kinds = {Path(p).parts[0] for p in area["evidence"]}
            assert {"tests", "website"} <= kinds and kinds - {
                "tests",
                "website",
                "docs",
            }, area["id"]


def test_every_markdown_file_is_counted():
    built = json.loads(plan.JSON_OUT.read_text(encoding="utf-8"))
    assert (
        sum(built["markdown_by_area"].values())
        == built["markdown_files"]
        == len(plan.markdown_files())
    )
