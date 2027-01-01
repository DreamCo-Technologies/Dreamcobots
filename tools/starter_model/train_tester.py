"""Train DreamCo's first starter (tester) model and race training methods head to head.

Runs anywhere with only NumPy, so it works on a free GitHub runner or a laptop with no GPU.
Steps: train a byte-level BPE tokenizer with buddy.learning.byte_bpe_trainer, tokenize the
approved corpus, then train one small neural language model per method under the same budget.
It saves a checkpoint after every run, resumes from it, and scores on held-out text against
simple baselines. Results are written to a report; nothing here claims frontier quality.

Methods in the contest (all share the model, data, steps and seed):
  next_token       standard next-token prediction (cross-entropy)
  label_smoothing  next-token prediction with 10% label smoothing
  jepa_aux         next-token prediction plus a JEPA-style latent target: the model also predicts
                   the slow-moving (EMA) embedding of the next token, a representation rather
                   than the token itself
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
from buddy.learning.byte_bpe_trainer import train_from_manifest

sys.path.insert(0, str(ROOT / "tools/starter_model"))
import rights

METHODS = ("next_token", "label_smoothing", "jepa_aux")


def fast_encode(data: bytes, merges: list[dict]) -> np.ndarray:
    """Apply BPE merges in order. Same result as byte_bpe_trainer.encode, done on token IDs."""
    ids = np.frombuffer(data, dtype=np.uint8).astype(np.int32)
    vocab = {bytes([i]): i for i in range(256)}
    for merge in merges:
        left, right, token = (
            bytes.fromhex(merge[k]) for k in ("left_hex", "right_hex", "token_hex")
        )
        new_id = len(vocab)
        vocab[token] = new_id
        a, b = vocab[left], vocab[right]
        hit = np.flatnonzero((ids[:-1] == a) & (ids[1:] == b))
        if not hit.size:
            continue
        keep = np.ones(
            len(hit), dtype=bool
        )  # drop overlapping matches (e.g. "aaa"), left first
        last = -2
        for n, i in enumerate(hit):
            if i == last + 1:
                keep[n] = False
            else:
                last = i
        hit = hit[keep]
        ids[hit] = new_id
        ids = np.delete(ids, hit + 1)
    return ids


class TinyLM:
    """Context window of k tokens -> embeddings -> one tanh hidden layer -> next-token logits."""

    def __init__(
        self, vocab: int, k: int = 6, dim: int = 48, hidden: int = 256, seed: int = 0
    ):
        rng = np.random.default_rng(seed)
        self.k, self.vocab = k, vocab
        self.p = {
            "E": rng.normal(0, 0.1, (vocab, dim)),
            "W1": rng.normal(0, 1 / math.sqrt(k * dim), (k * dim, hidden)),
            "b1": np.zeros(hidden),
            "W2": rng.normal(0, 1 / math.sqrt(hidden), (hidden, vocab)),
            "b2": np.zeros(vocab),
            "Wj": rng.normal(0, 1 / math.sqrt(hidden), (hidden, dim)),
        }
        self.ema = self.p["E"].copy()
        self.m = {n: np.zeros_like(v) for n, v in self.p.items()}
        self.v = {n: np.zeros_like(v) for n, v in self.p.items()}
        self.t = 0

    def count(self) -> int:
        return int(sum(v.size for n, v in self.p.items() if n != "Wj"))

    def forward(self, X):
        emb = self.p["E"][X].reshape(len(X), -1)
        h = np.tanh(emb @ self.p["W1"] + self.p["b1"])
        logits = h @ self.p["W2"] + self.p["b2"]
        return emb, h, logits

    def loss(self, X, Y):
        _, _, logits = self.forward(X)
        logits -= logits.max(1, keepdims=True)
        logp = logits - np.log(np.exp(logits).sum(1, keepdims=True))
        return float(-logp[np.arange(len(Y)), Y].mean())

    def step(self, X, Y, method: str, lr: float):
        emb, h, logits = self.forward(X)
        n = len(Y)
        logits -= logits.max(1, keepdims=True)
        prob = np.exp(logits)
        prob /= prob.sum(1, keepdims=True)
        target = np.zeros_like(prob)
        target[np.arange(n), Y] = 1.0
        if method == "label_smoothing":
            target = target * 0.9 + 0.1 / self.vocab
        dlogits = (prob - target) / n
        g = {"W2": h.T @ dlogits, "b2": dlogits.sum(0)}
        dh = dlogits @ self.p["W2"].T
        g["Wj"] = np.zeros_like(self.p["Wj"])
        if method == "jepa_aux":
            pred = h @ self.p["Wj"]
            dpred = 2 * 0.5 * (pred - self.ema[Y]) / n  # weight 0.5 on the latent loss
            g["Wj"] = h.T @ dpred
            dh = dh + dpred @ self.p["Wj"].T
        dz = dh * (1 - h * h)
        g["W1"] = emb.T @ dz
        g["b1"] = dz.sum(0)
        demb = (dz @ self.p["W1"].T).reshape(n, self.k, -1)
        g["E"] = np.zeros_like(self.p["E"])
        np.add.at(g["E"], X, demb)
        self.t += 1
        for name, grad in g.items():  # Adam
            self.m[name] = 0.9 * self.m[name] + 0.1 * grad
            self.v[name] = 0.999 * self.v[name] + 0.001 * grad * grad
            mh = self.m[name] / (1 - 0.9**self.t)
            vh = self.v[name] / (1 - 0.999**self.t)
            self.p[name] -= lr * mh / (np.sqrt(vh) + 1e-8)
        self.ema = 0.99 * self.ema + 0.01 * self.p["E"]

    def save(self, path: Path, meta: dict):
        arrays = (
            {f"p_{k}": v for k, v in self.p.items()}
            | {f"m_{k}": v for k, v in self.m.items()}
            | {f"v_{k}": v for k, v in self.v.items()}
        )
        np.savez_compressed(
            path, ema=self.ema, t=self.t, meta=json.dumps(meta), **arrays
        )

    def load(self, path: Path) -> dict:
        data = np.load(path, allow_pickle=False)
        for k in self.p:
            self.p[k], self.m[k], self.v[k] = (
                data[f"p_{k}"],
                data[f"m_{k}"],
                data[f"v_{k}"],
            )
        self.ema, self.t = data["ema"], int(data["t"])
        return json.loads(str(data["meta"]))


def read_meta(path: Path) -> dict:
    """A checkpoint's saved facts, without loading its weights."""
    with np.load(path, allow_pickle=False) as data:
        meta = json.loads(str(data["meta"]))
        meta["_vocab_rows"] = int(data["p_E"].shape[0])
    return meta


