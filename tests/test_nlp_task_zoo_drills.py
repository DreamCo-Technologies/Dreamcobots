import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "study_packs" / "nlp-tasks"
spec = importlib.util.spec_from_file_location("drill_runner", ROOT / "drill_runner.py")
dr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dr)


def test_all_five_tasks_present():
    idx = json.loads((ROOT / "index.json").read_text())
    assert [t["task"] for t in idx["tasks"]] == dr.TASKS
    for t in dr.TASKS:
        for f in ("CARD.md", "drills.jsonl", "evals.json", "sources.json"):
            assert (ROOT / t / f).exists()


def test_no_training_and_no_pin_without_evidence():
    for t in dr.TASKS:
        assert (
            json.loads((ROOT / t / "evals.json").read_text())["train_allowed"] is False
        )
        src = json.loads((ROOT / t / "sources.json").read_text())
        assert src["automatic_weight_download"] is False
        for e in src["hf_models"] + src["hf_datasets"]:
            # A pin is allowed only when a committed evidence run used that exact revision.
            if e["revision"] is not None:
                runs = (ROOT / t / "evidence").glob("run_*.json")
                assert any(e["revision"] in run.read_text() for run in runs), e
                assert e["pin_status"] == "pinned" and e["license"] != "TBD", e
                continue
            # Unverified seeds stay "TBD"; known non-commercial seeds are labelled and never commercial.
            assert e["license"] == "TBD" or (
                e["license"].startswith("cc-by-nc") and e.get("commercial_ok") is False
            ), e


def test_selftest_scorer_separates_gold_from_wrong():
    r = dr.selftest()
    assert r["ok"], r


def test_unanswerable_qa_requires_empty():
    d = {"gold": "", "unanswerable": True}
    assert dr.item_score("qa", d, "") == 1.0
    assert dr.item_score("qa", d, "Bob") == 0.0
