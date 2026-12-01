import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_curriculum_has_1560_records_and_disjoint_holdout():
    subprocess.run([sys.executable, "scripts/build_universal_curriculum.py"], cwd=ROOT, check=True)
    splits = {}
    for split in ("train", "holdout"):
        rows = [json.loads(x) for x in (ROOT / f"data/curriculum/universal_{split}.jsonl").read_text().splitlines() if x]
        assert rows
        assert all(row["split"] == split for row in rows)
        splits[split] = rows
    train_ids = {row["id"] for row in splits["train"]}
    holdout_ids = {row["id"] for row in splits["holdout"]}
    assert train_ids.isdisjoint(holdout_ids)
    assert len(train_ids | holdout_ids) == 65 * 6 * 4

def test_registry_has_14_known_org_repositories_and_no_false_certification():
    registry = json.loads((ROOT / "config/specialist_repositories.json").read_text())
    assert len(registry["repositories"]) == 14
    assert all(r["github_url"].startswith("https://github.com/DreamCo-Technologies/") for r in registry["repositories"])
    assert all(r["state"] == "manifest_missing" for r in registry["repositories"])

def test_scanner_is_explicit_about_what_pass_means():
    subprocess.run([sys.executable, "scripts/build_universal_curriculum.py"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "tools/scan_frontier_readiness.py"], cwd=ROOT, check=True)
    report = json.loads((ROOT / "evidence/frontier_readiness.json").read_text())
    assert report["scope"] == "repository_contracts_only"
    assert report["status"] in {"PASS", "FAIL"}
    assert report["specialist_repositories"] == 14
