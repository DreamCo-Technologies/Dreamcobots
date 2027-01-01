"""DREAM-AI-401 lab: distill the starter model into a smaller student and measure it.

M3 (logit distillation): the teacher is the starter model's best checkpoint. Two students of
the same smaller shape start from the same seed and get the same steps and batches; one
learns from the next token only, the other from the course's distillation loss (T²-scaled
KL to the teacher's probabilities plus hard-target cross entropy).

M4 (holdout): all three are scored in bits per byte on the starter's held-out text, which no
model trained on. The report says which student won. It never awards mastery or promotes
weights; that stays with the owner's review.

Training needs the owner's approval in data/training/source_registry.json, checked by
rights.py, and --confirm-authorized-training.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import rights  # noqa: E402
import importlib.util  # noqa: E402

# Loaded by path: tools/starter_model/courses.py would hide the top-level courses/ folder.
_spec = importlib.util.spec_from_file_location("dream_ai_401_engine", ROOT / "courses/dream_ai_401/distill_engine.py")
_engine = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _engine  # dataclasses look their module up here
_spec.loader.exec_module(_engine)
DreamCoDistillationStudio = _engine.DreamCoDistillationStudio
from train_tester import TinyLM, fast_encode, windows  # noqa: E402

STARTER = ROOT / "artifacts/starter_model"
CORPUS = ROOT / "data/buddy-authorized-corpora"
OUT = ROOT / "artifacts/distill_lab"


def run(steps: int, minutes: float, dim: int, hidden: int, temperature: float, alpha: float) -> dict:
    manifest = json.loads((CORPUS / "starter-v1-manifest.json").read_text())
    rights.require_training_manifest(manifest)
    starter = json.loads((STARTER / "report.json").read_text())
    tokenizer = json.loads((STARTER / "tokenizer.json").read_text())
    method = starter["ranking"][0]
    merges, vocab = tokenizer["merges"], tokenizer["vocab_size"]

    train_bytes = (CORPUS / "starter-v1-train.txt").read_bytes()
    held_bytes = (CORPUS / "starter-v1-holdout.txt").read_bytes()
    tr, te = fast_encode(train_bytes, merges), fast_encode(held_bytes, merges)
    Xtr, Ytr = windows(tr, 6)
    Xte, Yte = windows(te, 6)
    bpt = len(held_bytes) / len(te)
    sample = np.random.default_rng(7).integers(0, len(Yte), min(20000, len(Yte)))

    def bpb(model: TinyLM) -> float:
        return model.loss(Xte[sample], Yte[sample]) / math.log(2) / bpt

    teacher = TinyLM(vocab)
    teacher.load(STARTER / f"{method}.npz")
    plain = TinyLM(vocab, dim=dim, hidden=hidden, seed=11)
    distilled = TinyLM(vocab, dim=dim, hidden=hidden, seed=11)
    studio = DreamCoDistillationStudio(temperature=temperature, alpha_soft=alpha)

    rng = np.random.default_rng(401)
    t0, done = time.time(), 0
    for _ in range(steps):
        if minutes and time.time() - t0 > minutes * 60:
            break
        idx = rng.integers(0, len(Ytr), 256)
        X, Y = Xtr[idx], Ytr[idx]
        plain.step(X, Y, "next_token", 1e-3)
        teacher_logits = teacher.forward(X)[2]
        distilled.step_with(
            X, lambda z: studio.compute_distillation_loss_numpy(z, teacher_logits, Y)[1], 1e-3
        )
        done += 1

    scores = {"teacher": bpb(teacher), "student_next_token": bpb(plain), "student_distilled": bpb(distilled)}
    OUT.mkdir(parents=True, exist_ok=True)
    winner = min(("student_next_token", "student_distilled"), key=scores.get)
    distilled.save(OUT / "student_distilled.npz", {"course": "dream-ai-401", "teacher_method": method, "steps": done})
    report = {
        "schema": "dreamco.distill_lab_report.v1",
        "course": "dream-ai-401",
        "modules": ["M3-LOGIT-DISTILL", "M4-HOLDOUT-TEACHBACK"],
        "teacher": {"method": method, "parameters": teacher.count()},
        "student_parameters": plain.count(),
        "steps": done,
        "temperature": temperature,
        "alpha_soft": alpha,
        "heldout_bits_per_byte": {k: round(v, 4) for k, v in scores.items()},
        "winner": winner,
        "student_checkpoint_sha256": hashlib.sha256((OUT / "student_distilled.npz").read_bytes()).hexdigest(),
        "mastery_awarded": False,
        "summary": (
            f"A student {plain.count() / teacher.count():.0%} the size of the teacher scored "
            f"{scores['student_distilled']:.3f} bits per byte when distilled and "
            f"{scores['student_next_token']:.3f} when trained on the next token alone, after {done} steps "
            f"(teacher {scores['teacher']:.3f}; lower is better). "
            + ("Distillation helped." if winner == "student_distilled" else "Distillation did not help at this budget.")
        ),
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["summary"])
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", type=int, default=2000)
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--dim", type=int, default=24)
    ap.add_argument("--hidden", type=int, default=96)
    ap.add_argument("--temperature", type=float, default=2.0)
    ap.add_argument("--alpha", type=float, default=0.7)
    ap.add_argument("--confirm-authorized-training", action="store_true")
    a = ap.parse_args()
    if not a.confirm_authorized_training:
        raise SystemExit("Refusing to train: pass --confirm-authorized-training.")
    try:
        run(a.steps, a.minutes, a.dim, a.hidden, a.temperature, a.alpha)
    except rights.RightsError as exc:
        raise SystemExit(f"Refusing to train: {exc}") from exc
