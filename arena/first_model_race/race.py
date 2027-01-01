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
import signal
import statistics
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data/corpus.symbols"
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


RUN_TIMEOUT_S = 600
PROBE_TIMEOUT_S = 60
MEMWRAP_SRC = HERE / "tools/memwrap.c"


def build_memwrap(tmp):
    """Build the tiny memory wrapper. Without a C compiler, memory is measured
    straight from the judge and the scoreboard says so."""
    cc = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not cc:
        return None
    exe = pathlib.Path(tmp) / "memwrap"
    p = subprocess.run(
        [cc, "-O2", "-o", str(exe), str(MEMWRAP_SRC)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return exe if p.returncode == 0 and exe.exists() else None


def _stop(p):
    """Stop a contender and everything it started, then reap it."""
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def peak_mb(cmd, timeout=RUN_TIMEOUT_S, memwrap=None):
    """Run a command with a hard deadline.

    Returns (exit code, stdout, stderr, peak memory in MB, CPU ms, timed_out).
    The exit code is None when the run timed out."""
    with tempfile.TemporaryDirectory() as tmp:
        report = pathlib.Path(tmp) / "usage.txt"
        full = [str(memwrap), str(report), *cmd] if memwrap else list(cmd)
        with (
            tempfile.TemporaryFile("w+") as fo,
            tempfile.TemporaryFile("w+") as fe,
        ):
            try:
                p = subprocess.Popen(
                    full, stdout=fo, stderr=fe, text=True, start_new_session=True
                )
            except OSError as exc:
                return 127, "", str(exc), 0, 0, False
            deadline = time.monotonic() + timeout
            usage = None
            while True:
                pid, status, usage = os.wait4(p.pid, os.WNOHANG)
                if pid:
                    p.returncode = os.waitstatus_to_exitcode(status)
                    break
                if time.monotonic() > deadline:
                    _stop(p)
                    fo.seek(0)
                    fe.seek(0)
                    return None, fo.read(), fe.read(), 0, 0, True
                time.sleep(0.005)
            fo.seek(0)
            fe.seek(0)
            out, err = fo.read(), fe.read()
        rc = p.returncode
        if memwrap:
            try:
                kb, cpu_ms = (int(x) for x in report.read_text().split())
            except (OSError, ValueError):
                kb, cpu_ms = 0, 0
        else:
            kb = usage.ru_maxrss / (1024 if sys.platform == "darwin" else 1)
            cpu_ms = (usage.ru_utime + usage.ru_stime) * 1000
    return rc, out, err, round(kb / 1024, 1), cpu_ms, False


def refresh_text():
    """Blood reads a text copy of the corpus. Rebuild it whenever it differs
    from the binary corpus, so every language trains on the same data."""
    want = bytes(64 + b for b in DATA.read_bytes())
    if not TEXT.exists() or TEXT.read_bytes() != want:
        TEXT.write_bytes(want)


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
    refresh_text()
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        memwrap = build_memwrap(tmp)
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
            rc, so, se, _, _, _ = peak_mb(
                fmt(
                    run,
                    src=src,
                    out=out,
                    data=HERE / "data/missing.bin",
                    text=HERE / "data/missing.txt",
                ),
                PROBE_TIMEOUT_S,
            )
            # A clean error exit counts; a crash by signal (128+) or a hang does not.
            row["bad_input_handled"] = rc is not None and 0 < rc < 128
            times, mems, cpus, walls, losses = [], [], [], [], []
            runs = min(a.runs, MAX_RUNS.get(name, a.runs))
            row["runs"] = runs
            for _ in range(runs):
                w0 = time.perf_counter()
                rc, so, se, mb, cpu, timed_out = peak_mb(
                    fmt(run, src=src, out=out, data=DATA), RUN_TIMEOUT_S, memwrap
                )
                walls.append((time.perf_counter() - w0) * 1000)
                if timed_out:
                    row.update(
                        status="timed out", detail=f"no result in {RUN_TIMEOUT_S} s"
                    )
                    break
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
                losses.append(loss)
                times.append(r["train_ms"])
                mems.append(mb)
                cpus.append(cpu)
            else:
                row.update(
                    status="ran",
                    holdout_loss=losses[-1],
                    holdout_loss_all=losses,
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
                    # One run can't show repeatability: leave it unmeasured.
                    same_answer_every_run=(
                        len(set(losses)) == 1 if len(losses) >= 2 else None
                    ),
                    memory_method=(
                        "memwrap" if memwrap else "direct (includes judge start-up)"
                    ),
                )
            print(
                f"{name:<11} {row.get('status')}  loss={row.get('holdout_loss')}  ms={row.get('train_ms_median')}  mb={row.get('peak_mb')}"
            )

    ref = rows[REFERENCE].get("holdout_loss")
    for row in rows.values():
        if row.get("status") == "ran":
            # Every run must match the reference, not just the last one.
            ok = ref is not None and all(
                abs(loss - ref) < 5e-7 for loss in row["holdout_loss_all"]
            )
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

            def yn(v):
                return "not measured (1 run)" if v is None else ("yes" if v else "NO")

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
    # A missing toolchain is a skip. Anything else that didn't run cleanly fails.
    failed = [
        r["language"]
        for r in rows.values()
        if r.get("status") not in ("ran", "not run: toolchain missing")
    ]
    if failed:
        print("failed: " + ", ".join(failed), file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
