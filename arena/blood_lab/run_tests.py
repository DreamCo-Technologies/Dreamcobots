#!/usr/bin/env python3
"""Test what the Blood language says it can do, and what it can do for AI.

  python3 run_tests.py --blood-repo PATH_TO_BLOOD [--bench] [--only TEXT]

Writes results/results.json (for Buddy) and results/REPORT.md (for people).
Exit code: 0 = every claim held, 1 = a claim was false or a test needs checking,
2 = could not start.
"""

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CRASH = {-11, -7, -4, 139, 135, 132}  # segfault, bus error, illegal instruction


def header(path):
    h = {"WANT": [], "WITH": []}
    for line in path.read_text().splitlines():
        m = re.match(r"// ([A-Z_]+): ?(.*)$", line)
        if not m:
            break
        k, v = m.group(1), m.group(2).strip()
        h[k].append(v) if k in ("WANT", "WITH") else h.__setitem__(k, v)
    if "SAYS" not in h or "CLAIM" not in h:
        raise SystemExit(f"{path.name}: needs SAYS and CLAIM lines")
    return h


class Blood:
    def __init__(self, a):
        repo = pathlib.Path(a.blood_repo).resolve()
        self.repo = repo
        self.bin = (
            pathlib.Path(a.compiler).resolve()
            if a.compiler
            else repo / "bootstrap/seed"
        )
        self.runtime = repo / "bootstrap/libblood_runtime_blood.a"
        self.stdlib = repo / "stdlib"
        if not os.access(self.bin, os.X_OK):
            print(f"Blood compiler not found at {self.bin}", file=sys.stderr)
            sys.exit(2)

    def call(self, args, cwd, timeout):
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(cwd),
            "BLOOD_RUST_RUNTIME": str(self.runtime),
            "BLOOD_CACHE": str(cwd / "cache"),
        }
        for k in ("LLC", "CLANG"):
            if k in os.environ:
                env[k] = os.environ[k]
        try:
            p = subprocess.run(
                [str(x) for x in args],
                cwd=cwd,
                env=env,
                timeout=timeout,
                capture_output=True,
                text=True,
                errors="replace",
                stdin=subprocess.DEVNULL,
                check=False,
            )
            return p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            return None, "", "timed out"

    def build(self, src, cwd, *flags):
        out = cwd / (src.stem + ".bin")
        rc, so, se = self.call(
            [
                self.bin,
                "build",
                src,
                "--build-dir",
                cwd / "b",
                "-o",
                out,
                "--stdlib-path",
                self.stdlib,
                "--no-parallel",
                *flags,
            ],
            cwd,
            180,
        )
        return rc, so + se, out


def hashes(text, name):
    """Hash printed on the line that names this function."""
    for line in text.splitlines():
        if re.search(rf"\b{re.escape(name)}\b", line):
            m = re.search(r"\b[0-9a-f]{12,64}\b", line)
            if m:
                return m.group(0)
    return None  # no hash printed for this name


def attempt(blood, path, h, cwd):
    """Returns (did it do what we want, what happened, detail)."""
    src = shutil.copy(path, cwd / path.name)
    src = pathlib.Path(src)
    for w in h["WITH"]:
        shutil.copy(path.parent / "support" / w, cwd / w)

    if "WANT_SAME_HASH" in h:
        got = []
        for f in (src, cwd / h["WITH"][0]):
            rc, log, _ = blood.build(f, cwd, "--emit=hashes")
            got.append(hashes(log, h["WANT_SAME_HASH"]))
            if got[-1] is None:
                return None, "could not read a hash", log[-600:]
        same = got[0] == got[1]
        return same, "hash stayed the same" if same else "hash changed", " / ".join(got)

    rc, log, out = blood.build(src, cwd)
    if rc is None:
        return None, "compiler timed out", ""
    if "WANT_REJECT" in h:
        if rc == 0:
            return False, "accepted", "the compiler accepted it"
        if re.search(h["WANT_REJECT"], log):
            return True, "rejected", log[-600:]
        return None, "rejected for a different reason", log[-600:]
    if rc != 0 or not out.exists():
        return False, "build failed", log[-600:]

    rc, so, se = blood.call([out], cwd, 60)
    if rc is None:
        return False, "program timed out", ""
    if rc in CRASH:
        return False, "crashed", f"exit {rc} {se[-300:]}"
    if "WANT_STOP" in h:
        if rc == 0:
            return False, "kept running", so[-300:]
        if re.search(h["WANT_STOP"], so + se):
            return True, "stopped safely", (so + se)[-300:]
        return None, "stopped for a different reason", (so + se)[-300:]
    if rc != 0:
        return False, "stopped", f"exit {rc} {(so + se)[-300:]}"
    got = so.split("\n")[:-1] if so.endswith("\n") else so.split("\n")
    if [g.strip() for g in got] == h["WANT"]:
        return True, "right answer", ""
    return False, "wrong output", f"wanted {h['WANT']}, got {got[:20]}"


