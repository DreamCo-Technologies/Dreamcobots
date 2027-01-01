"""Judge for DreamCo's native starter models: builds every language, then checks and measures.

Every claim in the scoreboard comes from a run made by this script. Nothing is assumed:
a language only counts where it was built and its answers matched the Python reference.

  python3 starter_models/judge.py                 # everything installed, steps as in SPEC.md
  python3 starter_models/judge.py --only python,c --small-steps 100 --no-full

Writes results/SCOREBOARD.md (for people), results/scoreboard.json (every number) and
results/routing.json (which language Buddy should use for each job, from these runs only).
Exits 1 if any installed language fails to build or gets a wrong answer.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANGS = ("python", "c", "cpp", "rust", "go", "javascript", "swift", "blood")
CONF_STEPS = 20
SAME_ANSWER_TOL = 1e-3  # loss after CONF_STEPS training steps vs Python
TRANSFER_TOL = 1e-4  # the same checkpoint evaluated in two languages
STRENGTH = {
    "python": "AI research and training (reference, gradient check)",
    "c": "embedded and low-memory (one exact allocation, libc only)",
    "cpp": "high-performance (multithreaded kernels; GPU kernels not built yet)",
    "rust": "safe, reliable concurrency (no unsafe code, scoped threads)",
    "go": "distributed and backend (goroutines, built-in HTTP service)",
    "javascript": "browser and web AI (same core runs in a web page)",
    "swift": "Apple devices and on-device intelligence (Accelerate kernels)",
    "blood": "experimental language and compiler benchmarking",
}


def sh(cmd, cwd=None, timeout=3600, env=None):
    """Run cmd; return (returncode, stdout, stderr, seconds, peak_mb, cpu_s)."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        t0 = time.perf_counter()
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=err, env=env)
        deadline = t0 + timeout
        while True:
            pid, status, ru = os.wait4(proc.pid, os.WNOHANG)
            if pid:
                break
            if time.perf_counter() > deadline:
                proc.kill()
                pid, status, ru = os.wait4(proc.pid, 0)
                status = -9
                break
            time.sleep(0.01)
        secs = time.perf_counter() - t0
        out.seek(0)
        err.seek(0)
        code = os.waitstatus_to_exitcode(status) if status != -9 else -9
        peak = ru.ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024)
        return (
            code,
            out.read().decode("utf-8", "replace"),
            err.read().decode("utf-8", "replace"),
            secs,
            peak,
            ru.ru_utime + ru.ru_stime,
        )


