#!/usr/bin/env python3
"""Test the tester. A stand-in compiler (NOT Blood) plays out each outcome, so we
know the runner calls a pass a pass and a failure a failure."""

import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
STUB = r"""#!/usr/bin/env python3
import sys, re, pathlib
a = sys.argv
src = pathlib.Path(a[2]).read_text()
d = dict(re.findall(r"^// STUB_(\w+): (.*)$", src, re.M))
if "--emit=hashes" in a: print("square", d["HASH"])
if "LOG" in d: print(d["LOG"], file=sys.stderr)
if d.get("BUILD") == "fail": sys.exit(1)
o = pathlib.Path(a[a.index("-o") + 1])
o.write_text("#!/bin/sh\n" + d.get("RUN", "true").replace(";;", "\n") + "\n"); o.chmod(0o755)
"""
W, M, N = "works", "missing", "no claim"
CASES = [  # says, header lines, stub lines, expected verdict
    (W, "WANT: 3", "RUN: echo 3", "TRUE"),
    (W, "WANT: 3", "RUN: echo 4", "NOT TRUE"),
    (W, "WANT: 3", "RUN: echo 3;;exit 1", "NOT TRUE"),
    (W, "WANT: 3", "RUN: echo 3;;echo extra", "NOT TRUE"),
    (W, "WANT: 3", "BUILD: fail", "NOT TRUE"),
    (W, "WANT_REJECT: undeclared", "BUILD: fail|LOG: undeclared effect", "TRUE"),
    (W, "WANT_REJECT: undeclared", "RUN: true", "NOT TRUE"),
    (W, "WANT_REJECT: undeclared", "BUILD: fail|LOG: syntax error", "CHECK TEST"),
    (W, "WANT_STOP: stale", "RUN: echo stale >&2;;exit 1", "TRUE"),
    (W, "WANT_STOP: stale", "RUN: echo 21", "NOT TRUE"),
    (W, "WANT_STOP: .", "RUN: echo x;;kill -SEGV $$", "NOT TRUE"),
    (W, "WANT_STOP: stale", "RUN: echo other >&2;;exit 1", "CHECK TEST"),
    (
        M,
        "GAP: undefined reference|WANT: 2",
        "BUILD: fail|LOG: undefined reference",
        "HONEST GAP",
    ),
    (
        M,
        "GAP: undefined reference|WANT: 2",
        "BUILD: fail|LOG: syntax error",
        "CHECK TEST",
    ),
    (M, "GAP: undefined reference|WANT: 2", "RUN: echo 2", "BETTER THAN SAID"),
    (M, "GAP: accepted|WANT_REJECT: effect", "RUN: true", "HONEST GAP"),
    (N, "WANT: 5", "RUN: echo 5", "CAN DO"),
    (N, "WANT: 5", "BUILD: fail", "CAN'T DO"),
    (W, "WITH: b.blood|WANT_SAME_HASH: square", "HASH: aaaaaaaaaaaa1111", "TRUE"),
    (W, "WITH: c.blood|WANT_SAME_HASH: square", "HASH: aaaaaaaaaaaa1111", "NOT TRUE"),
]
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t)
    (t / "bootstrap").mkdir()
    seed = t / "bootstrap/seed"
    seed.write_text(STUB)
    seed.chmod(0o755)
    sup = t / "tests/x/support"
    sup.mkdir(parents=True)
    (sup / "b.blood").write_text("// STUB_HASH: aaaaaaaaaaaa1111\n")
    (sup / "c.blood").write_text("// STUB_HASH: bbbbbbbbbbbb2222\n")
    for i, (says, head, stub, _) in enumerate(CASES):
        (t / f"tests/x/c{i:02}.blood").write_text(
            "\n".join(
                [f"// SAYS: {says}", "// CLAIM: case"]
                + ["// " + x for x in head.split("|")]
                + ["", *("// STUB_" + x for x in stub.split("|"))]
            )
            + "\n"
        )
    p = subprocess.run(
        [
            sys.executable,
            HERE / "run_tests.py",
            "--blood-repo",
            t,
            "--tests",
            t / "tests",
            "--out",
            t / "out",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if p.returncode != 1:
        sys.exit(f"runner exit {p.returncode}\n{p.stdout}{p.stderr}")
    got = [
        r["verdict"] for r in json.loads((t / "out/results.json").read_text())["tests"]
    ]
if len(got) != len(CASES):
    # zip() would quietly drop the missing ones, so check the count first.
    sys.exit(f"runner returned {len(got)} results for {len(CASES)} cases")
bad = [(i, c, g) for i, (c, g) in enumerate(zip(CASES, got)) if c[3] != g]
for i, c, g in bad:
    print(f"case {i} {c[:3]}: wanted {c[3]}, got {g}")
print(f"{len(CASES) - len(bad)} of {len(CASES)} runner checks passed")
sys.exit(bool(bad))
