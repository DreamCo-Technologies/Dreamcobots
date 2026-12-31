import json
import re
import subprocess
import sys
from itertools import chain
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _build(tmp_path):
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_universal_curriculum.py"),
            "--output",
            str(tmp_path),
        ],
        check=True,
    )
    return {
        split: [
            json.loads(line)
            for line in (tmp_path / f"universal_{split}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        for split in ("train", "holdout")
    }


def test_curriculum_has_1560_records_and_disjoint_holdout(tmp_path):
    splits = _build(tmp_path)
    for split, rows in splits.items():
        assert rows
        assert all(row["split"] == split for row in rows)
    train_ids = {row["id"] for row in splits["train"]}
    holdout_ids = {row["id"] for row in splits["holdout"]}
    assert train_ids.isdisjoint(holdout_ids)
    assert len(train_ids | holdout_ids) == 65 * 6 * 4


def test_every_record_follows_the_schema(tmp_path):
    schema = json.loads(
        (ROOT / "schemas/curriculum.schema.json").read_text(encoding="utf-8")
    )
    fields = schema["properties"]
    for row in chain.from_iterable(_build(tmp_path).values()):
        assert set(row) == set(schema["required"]) == set(fields)
        assert re.fullmatch(fields["id"]["pattern"], row["id"])
        assert row["execution_mode"] in fields["execution_mode"]["enum"]
        assert row["license"] == fields["license"]["const"]
        assert len(row["prompt"]) >= fields["prompt"]["minLength"]
        assert len(row["completion"]) >= fields["completion"]["minLength"]
