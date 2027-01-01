#!/usr/bin/env python3
"""Judge for the First-Model Race. Builds each language's model, runs it, checks the math
matches, and writes a scoreboard plus a routing file Buddy can use to pick a language per job.

  python3 race.py [--runs 5] [--only rust,c]

Writes results/scoreboard.json, results/SCOREBOARD.md and results/buddy_routing.json.
Exit code: 0 = every contender that ran was correct, 1 = a wrong answer, 2 = nothing ran.
"""

import argparse
import datetime
import json
import os
import pathlib
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data/corpus.bin"
TEXT = (
    HERE / "data/corpus.txt"
)  # same symbols as letters (code 64 + s), for languages whose strings can't hold byte 0
# Blood has no installer: point BLOOD_HOME at a checkout of github.com/jkindrix/blood.
BLOOD_HOME = pathlib.Path(os.environ.get("BLOOD_HOME", HERE / "blood-upstream"))
BLOOD_SEED = BLOOD_HOME / "bootstrap/seed"
REFERENCE = "python"
# Blood takes minutes per run today, so it runs once to keep the daily race in its time limit.
MAX_RUNS = {"blood": 1}

# name: (needed tool, model file, build command or None, run command). {src} {out} {data}
CONTENDERS = {
    "python": ("python3", "python/model.py", None, ["python3", "{src}", "{data}"]),
    "c": (
        "gcc",
        "c/model.c",
        ["gcc", "-O3", "-march=native", "-ffast-math", "-o", "{out}", "{src}", "-lm"],
        ["{out}", "{data}"],
    ),
    "cpp": (
        "g++",
        "cpp/model.cpp",
        [
            "g++",
            "-std=c++20",
            "-O3",
            "-march=native",
            "-ffast-math",
            "-o",
            "{out}",
            "{src}",
        ],
        ["{out}", "{data}"],
    ),
    "rust": (
        "rustc",
        "rust/model.rs",
        [
            "rustc",
            "-C",
            "opt-level=3",
            "-C",
            "target-cpu=native",
            "-o",
            "{out}",
            "{src}",
        ],
        ["{out}", "{data}"],
    ),
    "go": (
        "go",
        "go/model.go",
        ["go", "build", "-o", "{out}", "{src}"],
        ["{out}", "{data}"],
    ),
    "javascript": ("node", "javascript/model.mjs", None, ["node", "{src}", "{data}"]),
    "swift": (
        "swiftc",
        "swift/model.swift",
        ["swiftc", "-Ounchecked", "-o", "{out}", "{src}"],
        ["{out}", "{data}"],
    ),
    "blood": (
        str(BLOOD_SEED),
        "blood/model.blood",
        [
            str(BLOOD_SEED),
            "build",
            "{src}",
            "--release",
            "-o",
            "{out}",
            "--build-dir",
            "{out}-build",
            "--stdlib-path",
            str(BLOOD_HOME / "stdlib"),
        ],
        ["{out}", "{text}"],
    ),
}


def fmt(cmd, **kw):
    kw.setdefault("text", TEXT)
    return [str(c).format(**kw) for c in cmd]


def peak_mb(cmd, timeout=None):
    """Run a command; return (exit code, stdout, stderr, peak memory in MB)."""
    with tempfile.TemporaryFile("w+") as fo, tempfile.TemporaryFile("w+") as fe:
        p = subprocess.Popen(cmd, stdout=fo, stderr=fe, text=True)
        try:
            _, status, usage = os.wait4(p.pid, 0)
        except ChildProcessError:
            return None, "", "", 0, 0
        fo.seek(0)
        fe.seek(0)
        out, err = fo.read(), fe.read()
    rc = os.waitstatus_to_exitcode(status)
    kb = usage.ru_maxrss / (1024 if sys.platform == "darwin" else 1)
    cpu_ms = (usage.ru_utime + usage.ru_stime) * 1000
    return rc, out, err, round(kb / 1024, 1), cpu_ms


def lines_of_code(path):
    n = 0
    for line in path.read_text().splitlines():
        s = line.strip()
        if s and not s.startswith(("//", "#", "/*", "*", '"""')):
            n += 1
    return n