def verdict(says, ok, what, detail, gap):
    if ok is None:
        return "CHECK TEST"
    if says == "works":
        return "TRUE" if ok else "NOT TRUE"
    if says == "missing":
        if ok:
            return "BETTER THAN SAID"
        return "HONEST GAP" if re.search(gap, f"{what}\n{detail}") else "CHECK TEST"
    return "CAN DO" if ok else "CAN'T DO"


def bench(blood, runs=5):
    rows = {}
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        src = pathlib.Path(shutil.copy(HERE / "bench/matmul.blood", t / "matmul.blood"))
        rc, log, out = blood.build(src, t, "--release")
        cmds = {"Python": [sys.executable, HERE / "bench/matmul.py"]}
        if rc == 0 and out.exists():
            cmds["Blood"] = [out]
        else:
            rows["Blood"] = {"error": log[-300:]}
        cc = shutil.which("clang") or shutil.which("cc")
        if cc:
            rc, _, e = blood.call(
                [cc, "-O2", HERE / "bench/matmul.c", "-o", t / "c"], t, 60
            )
            if rc == 0:
                cmds["C"] = [t / "c"]
            else:
                rows["C"] = {"error": e[-300:]}
        sums = {}
        for lang, cmd in cmds.items():
            ns = []
            for _ in range(runs):
                rc, so, se = blood.call(cmd, t, 120)
                lines = so.split()
                if rc != 0 or len(lines) != 2:
                    rows[lang] = {"error": f"exit {rc} {se[-200:]}"}
                    break
                sums[lang] = lines[0]
                ns.append(int(lines[1]))
            else:
                rows[lang] = {
                    "ms": round(statistics.median(ns) / 1e6, 3),
                    "answer": lines[0],
                }
        if len(set(sums.values())) > 1:
            return {"error": "languages disagree on the answer", "answers": sums}
    return rows


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def report(res):
    rows, c = res["tests"], res["counts"]
    L = [
        "# Blood: what it says and what it does",
        "",
        f"Tested {res['date']}. Blood commit `{res['blood_commit']}`.",
        "",
        ", ".join(f"**{n}** {k.lower()}" for k, n in c.items()),
        "",
    ]
    for area, title in (
        ("ai", "Can it do AI work?"),
        ("language", "Language claims"),
        ("gaps", "Gaps Blood admits to"),
    ):
        part = [r for r in rows if r["area"] == area]
        if part:
            L += [
                f"## {title}",
                "",
                "| Verdict | Claim | What happened |",
                "|---|---|---|",
            ]
            L += [f"| {r['verdict']} | {r['claim']} | {r['what']} |" for r in part]
            L.append("")
    if res.get("bench"):
        L += [
            "## Speed: multiply two 160 x 160 tables",
            "",
            "| Language | Milliseconds |",
            "|---|---|",
        ]
        b = res["bench"]
        L += [
            f"| {k} | {v.get('ms', 'failed')} |"
            for k, v in b.items()
            if isinstance(v, dict)
        ]
        if "error" in b:
            L.append(f"\nNot valid: {b['error']}")
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blood-repo", required=True)
    ap.add_argument("--compiler")
    ap.add_argument("--tests", default=HERE / "tests")
    ap.add_argument("--out", default=HERE / "results")
    ap.add_argument("--only", default="")
    ap.add_argument("--bench", action="store_true")
    a = ap.parse_args()
    blood = Blood(a)
    files = [
        f for f in sorted(pathlib.Path(a.tests).glob("*/*.blood")) if a.only in f.name
    ]
    if not files:
        print("no tests matched", file=sys.stderr)
        sys.exit(2)
    rows, counts = [], {}
    for f in files:
        h = header(f)
        with tempfile.TemporaryDirectory() as t:
            ok, what, detail = attempt(blood, f, h, pathlib.Path(t))
        v = verdict(h["SAYS"], ok, what, detail, h.get("GAP", "(?!)"))
        counts[v] = counts.get(v, 0) + 1
        rows.append(
            {
                "id": f.stem,
                "area": f.parent.name,
                "says": h["SAYS"],
                "claim": h["CLAIM"],
                "source": h.get("SOURCE", ""),
                "verdict": v,
                "what": what,
                "detail": detail,
                "test_sha256": sha(f),
            }
        )
        print(f"{v:<17} {f.stem:<36} {what}")
    git = subprocess.run(
        ["git", "-C", str(blood.repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    res = {
        "date": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "blood_commit": git or "unknown",
        "compiler_sha256": sha(blood.bin),
        "counts": counts,
        "tests": rows,
    }
    if a.bench:
        res["bench"] = bench(blood)
        print("speed:", json.dumps(res["bench"]))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=2) + "\n")
    (out / "REPORT.md").write_text(report(res))
    print(counts)
    sys.exit(1 if counts.get("NOT TRUE") or counts.get("CHECK TEST") else 0)


if __name__ == "__main__":
    main()