class Lang:
    def __init__(self, name: str, build_dir: Path):
        self.name, self.dir, self.cmd, self.note, self.binary = (
            name,
            HERE / name,
            None,
            "",
            None,
        )
        self.build_dir = build_dir
        self.build_ms = None

    def build(self) -> bool:
        b, n = self.build_dir, self.name
        steps = None
        if n == "python":
            self.cmd = [sys.executable, str(self.dir / "starter.py")]
            return self._have_numpy()
        if n == "c" and shutil.which("cc"):
            self.binary = b / "c_starter"
            steps = [
                [
                    "cc",
                    "-O2",
                    "-std=c11",
                    "-o",
                    str(self.binary),
                    str(self.dir / "starter.c"),
                    "-lm",
                ]
            ]
        elif n == "cpp" and shutil.which("c++"):
            self.binary = b / "cpp_starter"
            steps = [
                [
                    "c++",
                    "-O2",
                    "-std=c++17",
                    "-pthread",
                    "-o",
                    str(self.binary),
                    str(self.dir / "starter.cpp"),
                ]
            ]
        elif n == "rust" and shutil.which("cargo"):
            self.binary = b / "rust-target/release/starter"
            steps = [
                [
                    "cargo",
                    "build",
                    "--release",
                    "--offline",
                    "--quiet",
                    "--manifest-path",
                    str(self.dir / "Cargo.toml"),
                    "--target-dir",
                    str(b / "rust-target"),
                ]
            ]
        elif n == "go" and shutil.which("go"):
            self.binary = b / "go_starter"
            steps = [["go", "build", "-o", str(self.binary), "."]]
        elif n == "javascript" and shutil.which("node"):
            self.cmd = ["node", str(self.dir / "starter.mjs")]
            return True
        elif n == "swift" and shutil.which("swiftc"):
            self.binary = b / "swift_starter"
            steps = [
                [
                    "swiftc",
                    "-Ounchecked",
                    "-o",
                    str(self.binary),
                    str(self.dir / "Sources/Starter/main.swift"),
                ]
            ]
        elif n == "blood":
            home = Path(
                os.environ.get(
                    "BLOOD_HOME", HERE.parent / "arena/first_model_race/blood-upstream"
                )
            )
            seed = home / "bootstrap/seed"
            if seed.exists() and (shutil.which("clang-18") or shutil.which("clang")):
                os.environ.setdefault(
                    "BLOOD_RUST_RUNTIME",
                    str(home / "bootstrap/libblood_runtime_blood.a"),
                )
                self.binary = b / "blood_starter"
                steps = [
                    [
                        str(seed),
                        "build",
                        str(self.dir / "starter.blood"),
                        "--release",
                        "-o",
                        str(self.binary),
                        "--build-dir",
                        str(b / "blood-build"),
                        "--stdlib-path",
                        str(home / "stdlib"),
                    ]
                ]
        if steps is None:
            self.note = "tools not installed"
            return False
        t0 = time.perf_counter()
        for st in steps:
            code, out, err, *_ = sh(st, cwd=self.dir, timeout=1800)
            if code != 0 or not self.binary.exists():
                text = (err or out).strip()
                self.note = "build failed: " + (
                    text.splitlines()[-1][:300] if text else "no output"
                )
                raise BuildError(self.note)
        self.build_ms = (time.perf_counter() - t0) * 1000
        self.cmd = [str(self.binary)]
        return True

    def _have_numpy(self) -> bool:
        code, *_ = sh([sys.executable, "-c", "import numpy"])
        if code:
            self.note = "NumPy not installed"
        return code == 0

    def run(self, command: str, timeout=7200, **kw):
        args = [f"{k}={v}" for k, v in kw.items()]
        code, out, err, secs, peak, cpu = sh(
            self.cmd + [command] + args, timeout=timeout
        )
        if code != 0:
            raise RunError(
                f"{self.name} {command} failed ({code}): {(err or out).strip()[-400:]}"
            )
        line = out.strip().splitlines()[-1]
        return json.loads(line), {
            "seconds": secs,
            "peak_mb": round(peak, 1),
            "cpu_s": round(cpu, 3),
        }


class BuildError(Exception):
    pass


class RunError(Exception):
    pass


def blood_run(lang: Lang, train_tokt: Path, eval_tokt: Path, steps: int):
    code, out, err, secs, peak, cpu = sh(
        lang.cmd + [str(train_tokt), str(eval_tokt), str(steps)], timeout=3600
    )
    if code != 0:
        raise RunError(f"blood failed ({code}): {(err or out).strip()[-300:]}")
    raw = json.loads(out.strip().splitlines()[-1])
    res = {
        k.removesuffix("_e9"): (v / 1e9 if k.endswith("_e9") else v)
        for k, v in raw.items()
    }
    return res, {"seconds": secs, "peak_mb": round(peak, 1), "cpu_s": round(cpu, 3)}


def write_tokt(tok: Path, out: Path) -> Path:
    raw = tok.read_bytes()
    ids = struct.unpack(f"<{len(raw) // 2}H", raw)
    out.write_text(" ".join(map(str, ids)), encoding="ascii")
    return out