def version(tool):
    if tool == str(BLOOD_SEED):
        meta = BLOOD_HOME / "bootstrap/seed.meta"
        return "blood seed " + (
            meta.read_text().split()[0] if meta.exists() else "unknown"
        )
    try:
        p = subprocess.run(
            [tool, "--version"], capture_output=True, text=True, timeout=30, check=False
        )
        return (p.stdout or p.stderr).splitlines()[0].strip()
    except (OSError, subprocess.SubprocessError, IndexError):
        return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=HERE / "results")
    a = ap.parse_args()
    names = [n for n in CONTENDERS if not a.only or n in a.only.split(",")]
    if REFERENCE not in names:
        names.insert(0, REFERENCE)

    os.environ.setdefault(
        "BLOOD_RUST_RUNTIME", str(BLOOD_HOME / "bootstrap/libblood_runtime_blood.a")
    )
    if not TEXT.exists():
        TEXT.write_bytes(bytes(64 + b for b in DATA.read_bytes()))
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            tool, rel, build, run = CONTENDERS[name]
            src = HERE / "contenders" / rel
            row = {
                "language": name,
                "model_file": f"contenders/{rel}",
                "lines_of_code": lines_of_code(src),
            }
            rows[name] = row
            if not (shutil.which(tool) or os.access(tool, os.X_OK)):
                row["status"] = "not run: toolchain missing"
                print(f"{name:<11} skipped ({tool} not installed)")
                continue
            row["toolchain"] = version(tool)
            out = pathlib.Path(tmp) / name
            if build:
                b0 = time.perf_counter()
                p = subprocess.run(
                    fmt(build, src=src, out=out, data=DATA),
                    capture_output=True,
                    text=True,
                    timeout=600,
                    check=False,
                )
                row["build_ms"] = round((time.perf_counter() - b0) * 1000)
                row["compiler_warnings"] = (p.stdout + p.stderr).count("warning")
                if p.returncode == 0 and out.exists():
                    row["program_kb"] = round(out.stat().st_size / 1024)
                if p.returncode != 0:
                    row.update(
                        status="build failed", detail=(p.stdout + p.stderr)[-800:]
                    )
                    print(f"{name:<11} build failed")
                    continue
            # Safety: a missing data file must give a clean error, not a crash or a hang.
            rc, so, se, _, _ = peak_mb(
                fmt(
                    run,
                    src=src,
                    out=out,
                    data=HERE / "data/missing.bin",
                    text=HERE / "data/missing.txt",
                )
            )
            row["bad_input_handled"] = rc not in (0, None) and rc > 0
            times, mems, cpus, walls, losses, loss = [], [], [], [], set(), None
            runs = min(a.runs, MAX_RUNS.get(name, a.runs))
            row["runs"] = runs
            for _ in range(runs):
                w0 = time.perf_counter()
                rc, so, se, mb, cpu = peak_mb(
                    fmt(run, src=src, out=out, data=DATA), 600
                )
                walls.append((time.perf_counter() - w0) * 1000)
                if rc != 0:
                    row.update(status="crashed", detail=f"exit {rc} {se[-500:]}")
                    break
                try:
                    r = json.loads(so.strip().splitlines()[-1])
                except (ValueError, IndexError):
                    row.update(status="bad output", detail=so[-500:])
                    break
                # Blood can't print 9 decimal places yet, so it reports billionths.
                loss = (
                    r["holdout_loss"]
                    if "holdout_loss" in r
                    else r["holdout_loss_e9"] / 1e9
                )
                losses.add(loss)
                times.append(r["train_ms"])
                mems.append(mb)
                cpus.append(cpu)
            else:
                row.update(
                    status="ran",
                    holdout_loss=loss,
                    train_ms_median=round(statistics.median(times), 1),
                    train_ms_all=times,
                    peak_mb=max(mems),
                    cpu_ms_median=round(statistics.median(cpus)),
                    startup_and_load_ms=round(
                        statistics.median(walls) - statistics.median(times), 1
                    ),
                    run_to_run_spread_pct=round(
                        (max(times) - min(times)) / statistics.median(times) * 100, 1
                    ),
                    same_answer_every_run=len(losses) == 1,
                )
            print(
                f"{name:<11} {row.get('status')}  loss={row.get('holdout_loss')}  ms={row.get('train_ms_median')}  mb={row.get('peak_mb')}"
            )

    ref = rows[REFERENCE].get("holdout_loss")
    for row in rows.values():
        if row.get("status") == "ran":
            ok = ref is not None and abs(row["holdout_loss"] - ref) < 5e-7
            row["correct"] = ok
            if not ok:
                row["status"] = "wrong answer"
    good = [r for r in rows.values() if r.get("status") == "ran"]
    if not good:
        print("nothing ran", file=sys.stderr)
        sys.exit(2)

    def rank(key):
        return sorted(good, key=lambda r: r[key])

    fastest = rank("train_ms_median")[0]
    for r in good:
        r["speed_vs_fastest"] = round(
            r["train_ms_median"] / fastest["train_ms_median"], 2
        )
    board = {
        "race": "first-model, same-recipe division",
        "date": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "machine": {
            "os": platform.platform(),
            "cpu": platform.processor() or platform.machine(),
            "cores": os.cpu_count(),
        },
        "runs_per_language": a.runs,
        "reference_loss": ref,
        "contenders": list(rows.values()),
        "leaders": {
            "speed": fastest["language"],
            "memory": rank("peak_mb")[0]["language"],
            "shortest_code": rank("lines_of_code")[0]["language"],
            "fastest_start": rank("startup_and_load_ms")[0]["language"],
        },
    }
    # Buddy keeps every language and routes each kind of job to the current leader for
    # what that job needs. One race is one data point: Buddy should trust a leader only
    # after it wins the same category across many dated runs.
    routing = {
        "note": "Routing from one same-recipe race. Nothing is removed; every language stays available.",
        "job_needs": {
            "fastest_training_loop": fastest["language"],
            "lowest_memory_device": board["leaders"]["memory"],
            "quickest_to_write_and_change": board["leaders"]["shortest_code"],
            "short_jobs_where_start_up_matters": board["leaders"]["fastest_start"],
        },
        "ranked": {
            k: [r["language"] for r in rank(m)]
            for k, m in (
                ("speed", "train_ms_median"),
                ("memory", "peak_mb"),
                ("code_size", "lines_of_code"),
            )
        },
        "not_yet_measured": [
            r["language"] for r in rows.values() if r.get("status") != "ran"
        ],
    }
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "scoreboard.json").write_text(json.dumps(board, indent=2) + "\n")
    (out / "buddy_routing.json").write_text(json.dumps(routing, indent=2) + "\n")
    md = [
        "# First-Model Race scoreboard",
        "",
        f"Same model, same data, same starting weights. {a.runs} runs each, median time. {board['date']}.",
        f"Machine: {board['machine']['os']}, {board['machine']['cores']} cores.",
        "",
        "| Language | Correct | Train (ms) | vs fastest | Memory (MB) | Start-up (ms) | Build (ms) | Program (KB) | Lines | Same every run | Bad input safe |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(rows.values(), key=lambda r: r.get("train_ms_median", 1e18)):
        if r.get("status") == "ran":
            yn = lambda v: "yes" if v else "NO"
            md.append(
                f"| {r['language']} | yes | {r['train_ms_median']} | {r['speed_vs_fastest']}x | {r['peak_mb']} | "
                f"{r['startup_and_load_ms']} | {r.get('build_ms', '-')} | {r.get('program_kb', '-')} | {r['lines_of_code']} | "
                f"{yn(r['same_answer_every_run'])} | {yn(r['bad_input_handled'])} |"
            )
        else:
            md.append(
                f"| {r['language']} | {r.get('status')} | | | | {r['lines_of_code']} |"
            )
    md += [
        "",
        (
            "Every correct model reached the same test loss "
            f"({ref}), so the math is identical and the race is only about speed, memory and code."
        ),
    ]
    (out / "SCOREBOARD.md").write_text("\n".join(md) + "\n")
    sys.exit(1 if any(r.get("status") == "wrong answer" for r in rows.values()) else 0)


if __name__ == "__main__":
    main()
