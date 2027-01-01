"""Checks for the starter models' curriculum: the generated practice text and the course bridge."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CURRICULUM = ROOT / "starter_models/curriculum"
sys.path.insert(0, str(CURRICULUM))
sys.path.insert(0, str(ROOT / "tools/starter_model"))
import rights
import synthetic


def test_synthetic_curriculum_is_deterministic_and_holds_out_different_lines(tmp_path):
    first = synthetic.build(tmp_path / "a", per_skill=300, holdout=60)
    second = synthetic.build(tmp_path / "b", per_skill=300, holdout=60)
    assert first == second
    for skill in synthetic.SKILLS:
        a = (tmp_path / "a" / f"{skill}_train.txt").read_text()
        assert a == (tmp_path / "b" / f"{skill}_train.txt").read_text()
        held = set((tmp_path / "a" / f"{skill}_holdout.txt").read_text().splitlines())
        assert len(held) > 1
        mixed_train = set((tmp_path / "a" / "train.txt").read_text().splitlines())
        leaked = held & mixed_train
        sample = sorted(leaked)[:3]
        assert not leaked, f"{skill}: held-out sentences in training: {sample}"
    mixed = (tmp_path / "a" / "train.txt").read_text().splitlines()
    assert len(mixed) == 300 * len(synthetic.SKILLS)


def test_synthetic_answers_are_correct():
    for line in synthetic.lines("math", 200, 5):
        if "+" in line and "=" in line:
            left, right = line.split("=")
            a, b = left.split("+")
            assert int(a) + int(b) == int(right)
    for line in synthetic.lines("solving", 200, 6):
        if line.startswith("had "):
            words = line.replace(",", "").split()
            assert int(words[1]) - int(words[4]) == int(words[6])


def test_bootcamp_and_courses_go_through_the_rights_check(tmp_path):
    listing = subprocess.run(
        [sys.executable, str(CURRICULUM / "courses.py"), "list"],
        capture_output=True,
        text=True,
        check=True,
    )
    courses = json.loads((ROOT / "config/bot-training-courses.json").read_text())[
        "courses"
    ]
    assert len(listing.stdout.splitlines()) == len(courses)
    try:
        rights.approval()
        approved = True
    except rights.RightsError:
        approved = False
    out = tmp_path / "bootcamp"
    res = subprocess.run(
        [sys.executable, str(CURRICULUM / "courses.py"), "base", str(out)],
        capture_output=True,
        text=True,
        check=False,
    )
    one = subprocess.run(
        [
            sys.executable,
            str(CURRICULUM / "courses.py"),
            "course",
            courses[0]["id"],
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if approved:
        assert res.returncode == 0 and (out / "base.txt").exists()
    else:
        for r in (res, one):
            assert r.returncode == 3 and "rights check" in r.stderr
        assert not out.exists(), "nothing may be written while the approval is pending"