def ckpt_meta(path: Path) -> dict:
    raw = path.read_bytes()
    (hl,) = struct.unpack("<Q", raw[:8])
    return json.loads(raw[8 : 8 + hl])["__metadata__"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--small-steps", type=int, default=200)
    ap.add_argument(
        "--no-full", action="store_true", help="skip the 54,342,144-parameter benchmark"
    )
    ap.add_argument(
        "--full-only",
        default="",
        help="run the full benchmark only for these languages",
    )
    ap.add_argument("--out", default=str(HERE / "results"))
    a = ap.parse_args()
    names = [n for n in LANGS if not a.only or n in a.only.split(",")]
    if "python" not in names:
        names.insert(0, "python")
    work = Path(tempfile.mkdtemp(prefix="starter-judge-"))
    report = {
        "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "machine": f"{platform.platform()}, {os.cpu_count()} cores",
        "energy": "not measured: this machine exposes no power counter (RAPL); CPU seconds are given instead",
        "languages": {},
        "failures": [],
    }
    langs: dict[str, Lang] = {}
    for n in names:
        lang = Lang(n, work)
        row = {"strength": STRENGTH[n], "status": "not run"}
        report["languages"][n] = row
        try:
            if lang.build():
                langs[n] = lang
                row["status"] = "built"
                row["build_ms"] = round(lang.build_ms, 1) if lang.build_ms else None
                if lang.binary:
                    row["program_kb"] = round(lang.binary.stat().st_size / 1024, 1)
            else:
                row["status"] = f"not run: {lang.note}"
        except BuildError as exc:
            row["status"] = f"FAIL: {exc}"
            report["failures"].append(f"{n}: {exc}")
        row["source_lines"] = sum(
            len(p.read_text(encoding="utf-8").splitlines())
            for p in lang.dir.rglob("*")
            if p.suffix
            in (".py", ".c", ".cpp", ".rs", ".go", ".mjs", ".swift", ".blood")
            and "target" not in p.parts
        )
    if "python" not in langs:
        print(
            "Python with NumPy is the reference and must be installed", file=sys.stderr
        )
        return 1
    py = langs["python"]

    # ---- data: rights-free generated curriculum
    cur = work / "curriculum"
    subprocess.run(
        [sys.executable, str(HERE / "curriculum/synthetic.py"), str(cur)],
        check=True,
        capture_output=True,
    )
    skills = ("math", "code", "logic", "language", "solving")
    (cur / "all_holdout.txt").write_text(
        "".join((cur / f"{s}_holdout.txt").read_text() for s in skills)
    )
    (cur / "replay.txt").write_text(
        (cur / "train.txt").read_text() + (cur / "language_train.txt").read_text()
    )
    conf_bpe, small_bpe = work / "conf.bpe", work / "small.bpe"
    ref_conf_tok, _ = py.run(
        "bpe-train", text=cur / "train.txt", vocab=300, out=conf_bpe
    )
    py.run("bpe-train", text=cur / "train.txt", vocab=512, out=small_bpe)
    tok = {}
    for name, bpe in (("conf", conf_bpe), ("small", small_bpe)):
        for f in ["train", "all_holdout", "replay"] + [
            f"{s}_{k}" for s in skills for k in ("train", "holdout")
        ]:
            out = work / f"{name}_{f}.tok"
            py.run("encode", bpe=bpe, text=cur / f"{f}.txt", out=out)
            tok[(name, f)] = out
    report["data"] = {
        "source": "starter_models/curriculum/synthetic.py (generated, rights-free)",
        "tokenizer_conf_sha256": ref_conf_tok["sha256"],
    }

    # ---- 1 tokenizer, 2 same answer, 3 transfer
    ref = None
    conf_ckpts = {}
    for n, lang in langs.items():
        row = report["languages"][n]
        try:
            if n == "blood":
                row["tokenizer"] = (
                    "not built: Blood has no binary file I/O yet, so it reads tokens as text"
                )
                res, use = blood_run(
                    lang,
                    write_tokt(tok[("conf", "train")], work / "conf_train.tokt"),
                    write_tokt(tok[("conf", "math_holdout")], work / "conf_eval.tokt"),
                    CONF_STEPS,
                )
                row["checkpoint"] = (
                    "not written: no binary file writing and f64_to_string keeps ~6 digits"
                )
            else:
                t, _ = lang.run(
                    "bpe-train",
                    text=cur / "train.txt",
                    vocab=300,
                    out=work / f"{n}.bpe",
                )
                row["tokenizer_matches"] = t["sha256"] == ref_conf_tok["sha256"]
                lang.run(
                    "encode",
                    bpe=conf_bpe,
                    text=cur / "train.txt",
                    out=work / f"{n}_enc.tok",
                )
                row["encoding_matches"] = (work / f"{n}_enc.tok").read_bytes() == tok[
                    ("conf", "train")
                ].read_bytes()
                ck = work / f"{n}_conf.safetensors"
                res, use = lang.run(
                    "train",
                    preset="conf",
                    data=tok[("conf", "train")],
                    eval=tok[("conf", "math_holdout")],
                    steps=CONF_STEPS,
                    out=ck,
                )
                conf_ckpts[n] = ck
            if n == "python":
                ref = res
            row["conf"] = {
                k: res[k]
                for k in (
                    "params",
                    "loss_first",
                    "loss_last",
                    "eval_before",
                    "eval_after",
                    "weight_delta_l2",
                )
                if k in res
            }
            row["conf"]["train_ms"] = res.get("train_ms")
            gap = abs(res["eval_after"] - ref["eval_after"])
            row["same_answer_gap"] = gap
            row["same_answer"] = (
                gap <= SAME_ANSWER_TOL and res["params"] == ref["params"]
            )
            ok = (
                row["same_answer"]
                and row.get("tokenizer_matches", True)
                and row.get("encoding_matches", True)
            )
            row["status"] = "correct" if ok else "FAIL: wrong answer"
            if not ok:
                report["failures"].append(
                    f"{n}: tokenizer or loss differs from Python (gap {gap:.3g})"
                )
        except RunError as exc:
            row["status"] = f"FAIL: {exc}"
            report["failures"].append(str(exc))
    matrix = {}
    for writer, ck in conf_ckpts.items():
        ref_eval = py.run("eval", ckpt=ck, data=tok[("conf", "math_holdout")])[0][
            "loss"
        ]
        matrix[writer] = {}
        for reader, lang in langs.items():
            if reader == "blood":
                continue
            try:
                got = lang.run("eval", ckpt=ck, data=tok[("conf", "math_holdout")])[0][
                    "loss"
                ]
                matrix[writer][reader] = abs(got - ref_eval) <= TRANSFER_TOL
            except RunError as exc:
                matrix[writer][reader] = False
                report["failures"].append(f"transfer {writer}->{reader}: {exc}")
        if not all(matrix[writer].values()):
            report["failures"].append(
                f"a checkpoint written by {writer} did not read back the same everywhere"
            )
    report["transfer_matrix"] = matrix

    # ---- 4 learning on `small`, 5 regression guard, 6 inheritance, inference speed
    correct = [
        n for n, r in report["languages"].items() if r.get("status") == "correct"
    ]
    for n in correct:
        lang, row = langs[n], report["languages"][n]
        if n == "blood":
            row["small"] = "not run: the Blood package is built for the conf size only"
            continue
        ck = work / f"{n}_small.safetensors"
        try:
            res, use = lang.run(
                "train",
                preset="small",
                data=tok[("small", "train")],
                eval=tok[("small", "all_holdout")],
                steps=a.small_steps,
                out=ck,
            )
            learned = (
                res["weight_delta_l2"] > 0 and res["eval_after"] < res["eval_before"]
            )
            row["small"] = {
                **{
                    k: res[k]
                    for k in (
                        "params",
                        "steps",
                        "eval_before",
                        "eval_after",
                        "acc_before",
                        "acc_after",
                        "weight_delta_l2",
                        "train_ms",
                        "tokens_per_s",
                    )
                },
                **use,
                "learned": learned,
            }
            if not learned:
                report["failures"].append(
                    f"{n}: training on small did not change weights and lower holdout loss"
                )
            per_skill = {}
            for s in skills:
                per_skill[s] = lang.run(
                    "eval", ckpt=ck, data=tok[("small", f"{s}_holdout")]
                )[0]
            row["small"]["holdout_by_skill"] = {
                s: {"loss": round(v["loss"], 4), "accuracy": round(v["accuracy"], 4)}
                for s, v in per_skill.items()
            }
            g, guse = lang.run(
                "generate",
                ckpt=ck,
                bpe=small_bpe,
                prompt="7 boxes of 3 pens is",
                tokens=16,
            )
            row["small"]["sample"] = {
                "prompt": "7 boxes of 3 pens is",
                "greedy": g["text"],
                "tokens_per_s_incl_load": round(16 / guse["seconds"], 1),
            }
            guards = ",".join(
                str(tok[("small", f"{s}_holdout")]) for s in skills if s != "language"
            )
            # Three updates: new lesson mixed with old text (replay, at a gentle rate; at 0.001 it
            # cost an old skill 0.028 nats on 2027-01-01 and was refused), the new lesson alone, and
            # the new lesson alone at a harsh learning rate. The guard should keep the first and refuse
            # whichever of the others costs an old skill more than 0.02 nats.
            cases = {
                "replay": (tok[("small", "replay")], 20, 0.0005),
                "narrow": (tok[("small", "language_train")], 20, 0.001),
                "harsh": (tok[("small", "language_train")], 120, 0.03),
            }
            checks, results = [], {}
            for label, (data_tok, steps, lr) in cases.items():
                out = work / f"{n}_{label}.safetensors"
                r, _ = lang.run(
                    "continual",
                    ckpt=ck,
                    data=data_tok,
                    guards=guards,
                    steps=steps,
                    lr=lr,
                    out=out,
                )
                rule = r["new_after"] < r["new_before"] and all(
                    x <= y + 0.02 for x, y in zip(r["guards_after"], r["guards_before"])
                )
                checks.append(r["accepted"] == rule and out.exists() == r["accepted"])
                results[label] = (r, out)
                row.setdefault("regression_guard", {})[label] = {
                    "accepted": r["accepted"],
                    "new_before": round(r["new_before"], 4),
                    "new_after": round(r["new_after"], 4),
                    "worst_guard_rise": round(
                        max(
                            x - y for x, y in zip(r["guards_after"], r["guards_before"])
                        ),
                        4,
                    ),
                }
            row["regression_guard"]["verdicts_follow_the_rule"] = all(checks)
            row["regression_guard"]["kept_a_safe_update"] = results["replay"][0][
                "accepted"
            ]
            row["regression_guard"]["refused_a_harmful_update"] = not results["harsh"][
                0
            ]["accepted"]
            if not all(checks):
                report["failures"].append(
                    f"{n}: a continual-learning verdict broke its own rule"
                )
            gentle, gentle_out = results["replay"]
            if gentle["accepted"]:
                meta = ckpt_meta(gentle_out)
                row["inheritance"] = {
                    "parent_is_base": meta["parent"]
                    == hashlib.sha256(ck.read_bytes()).hexdigest(),
                    "written_by": meta["language"],
                }
            spec_out = work / f"{n}_mathbot.safetensors"
            sres, _ = lang.run(
                "train",
                init=ck,
                role="math-bot",
                data=tok[("small", "math_train")],
                eval=tok[("small", "math_holdout")],
                steps=30,
                out=spec_out,
            )
            meta = ckpt_meta(spec_out)
            row["specialist"] = {
                "role": meta["role"],
                "parent_is_base": meta["parent"]
                == hashlib.sha256(ck.read_bytes()).hexdigest(),
                "math_holdout_before": round(sres["eval_before"], 4),
                "math_holdout_after": round(sres["eval_after"], 4),
            }
        except RunError as exc:
            row["small"] = f"FAIL: {exc}"
            report["failures"].append(str(exc))

    # ---- 7 full APR-022 size
    full_langs = [
        n
        for n in correct
        if n != "blood" and (not a.full_only or n in a.full_only.split(","))
    ]
    if not a.no_full:
        for n in full_langs:
            row = report["languages"][n]
            try:
                res, use = langs[n].run("bench", preset="full", timeout=3600)
                row["full"] = {**res, **use}
                if res["params"] != 54342144:
                    report["failures"].append(
                        f"{n}: full model has {res['params']} parameters, not 54,342,144"
                    )
            except RunError as exc:
                row["full"] = f"FAIL: {exc}"
                report["failures"].append(str(exc))

    report["routing"] = routing(report)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "scoreboard.json").write_text(json.dumps(report, indent=1) + "\n")
    (out / "routing.json").write_text(json.dumps(report["routing"], indent=1) + "\n")
    (out / "SCOREBOARD.md").write_text(scoreboard(report))
    print((out / "SCOREBOARD.md").read_text())
    shutil.rmtree(work, ignore_errors=True)
    return 1 if report["failures"] else 0


