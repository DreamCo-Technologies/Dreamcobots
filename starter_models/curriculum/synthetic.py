"""Rights-free practice text for the native starter models.

Every line is made by this program from a fixed seed, so it needs no rights approval and is
identical everywhere. It covers the five starter skills in small, checkable pieces:

  math      arithmetic and comparisons        "47+35=82"
  code      tiny programs and their results   "def f(x): return x*3 | f(4)=12"
  logic     ordering and if-then reasoning    "ann>bo, bo>cy, so ann>cy: yes"
  language  word order, plurals, opposites     "plural of cat is cats"
  solving   multi-step word problems           "3 boxes of 4 pens is 12 pens"

This text proves the engines learn. It is not DreamCo's real training data: the bootcamp and
courses come in through `courses.py`, which uses the owner's rights check.

Usage: python3 synthetic.py OUT_DIR
Writes train.txt (all skills mixed) plus <skill>_train.txt and <skill>_holdout.txt per skill.
Held-out sentences never appear in any training file (see held_out).
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

SKILLS = ("math", "code", "logic", "language", "solving")
NAMES = ["ann", "bo", "cy", "dee", "eli", "fay", "gus", "hal", "ivy", "jo"]
NOUNS = [
    ("cat", "cats"),
    ("box", "boxes"),
    ("city", "cities"),
    ("bus", "buses"),
    ("leaf", "leaves"),
    ("dog", "dogs"),
    ("key", "keys"),
    ("fox", "foxes"),
    ("cup", "cups"),
    ("dish", "dishes"),
    ("baby", "babies"),
    ("day", "days"),
    ("wolf", "wolves"),
    ("map", "maps"),
    ("watch", "watches"),
    ("story", "stories"),
]
OPPOSITES = [
    ("hot", "cold"),
    ("up", "down"),
    ("big", "small"),
    ("fast", "slow"),
    ("open", "shut"),
    ("early", "late"),
    ("full", "empty"),
    ("light", "dark"),
    ("wet", "dry"),
    ("old", "new"),
    ("high", "low"),
    ("hard", "soft"),
    ("near", "far"),
    ("first", "last"),
    ("win", "lose"),
    ("push", "pull"),
]
ITEMS = ["pens", "apples", "coins", "books", "cards", "seeds"]


class Rng:
    """The same generator the models use for starting weights."""

    def __init__(self, seed: int) -> None:
        self.s = seed & 0xFFFFFFFFFFFFFFFF

    def below(self, n: int) -> int:
        self.s = (
            self.s * 6364136223846793005 + 1442695040888963407
        ) & 0xFFFFFFFFFFFFFFFF
        return (self.s >> 11) % n


def math_line(r: Rng) -> str:
    a, b = r.below(90) + 10, r.below(90) + 10
    kind = r.below(4)
    if kind == 0:
        return f"{a}+{b}={a + b}"
    if kind == 1:
        a, b = max(a, b), min(a, b)
        return f"{a}-{b}={a - b}"
    if kind == 2:
        a, b = a % 13, b % 13
        return f"{a}*{b}={a * b}"
    return f"{a} vs {b}: {'more' if a > b else 'less' if a < b else 'same'}"


def code_line(r: Rng) -> str:
    k, x = r.below(8) + 2, r.below(9) + 1
    kind = r.below(3)
    if kind == 0:
        return f"def f(x): return x*{k} | f({x})={x * k}"
    if kind == 1:
        return f"def g(x): return x+{k} | g({x})={x + k}"
    return f"n=0; for i in range({x}): n+={k} | n={x * k}"


def logic_line(r: Rng) -> str:
    a = NAMES[r.below(len(NAMES))]
    b = NAMES[r.below(len(NAMES))]
    c = NAMES[r.below(len(NAMES))]
    while b == a:
        b = NAMES[r.below(len(NAMES))]
    while c in (a, b):
        c = NAMES[r.below(len(NAMES))]
    if r.below(2):
        return f"{a}>{b}, {b}>{c}, so {a}>{c}: yes"
    return f"{a}>{b}, {b}>{c}, so {c}>{a}: no"


def language_line(r: Rng) -> str:
    if r.below(2):
        one, many = NOUNS[r.below(len(NOUNS))]
        return f"plural of {one} is {many}"
    w, o = OPPOSITES[r.below(len(OPPOSITES))]
    return f"opposite of {w} is {o}"


def solving_line(r: Rng) -> str:
    n, k = r.below(8) + 2, r.below(8) + 2
    item = ITEMS[r.below(len(ITEMS))]
    if r.below(2):
        return f"{n} boxes of {k} {item} is {n * k} {item}"
    return f"had {n * k} {item}, gave {k}, left {n * k - k} {item}"


MAKERS = {
    "math": math_line,
    "code": code_line,
    "logic": logic_line,
    "language": language_line,
    "solving": solving_line,
}


def held_out(line: str) -> bool:
    """One sentence in five is kept for testing only, chosen by a stable hash, so a held-out
    sentence can never appear in training, even in skills with few distinct sentences."""
    return int(hashlib.sha256(line.encode()).hexdigest(), 16) % 5 == 0


def lines(skill: str, count: int, seed: int, holdout: bool | None = None) -> list[str]:
    """count sentences of one skill; holdout=True/False keeps only test/training sentences."""
    r, out = Rng(seed), []
    for _ in range(count * 1000):
        line = MAKERS[skill](r)
        if holdout is None or held_out(line) == holdout:
            out.append(line)
            if len(out) == count:
                return out
    raise RuntimeError(f"{skill}: not enough distinct sentences for this split")


def build(out: Path, per_skill: int = 1200, holdout: int = 200) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    mixed: list[str] = []
    counts = {}
    for n, skill in enumerate(SKILLS):
        train = lines(skill, per_skill, 1000 + n, holdout=False)
        test = lines(skill, holdout, 9000 + n, holdout=True)
        (out / f"{skill}_train.txt").write_text(
            "\n".join(train) + "\n", encoding="utf-8"
        )
        (out / f"{skill}_holdout.txt").write_text(
            "\n".join(test) + "\n", encoding="utf-8"
        )
        counts[skill] = {"train": len(train), "holdout": len(test)}
        mixed.extend(train)
    r = Rng(77)
    for i in range(len(mixed) - 1, 0, -1):  # a fixed shuffle so the skills interleave
        j = r.below(i + 1)
        mixed[i], mixed[j] = mixed[j], mixed[i]
    (out / "train.txt").write_text("\n".join(mixed) + "\n", encoding="utf-8")
    return counts


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: synthetic.py OUT_DIR")
    print(build(Path(sys.argv[1])))
