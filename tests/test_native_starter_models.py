"""Checks for the native starter models (starter_models/). Fast: the small `conf` size only.

The cross-language checks run for every toolchain installed on the machine. Where one is
missing, the test instead checks that the judge reports that language as not run.
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SM = ROOT / "starter_models"
sys.path.insert(0, str(SM / "python"))
import numpy as np  # required: requirements-buddy-learning.txt
import starter


def run_py(*args: str) -> dict:
    out = subprocess.run(
        [sys.executable, str(SM / "python/starter.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    d = tmp_path_factory.mktemp("sm")
    subprocess.run(
        [sys.executable, str(SM / "curriculum/synthetic.py"), str(d)],
        check=True,
        capture_output=True,
    )
    run_py("bpe-train", f"text={d / 'train.txt'}", "vocab=300", f"out={d / 'conf.bpe'}")
    for f in ("train", "math_holdout", "language_train", "code_holdout"):
        run_py(
            "encode",
            f"bpe={d / 'conf.bpe'}",
            f"text={d / f'{f}.txt'}",
            f"out={d / f'{f}.tok'}",
        )
    return d


def test_full_size_is_apr_022():
    decision = json.loads(
        (ROOT / "config/model-architecture-decision.json").read_text()
    )
    approved = next(
        a for a in decision["alternatives"] if a["status"] == "APPROVED_AS_APR_022"
    )["architecture"]
    full = starter.PRESETS["full"]
    for key, spec_key in (
        ("vocab", "vocab_size"),
        ("dim", "hidden_size"),
        ("layers", "layers"),
        ("heads", "attention_heads"),
        ("ffn", "intermediate_size"),
    ):
        assert full[key] == approved[spec_key]
    assert starter.param_count(full) == 54_342_144
    assert sum(int(np.prod(s)) for _, s in starter.layout(full)) == 54_342_144


def test_backward_pass_matches_finite_differences():
    res = starter.cmd_gradcheck({})
    assert res["worst_relative_error"] < 1e-5


def test_gradient_check_rejects_a_slightly_wrong_gradient(monkeypatch):
    real = starter.sequence_grad

    def off_by_a_tenth_of_a_percent(p, g, ids, scale):
        out = real(p, g, ids, scale)
        if g is not None:
            g.flat *= 1.001
        return out

    monkeypatch.setattr(starter, "sequence_grad", off_by_a_tenth_of_a_percent)
    with pytest.raises(starter.Fail, match="gradient check failed"):
        starter.cmd_gradcheck({})


def test_training_changes_weights_and_lowers_holdout_loss(data, tmp_path):
    res = run_py(
        "train",
        "preset=conf",
        f"data={data / 'train.tok'}",
        f"eval={data / 'math_holdout.tok'}",
        "steps=20",
        f"out={tmp_path / 'a.safetensors'}",
    )
    assert res["params"] == 27168
    assert res["weight_delta_l2"] > 0
    assert res["eval_after"] < res["eval_before"]
    again = run_py(
        "train",
        "preset=conf",
        f"data={data / 'train.tok'}",
        f"eval={data / 'math_holdout.tok'}",
        "steps=20",
        f"out={tmp_path / 'b.safetensors'}",
    )
    assert again["eval_after"] == res["eval_after"], "training must be deterministic"


def test_checkpoint_is_standard_safetensors_and_corruption_is_refused(data, tmp_path):
    ck = tmp_path / "a.safetensors"
    run_py(
        "train",
        "preset=conf",
        f"data={data / 'train.tok'}",
        f"eval={data / 'math_holdout.tok'}",
        "steps=2",
        f"out={ck}",
    )
    raw = ck.read_bytes()
    (hl,) = struct.unpack("<Q", raw[:8])
    header = json.loads(raw[8 : 8 + hl])
    assert header["__metadata__"]["format"] == "dreamco.starter.v1"
    assert header["layers.1.wd"]["shape"] == [48, 32]
    bad = tmp_path / "bad.safetensors"
    bad.write_bytes(raw[:-4])  # one weight short
    with pytest.raises(starter.Fail):
        starter.load_ckpt(bad)
    nan = bytearray(raw)
    nan[-4:] = struct.pack("<f", float("nan"))
    bad.write_bytes(bytes(nan))
    with pytest.raises(starter.Fail):
        starter.load_ckpt(bad)


def test_continual_learning_only_saves_updates_that_keep_old_skills(data, tmp_path):
    base = tmp_path / "base.safetensors"
    run_py(
        "train",
        "preset=conf",
        f"data={data / 'train.tok'}",
        f"eval={data / 'math_holdout.tok'}",
        "steps=40",
        f"out={base}",
    )
    for lr, steps in (("0.001", "10"), ("0.05", "80")):
        out = tmp_path / f"new-{lr}.safetensors"
        r = run_py(
            "continual",
            f"ckpt={base}",
            f"data={data / 'language_train.tok'}",
            f"guards={data / 'math_holdout.tok'},{data / 'code_holdout.tok'}",
            f"steps={steps}",
            f"lr={lr}",
            f"out={out}",
        )
        rule = r["new_after"] < r["new_before"] and all(
            a <= b + 0.02 for a, b in zip(r["guards_after"], r["guards_before"])
        )
        assert r["accepted"] == rule
        assert out.exists() == r["accepted"]
        if r["accepted"]:
            meta = starter.load_ckpt(out)[1]
            assert meta["parent"] == starter.sha256(base)


BUILDS = {
    "c": (
        ["cc", "-O2", "-std=c11", "-o", "{bin}", str(SM / "c/starter.c"), "-lm"],
        "cc",
    ),
    "cpp": (
        [
            "c++",
            "-O2",
            "-std=c++17",
            "-pthread",
            "-o",
            "{bin}",
            str(SM / "cpp/starter.cpp"),
        ],
        "c++",
    ),
    "go": (["go", "build", "-o", "{bin}", "."], "go"),
}


TOOL = {"c": "cc", "cpp": "c++", "go": "go", "rust": "cargo", "javascript": "node"}


def judge_reports_missing_tool(lang, tmp_path):
    """Without the toolchain, the judge must say so, never count the language as passed."""
    sys.path.insert(0, str(SM))
    import judge

    entry = judge.Lang(lang, tmp_path)
    assert entry.build() is False
    assert entry.note == "tools not installed"


@pytest.mark.parametrize("lang", ["c", "cpp", "go", "rust", "javascript"])
def test_native_engine_matches_python_and_reads_its_checkpoints(lang, data, tmp_path):
    if not shutil.which(TOOL[lang]):
        judge_reports_missing_tool(lang, tmp_path)
        return
    if lang == "javascript":
        cmd = ["node", str(SM / "javascript/starter.mjs")]
    elif lang == "rust":
        subprocess.run(
            [
                "cargo",
                "build",
                "--release",
                "--offline",
                "--quiet",
                "--manifest-path",
                str(SM / "rust/Cargo.toml"),
                "--target-dir",
                str(tmp_path / "t"),
            ],
            check=True,
        )
        cmd = [str(tmp_path / "t/release/starter")]
    else:
        build, _tool = BUILDS[lang]
        binary = tmp_path / f"{lang}_starter"
        subprocess.run(
            [x.replace("{bin}", str(binary)) for x in build], check=True, cwd=SM / lang
        )
        cmd = [str(binary)]

    def native(*args):
        out = subprocess.run(
            cmd + list(args), capture_output=True, text=True, check=False
        )
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)

    tok = native(
        "bpe-train",
        f"text={data / 'train.txt'}",
        "vocab=300",
        f"out={tmp_path / 'x.bpe'}",
    )
    ref = json.loads(
        subprocess.run(
            [
                sys.executable,
                str(SM / "python/starter.py"),
                "bpe-train",
                f"text={data / 'train.txt'}",
                "vocab=300",
                f"out={tmp_path / 'p.bpe'}",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert tok["sha256"] == ref["sha256"]
    args = (
        "preset=conf",
        f"data={data / 'train.tok'}",
        f"eval={data / 'math_holdout.tok'}",
        "steps=20",
    )
    mine = native("train", *args, f"out={tmp_path / 'n.safetensors'}")
    theirs = run_py("train", *args, f"out={tmp_path / 'p.safetensors'}")
    assert abs(mine["eval_after"] - theirs["eval_after"]) < 1e-3
    py_reads_native = run_py(
        "eval",
        f"ckpt={tmp_path / 'n.safetensors'}",
        f"data={data / 'math_holdout.tok'}",
    )
    native_reads_py = native(
        "eval",
        f"ckpt={tmp_path / 'p.safetensors'}",
        f"data={data / 'math_holdout.tok'}",
    )
    assert abs(py_reads_native["loss"] - mine["eval_after"]) < 1e-4
    assert abs(native_reads_py["loss"] - theirs["eval_after"]) < 1e-4
    bad = tmp_path / "bad.safetensors"
    bad.write_bytes((tmp_path / "p.safetensors").read_bytes()[:-8])
    refused = subprocess.run(
        cmd + ["eval", f"ckpt={bad}", f"data={data / 'math_holdout.tok'}"],
        capture_output=True,
        check=False,
    )
    assert refused.returncode != 0, "a cut-short checkpoint must be refused"