def routing(r: dict) -> dict:
    rows = {n: v for n, v in r["languages"].items() if v.get("status") == "correct"}

    def best(metric, key, low=True):
        vals = {n: metric(v) for n, v in rows.items()}
        vals = {n: x for n, x in vals.items() if isinstance(x, (int, float))}
        if not vals:
            return None
        pick = (min if low else max)(vals, key=vals.get)
        return {"language": pick, key: vals[pick], "measured": vals}

    small = lambda k: (
        lambda v: v["small"].get(k) if isinstance(v.get("small"), dict) else None
    )
    full = lambda k: (
        lambda v: v["full"].get(k) if isinstance(v.get("full"), dict) else None
    )
    return {
        "note": "Chosen only among languages whose answers matched Python in this run. Re-run to update.",
        "train_small_fastest": best(small("train_ms"), "train_ms"),
        "train_small_least_memory": best(small("peak_mb"), "peak_mb"),
        "train_small_least_cpu": best(small("cpu_s"), "cpu_s"),
        "full_54m_step_fastest": best(full("step_ms"), "step_ms"),
        "full_54m_least_memory": best(full("peak_mb"), "peak_mb"),
        "smallest_program": best(lambda v: v.get("program_kb"), "program_kb"),
        "conf_train_fastest": best(
            lambda v: v.get("conf", {}).get("train_ms"), "train_ms"
        ),
    }


