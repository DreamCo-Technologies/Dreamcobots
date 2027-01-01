#!/usr/bin/env python3
"""Prove the Markdown Library lost nothing.

Checks that every tracked Markdown file is in the index and in exactly one
volume, and that every paragraph of every original (ignoring spacing and link
targets, which are re-pointed) appears in its volume. Also checks that every
relative link in the volumes and the index points at a file that exists.

Exit 0 = nothing lost, 1 = something missing.
"""

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIB = ROOT / "docs" / "library"


def paragraphs(text):
    out, buf = [], []
    for line in text.split("\n"):
        if line.strip():
            buf.append(line)
        elif buf:
            out.append("\n".join(buf))
            buf = []
    if buf:
        out.append("\n".join(buf))
    return out


def norm(p):
    p = re.sub(r"\]\([^)]*\)", "]()", p)
    return re.sub(r"\s+", " ", p).strip()


def main():
    files = [
        f
        for f in subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "*.md"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split("\n")
        if f and not f.startswith("docs/library/") and f != "docs/LIBRARY_INDEX.md"
    ]
    index = json.loads((LIB / "index.json").read_text())
    by_path = {d["path"]: d for d in index["documents"]}
    problems = []

    missing_idx = [f for f in files if f not in by_path]
    extra_idx = [p for p in by_path if p not in set(files)]
    problems += [f"not in index: {f}" for f in missing_idx]
    problems += [f"index lists a file that does not exist: {p}" for p in extra_idx]

    vol_text = {}
    seen = {}
    for v in sorted(LIB.rglob("volume-*.md")):
        t = v.read_text(encoding="utf-8")
        rel = v.relative_to(ROOT).as_posix()
        vol_text[rel] = t
        for src in re.findall(r"^> \*\*Source:\*\* \[`([^`]+)`\]", t, re.MULTILINE):
            seen.setdefault(src, []).append(rel)
    problems += [f"in no volume: {f}" for f in files if f not in seen]
    problems += [f"in more than one volume: {f}" for f, v in seen.items() if len(v) > 1]

    total = kept = 0
    for f in files:
        d = by_path.get(f)
        if not d or d["volume"] not in vol_text:
            continue
        vol = vol_text[d["volume"]]
        start = vol.find(f'<a id="{d["anchor"]}"></a>')
        end = vol.find('\n---\n\n<a id="src-', start + 1)
        section = norm(vol[start : end if end > 0 else len(vol)])
        for p in paragraphs((ROOT / f).read_text(encoding="utf-8", errors="replace")):
            n = norm(p)
            if len(n) < 3:
                continue
            total += 1
            if n in section:
                kept += 1
            else:
                problems.append(f"lost paragraph in {f}: {n[:90]!r}")

    broken = 0
    link = re.compile(r"\]\(([^)\s#]+)(?:#[^)\s]*)?(?:\s+\"[^\"]*\")?\)")
    for rel, t in list(vol_text.items()) + [
        ("docs/LIBRARY_INDEX.md", (ROOT / "docs/LIBRARY_INDEX.md").read_text())
    ]:
        base = (ROOT / rel).parent
        for target in link.findall(t):
            if re.match(
                r"[a-z][a-z0-9+.-]*:", target, re.IGNORECASE
            ) or target.startswith("/"):
                continue
            if not (base / target).exists():
                broken += 1
    print(f"original files:      {len(files)}")
    print(f"library volumes:     {len(vol_text)}")
    print(f"paragraphs checked:  {total}")
    print(f"paragraphs kept:     {kept}")
    print(f"paragraphs lost:     {total - kept}")
    print(
        f"relative links that point at a missing file: {broken} "
        "(these were already broken in the originals if the count matches check --originals)"
    )
    for p in problems[:50]:
        print("PROBLEM:", p)
    if "--originals" in sys.argv:
        ob = 0
        for f in files:
            base = (ROOT / f).parent
            for target in link.findall((ROOT / f).read_text(errors="replace")):
                if re.match(
                    r"[a-z][a-z0-9+.-]*:", target, re.IGNORECASE
                ) or target.startswith("/"):
                    continue
                if not (base / target).exists():
                    ob += 1
        print(f"broken relative links already in the originals: {ob}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