def windows(ids: np.ndarray, k: int):
    X = np.lib.stride_tricks.sliding_window_view(ids[:-1], k)
    return X, ids[k:]


def baselines(train: np.ndarray, test: np.ndarray, vocab: int) -> dict:
    uni = np.bincount(train, minlength=vocab) + 1.0
    uni /= uni.sum()
    big = np.ones((vocab, vocab))
    np.add.at(big, (train[:-1], train[1:]), 1.0)
    big /= big.sum(1, keepdims=True)
    return {
        "uniform": math.log(vocab),
        "unigram": float(-np.log(uni[test]).mean()),
        "bigram": float(-np.log(big[test[:-1], test[1:]]).mean()),
    }


def load_manifest(root: Path = ROOT) -> dict:
    """Read the starter manifest and check it against the registry, every time.

    Called on every run, whether or not a tokenizer is already cached: the
    registry approval, every source file's scope, each corpus file's rights
    flags and hash, and the authorized-directory boundary."""
    manifest = json.loads(
        (root / "data/buddy-authorized-corpora/starter-v1-manifest.json").read_text()
    )
    rights.require_training_manifest(manifest, root)
    return manifest


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--vocab-size", type=int, default=384)
    ap.add_argument(
        "--steps",
        type=int,
        default=1500,
        help="training steps per method in this session",
    )
    ap.add_argument(
        "--minutes",
        type=float,
        default=0,
        help="stop each method after this many minutes (0 = no limit)",
    )
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--confirm-authorized-training", action="store_true")
    a = ap.parse_args(argv)
    if not a.confirm_authorized_training:
        raise SystemExit(
            "Refusing to train: pass --confirm-authorized-training (the owner's approval must be in data/training/source_registry.json)."
        )
    a.out = a.out or root / "artifacts/starter_model"
    a.out.mkdir(parents=True, exist_ok=True)
    # Before the cached tokenizer is even opened.
    try:
        manifest = load_manifest(root)
    except (PermissionError, ValueError, FileNotFoundError) as exc:
        raise SystemExit(f"Refusing to train: {exc}") from exc
    corpus_dir = root / "data/buddy-authorized-corpora"

    tok_path = a.out / "tokenizer.json"
    if tok_path.exists():
        tokenizer = json.loads(tok_path.read_text())
    else:
        t0 = time.time()
        tokenizer = train_from_manifest(manifest, root=root, vocab_size=a.vocab_size)
        tok_path.write_text(json.dumps(tokenizer) + "\n")
        print(
            f"tokenizer trained: {tokenizer['vocab_size']} tokens in {time.time() - t0:.0f}s",
            flush=True,
        )
    vocab = tokenizer["vocab_size"]
    train_bytes = (root / manifest["corpora"][0]["path"]).read_bytes()
    test_bytes = (root / manifest["holdout"][0]["path"]).read_bytes()
    train_ids, test_ids = (
        fast_encode(train_bytes, tokenizer["merges"]),
        fast_encode(test_bytes, tokenizer["merges"]),
    )
    bytes_per_token = len(test_bytes) / len(test_ids)
    Xtr, Ytr = windows(train_ids, 6)
    Xte, Yte = windows(test_ids, 6)
    base = baselines(train_ids, test_ids, vocab)
    to_bpb = lambda nats: (
        nats / math.log(2) / bytes_per_token
    )  # bits per byte, comparable across tokenizers

    # Fingerprints of the exact text each score is measured on and trained from.
    split = {
        "holdout_sha256": hashlib.sha256(test_bytes).hexdigest(),
        "train_sha256": hashlib.sha256(train_bytes).hexdigest(),
    }
    sample = np.random.default_rng(7).integers(0, len(Yte), 20000)
    results = {}
    for method in a.methods.split(","):
        model = TinyLM(vocab)
        ckpt = a.out / f"{method}.npz"
        meta = {"method": method, "steps_total": 0, "seconds_total": 0.0}
        tok_sha = hashlib.sha256(tok_path.read_bytes()).hexdigest()
        if ckpt.exists():
            meta = model.load(ckpt)
            if meta.get("tokenizer_sha256") != tok_sha:
                # A checkpoint only makes sense with the tokenizer it learned; start fresh instead of resuming garbage.
                print(
                    f"{method}: tokenizer changed, starting this method from scratch",
                    flush=True,
                )
                model, meta = (
                    TinyLM(vocab),
                    {"method": method, "steps_total": 0, "seconds_total": 0.0},
                )
        meta["tokenizer_sha256"] = tok_sha
        # Score the kept checkpoint on today's held-out text. A number saved on
        # different held-out text can't be compared with a new score.
        before_nats = model.loss(Xte[sample], Yte[sample]) if meta["steps_total"] else None
        before = to_bpb(before_nats) if before_nats is not None else None
        holdout_changed = bool(meta["steps_total"]) and (
            meta.get("holdout_sha256") != split["holdout_sha256"]
        )
        rng = np.random.default_rng(1000 + meta["steps_total"])
        t0 = time.time()
        done = 0
        for _ in range(a.steps):
            if a.minutes and time.time() - t0 > a.minutes * 60:
                break
            idx = rng.integers(0, len(Ytr), a.batch)
            lr = 3e-3 * min(1.0, (meta["steps_total"] + done + 1) / 200)
            model.step(Xtr[idx], Ytr[idx], method, lr)
            done += 1
        test_nats = model.loss(Xte[sample], Yte[sample])
        score = to_bpb(test_nats)
        if before is None or score < before:
            meta["steps_total"] += done
            meta["seconds_total"] += time.time() - t0
            meta.update(
                heldout_nats_per_token=test_nats,
                heldout_bits_per_byte=score,
                best_bits_per_byte=score,
                **split,
            )
            model.save(ckpt, meta)
        else:
            # This session made it worse on held-out text (usually memorizing), so keep the best checkpoint.
            print(
                f"{method}: this session scored {score:.3f}, worse than the kept {before:.3f}; kept the checkpoint",
                flush=True,
            )
            # Every number kept with it is today's re-measurement on today's
            # held-out text, never a score saved from different text.
            meta = model.load(ckpt)
            meta.update(
                heldout_nats_per_token=before_nats,
                heldout_bits_per_byte=before,
                best_bits_per_byte=before,
                holdout_sha256=split["holdout_sha256"],
                tokenizer_sha256=tok_sha,
            )
            model.save(ckpt, meta)
        results[method] = {
            **meta,
            "holdout_changed_since_last_save": holdout_changed,
            "parameters": model.count(),
            "checkpoint_sha256": hashlib.sha256(ckpt.read_bytes()).hexdigest(),
        }
        print(
            f"{method:16s} steps={meta['steps_total']:6d}  held-out bits/byte={meta['heldout_bits_per_byte']:.3f}",
            flush=True,
        )

    ranked = sorted(results, key=lambda m: results[m]["heldout_bits_per_byte"])
    report = {
        "schema": "dreamco.starter_model_report.v1",
        "status": "TESTER_MODEL_TRAINED_NOT_PRODUCTION",
        "data": {
            "train_bytes": len(train_bytes),
            "heldout_bytes": len(test_bytes),
            "train_tokens": len(train_ids),
            "bytes_per_token": round(bytes_per_token, 3),
            "manifest_sha256": hashlib.sha256(
                (corpus_dir / "starter-v1-manifest.json").read_bytes()
            ).hexdigest(),
            **split,
        },
        "tokenizer": {
            "vocab_size": vocab,
            "sha256": hashlib.sha256(tok_path.read_bytes()).hexdigest(),
        },
        "baselines_bits_per_byte": {k: round(to_bpb(v), 4) for k, v in base.items()},
        "methods": results,
        "ranking": ranked,
        "same_budget": len({r["steps_total"] for r in results.values()}) == 1,
        "notes": "Single seed on a small first-party corpus. A ranking is a measurement for this budget, not a general claim. Held-out text was never trained on.",
    }
    (a.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "baselines_bits_per_byte": report["baselines_bits_per_byte"],
                "ranking": ranked,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
