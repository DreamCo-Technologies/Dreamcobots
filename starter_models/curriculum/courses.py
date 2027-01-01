"""Give every native starter model the bootcamp and the specialist courses, through the rights check.

All eight language packages read the same files this writes, so each one trains on the same
lessons. Nothing is read unless the owner has approved it in data/training/source_registry.json;
this uses the one rights check every training path shares (tools/starter_model/rights.py) and
fails closed: while the approval is pending it writes nothing and says why.

  python3 courses.py base OUT_DIR           # the whole bootcamp: base.txt + base_holdout.txt
  python3 courses.py course ID OUT_DIR      # one bot's course: <ID>.txt + <ID>_holdout.txt
  python3 courses.py list                   # the 121 courses in config/bot-training-courses.json

A specialist bot then inherits the base checkpoint and learns its course, with the base
holdout as a guard so the new skill can't silently cost an old one:

  starter continual ckpt=base.safetensors data=<ID>.tok guards=base_holdout.tok steps=... out=<ID>.safetensors
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/starter_model"))
import build_corpus
import rights

COURSES = ROOT / "config/bot-training-courses.json"


def courses() -> list[dict]:
    return json.loads(COURSES.read_text(encoding="utf-8"))["courses"]


def base(out: Path) -> dict:
    rights.approval()  # raises RightsError while the owner's approval is pending
    info = build_corpus.build(1_500_000, out)
    made = {
        "train": out / "starter-v1-train.txt",
        "holdout": out / "starter-v1-holdout.txt",
    }
    made["train"].replace(out / "base.txt")
    made["holdout"].replace(out / "base_holdout.txt")
    return {
        "wrote": [str(out / "base.txt"), str(out / "base_holdout.txt")],
        "corpus": info,
    }


def course(cid: str, out: Path) -> dict:
    match = next((c for c in courses() if c["id"] == cid), None)
    if match is None:
        raise SystemExit(f"no course {cid!r}; run `courses.py list`")
    sources = [s for s in match.get("sources", []) if (ROOT / s).is_file()]
    if not sources:
        raise SystemExit(f"course {cid} lists no source files that exist")
    rights.require_in_scope(sources)  # every file must be inside the approval
    train, hold = [], []
    for rel in sources:
        text = build_corpus.file_text(ROOT / rel)
        if build_corpus.SECRET.search(text):
            continue
        for n, para in enumerate(p for p in text.split("\n\n") if p.strip()):
            key = int(hashlib.sha256(f"{rel}#{n}".encode()).hexdigest(), 16)
            (hold if key % build_corpus.HOLDOUT_EVERY == 0 else train).append(para)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{cid}.txt").write_text("\n\n".join(train) + "\n", encoding="utf-8")
    (out / f"{cid}_holdout.txt").write_text("\n\n".join(hold) + "\n", encoding="utf-8")
    return {
        "course": cid,
        "sources": sources,
        "train_paragraphs": len(train),
        "holdout_paragraphs": len(hold),
    }


def main(argv: list[str]) -> int:
    try:
        if argv[:1] == ["list"]:
            for c in courses():
                print(f"{c['id']}\t{c['name']}\t{c.get('kind', '')}")
            return 0
        if len(argv) == 2 and argv[0] == "base":
            print(json.dumps(base(Path(argv[1]))))
            return 0
        if len(argv) == 3 and argv[0] == "course":
            print(json.dumps(course(argv[1], Path(argv[2]))))
            return 0
    except rights.RightsError as exc:
        print(f"blocked by the rights check: {exc}", file=sys.stderr)
        return 3
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