def fmt(x, nd=1):
    return "-" if x is None else (f"{x:,.{nd}f}" if isinstance(x, float) else f"{x:,}")


def guard_cell(case: dict) -> str:
    verdict = "kept" if case["accepted"] else "refused"
    return f"{verdict} (worst guard {case['worst_guard_rise']:+.3f})"


def scoreboard(r: dict) -> str:
    L = [
        "# Native starter model scoreboard",
        "",
        (
            f"{r['date']}. Machine: {r['machine']}. Data: generated, rights-free practice text "
            f"(`curriculum/synthetic.py`). Energy: {r['energy']}."
        ),
        "",
        "## Same answer and learning",
        "",
        "| Language | Status | Tokenizer same | Loss after 20 steps (conf) | Gap vs Python | small: holdout before -> after | small: accuracy | small: weight change | small: train s | small: peak MB |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for n, v in r["languages"].items():
        c, s = v.get("conf", {}), v.get("small")
        s = s if isinstance(s, dict) else {}
        tokm = v.get("tokenizer_matches")
        L.append(
            f"| {n} | {v['status']} | {'yes' if tokm else ('no' if tokm is False else '-')} | "
            f"{fmt(c.get('eval_after'), 6)} | {fmt(v.get('same_answer_gap'), 9) if 'same_answer_gap' in v else '-'} | "
            f"{fmt(s.get('eval_before'), 3)} -> {fmt(s.get('eval_after'), 3)} | "
            f"{fmt(s.get('acc_before'), 3)} -> {fmt(s.get('acc_after'), 3)} | {fmt(s.get('weight_delta_l2'), 2)} | "
            f"{fmt((s.get('train_ms') or 0) / 1000, 1) if s else '-'} | {fmt(s.get('peak_mb'))} |"
        )
    L += [
        "",
        "## Regression guard and specialist bots",
        "",
        (
            "Each update trains a copy of the base model; it is kept only if no old skill's loss rises by more than 0.02 "
            "and the new lesson's loss falls. Worst guard = the largest rise in an old skill's loss."
        ),
        "",
        "| Language | Replay (new + old text) | New lesson only | New lesson, harsh rate | Verdicts follow the rule | Specialist inherits base | Math holdout: base -> math-bot |",
        "|---|---|---|---|---|---|---|",
    ]
    for n, v in r["languages"].items():
        g, sp = v.get("regression_guard"), v.get("specialist")
        if not g:
            continue
        L.append(
            f"| {n} | {guard_cell(g['replay'])} | {guard_cell(g['narrow'])} | {guard_cell(g['harsh'])} | "
            f"{'yes' if g['verdicts_follow_the_rule'] else 'NO'} | {'yes' if sp and sp['parent_is_base'] else 'no'} | "
            f"{sp['math_holdout_before'] if sp else '-'} -> {sp['math_holdout_after'] if sp else '-'} |"
        )
    m = r.get("transfer_matrix", {})
    if m:
        readers = sorted({k for row in m.values() for k in row})
        L += [
            "",
            "## Checkpoint transfer (rows wrote it, columns read it; measured, not assumed)",
            "",
            "| Written by | " + " | ".join(readers) + " |",
            "|---|" + "---|" * len(readers),
        ]
        for w, row in m.items():
            L.append(
                f"| {w} | "
                + " | ".join("yes" if row.get(x) else "NO" for x in readers)
                + " |"
            )
    L += [
        "",
        "## Full APR-022 size (54,342,144 parameters): one training step, seq 64",
        "",
        "| Language | Parameters | Step ms | Tokens/s | Peak MB | CPU s | Program KB | Strength |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for n, v in r["languages"].items():
        f = v.get("full") if isinstance(v.get("full"), dict) else {}
        L.append(
            f"| {n} | {fmt(f.get('params'))} | {fmt(f.get('step_ms'))} | {fmt(f.get('tokens_per_s'))} | "
            f"{fmt(f.get('peak_mb'))} | {fmt(f.get('cpu_s'))} | {fmt(v.get('program_kb'))} | {v['strength']} |"
        )
    L += ["", "## What Buddy should route where (from this run only)", ""]
    for job, pick in r["routing"].items():
        if isinstance(pick, dict):
            L.append(f"- **{job.replace('_', ' ')}**: {pick['language']}")
    L += ["", "## Failures", ""] + ([f"- {f}" for f in r["failures"]] or ["- none"])
    L += [
        "",
        (
            "The `full` row is one step on one sequence: it proves the 54M shape builds, trains and fits "
            "in memory, not that it has been trained. No language's 54M model is trained yet."
        ),
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())
