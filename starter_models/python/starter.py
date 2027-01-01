"""DreamCo native starter model: the Python package, and the reference every language matches.

Python's job in the race is AI research and training: it is the readable reference, it has a
gradient check (`gradcheck`) that proves the hand-written backward pass, and it is where new
training methods get tried first. It uses only NumPy, so it runs offline on any laptop or free
runner. See ../SPEC.md for the exact contract.
"""

from __future__ import annotations

import functools
import hashlib
import itertools
import json
import math
import struct
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

DT = np.float32
FORMAT = "dreamco.starter.v1"
PRESETS = {
    "conf": {
        "vocab": 300,
        "dim": 32,
        "layers": 2,
        "heads": 4,
        "ffn": 48,
        "seq": 16,
        "batch": 2,
    },
    "small": {
        "vocab": 512,
        "dim": 64,
        "layers": 2,
        "heads": 4,
        "ffn": 176,
        "seq": 64,
        "batch": 8,
    },
    "full": {
        "vocab": 32000,
        "dim": 512,
        "layers": 12,
        "heads": 8,
        "ffn": 1376,
        "seq": 64,
        "batch": 1,
    },
}
LAYER_PARTS = ("attn_norm", "wq", "wk", "wv", "wo", "mlp_norm", "wg", "wu", "wd")


class Fail(Exception):
    pass


def part(params: Params, layer: int, name: str) -> np.ndarray:
    """One layer's tensor, e.g. part(p, 0, "wq") is layers.0.wq."""
    return params[f"layers.{layer}.{name}"]


# ---------------------------------------------------------------- shapes and parameters
def layout(cfg: dict) -> list[tuple[str, tuple[int, ...]]]:
    V, d, f = cfg["vocab"], cfg["dim"], cfg["ffn"]
    shapes = {
        "attn_norm": (d,),
        "wq": (d, d),
        "wk": (d, d),
        "wv": (d, d),
        "wo": (d, d),
        "mlp_norm": (d,),
        "wg": (d, f),
        "wu": (d, f),
        "wd": (f, d),
    }
    out = [("embed", (V, d))]
    for l in range(cfg["layers"]):
        out += [(f"layers.{l}.{p}", shapes[p]) for p in LAYER_PARTS]
    return out + [("final_norm", (d,))]


def param_count(cfg: dict) -> int:
    V, d, L, f = cfg["vocab"], cfg["dim"], cfg["layers"], cfg["ffn"]
    return V * d + L * (4 * d * d + 3 * d * f + 2 * d) + d


class Params:
    """One flat buffer with named views, in the contract's order."""

    def __init__(self, cfg: dict, flat: np.ndarray | None = None) -> None:
        self.cfg = cfg
        self.layout = layout(cfg)
        self.flat = np.zeros(param_count(cfg), dtype=DT) if flat is None else flat
        self.view, self.decay = {}, np.ones(self.flat.size, dtype=bool)
        at = 0
        for name, shape in self.layout:
            n = int(np.prod(shape))
            self.view[name] = self.flat[at : at + n].reshape(shape)
            if name.endswith("norm"):
                self.decay[at : at + n] = False
            at += n
        assert at == self.flat.size

    def __getitem__(self, name: str) -> np.ndarray:
        return self.view[name]

    def like(self) -> Params:
        return Params(self.cfg, np.zeros_like(self.flat))


def lcg_block(state: int, n: int) -> tuple[np.ndarray, int]:
    """n generator outputs u in [0, 1), computed with jump-ahead so it is fast in NumPy."""
    a, c, mask = 6364136223846793005, 1442695040888963407, (1 << 64) - 1
    mult, add, out = (
        np.empty(n, np.uint64),
        np.empty(n, np.uint64),
        np.empty(n, np.float64),
    )
    ma, ca = 1, 0
    chunk = min(n, 1 << 16)
    for i in range(chunk):  # multipliers for one chunk: s_{i+1} = A_i * s + C_i
        ma, ca = (ma * a) & mask, (ca * a + c) & mask
        mult[i], add[i] = ma, ca
    s = state
    with np.errstate(over="ignore"):
        for start in range(0, n, chunk):
            m = min(chunk, n - start)
            states = mult[:m] * np.uint64(s) + add[:m]
            out[start : start + m] = (states >> np.uint64(11)).astype(
                np.float64
            ) / 2.0**53
            s = int(states[m - 1])
    return out, s


def init_params(cfg: dict, seed: int = 12345) -> Params:
    p = Params(cfg)
    s = seed & ((1 << 64) - 1)
    d, f = cfg["dim"], cfg["ffn"]
    for name, shape in p.layout:
        if name.endswith("norm"):
            p[name][...] = 1.0
            continue
        scale = (
            0.1 if name == "embed" else 1 / math.sqrt(f if name.endswith("wd") else d)
        )
        u, s = lcg_block(s, int(np.prod(shape)))
        p[name][...] = ((2 * u - 1) * scale).astype(DT).reshape(shape)
    return p


# ---------------------------------------------------------------- the model
def rmsnorm(x, g):
    r = 1 / np.sqrt(np.mean(x * x, axis=-1, keepdims=True) + DT(1e-5))
    return x * r * g, r


def rmsnorm_back(x, r, g, dy, dg):
    dg += np.sum(dy * x * r, axis=0)
    dn = dy * g
    return r * dn - (r**3) * x * np.mean(dn * x, axis=-1, keepdims=True)


def rope_tables(T: int, hs: int):
    half = hs // 2
    inv = 10000.0 ** (-2.0 * np.arange(half) / hs)
    ang = np.arange(T)[:, None] * inv[None, :]
    return np.cos(ang).astype(DT), np.sin(ang).astype(DT)


def rope(x, cos, sin, back=False):  # x: [heads][T][hs]
    half = x.shape[-1] // 2
    a, b = x[..., :half], x[..., half:]
    if back:
        return np.concatenate([a * cos + b * sin, -a * sin + b * cos], axis=-1)
    return np.concatenate([a * cos - b * sin, a * sin + b * cos], axis=-1)


def sequence_grad(p: Params, g: Params | None, ids: np.ndarray, scale: float):
    """Loss sum and correct count for one window of T+1 tokens; adds scale*dloss to g."""
    cfg = p.cfg
    d, H = cfg["dim"], cfg["heads"]
    hs = d // H
    inp, tgt = ids[:-1], ids[1:]
    T = len(inp)
    cos, sin = rope_tables(T, hs)
    mask = np.triu(np.ones((T, T), dtype=bool), 1)
    x = p["embed"][inp].astype(DT)
    cache = []
    for l in range(cfg["layers"]):
        P = functools.partial(part, p, l)
        xin = x
        h, r1 = rmsnorm(x, P("attn_norm"))
        q = (h @ P("wq")).reshape(T, H, hs).transpose(1, 0, 2)
        k = (h @ P("wk")).reshape(T, H, hs).transpose(1, 0, 2)
        v = (h @ P("wv")).reshape(T, H, hs).transpose(1, 0, 2)
        q, k = rope(q, cos, sin), rope(k, cos, sin)
        s = (q @ k.transpose(0, 2, 1)) * DT(1 / math.sqrt(hs))
        s[:, mask] = -np.inf
        s = s - s.max(axis=-1, keepdims=True)
        pr = np.exp(s)
        pr /= pr.sum(axis=-1, keepdims=True)
        att = (pr @ v).transpose(1, 0, 2).reshape(T, d)
        x = x + att @ P("wo")
        xmid = x
        h2, r2 = rmsnorm(x, P("mlp_norm"))
        a, b = h2 @ P("wg"), h2 @ P("wu")
        sg = 1 / (1 + np.exp(-a))
        m = a * sg * b
        x = x + m @ P("wd")
        cache.append((xin, r1, h, q, k, v, pr, att, xmid, r2, h2, a, b, sg, m))
    hf, rf = rmsnorm(x, p["final_norm"])
    logits = hf @ p["embed"].T
    z = logits - logits.max(axis=-1, keepdims=True)
    ez = np.exp(z)
    lse = np.log(ez.sum(axis=-1))
    loss = float(np.sum(lse - z[np.arange(T), tgt], dtype=np.float64))
    correct = int(np.sum(np.argmax(logits, axis=-1) == tgt))
    if g is None:
        return loss, correct

    dlog = ez / ez.sum(axis=-1, keepdims=True)
    dlog[np.arange(T), tgt] -= 1
    dlog = (dlog * DT(scale)).astype(DT)
    g["embed"][...] += dlog.T @ hf
    dx = rmsnorm_back(x, rf, p["final_norm"], dlog @ p["embed"], g["final_norm"])
    for l in reversed(range(cfg["layers"])):
        P = functools.partial(part, p, l)
        G = functools.partial(part, g, l)
        xin, r1, h, q, k, v, pr, att, xmid, r2, h2, a, b, sg, m = cache[l]
        G("wd")[...] += m.T @ dx
        dm = dx @ P("wd").T
        s_act = a * sg
        da = dm * b * (sg * (1 + a * (1 - sg)))
        db = dm * s_act
        G("wg")[...] += h2.T @ da
        G("wu")[...] += h2.T @ db
        dx = dx + rmsnorm_back(
            xmid, r2, P("mlp_norm"), da @ P("wg").T + db @ P("wu").T, G("mlp_norm")
        )
        G("wo")[...] += att.T @ dx
        datt = (dx @ P("wo").T).reshape(T, H, hs).transpose(1, 0, 2)
        dpr = datt @ v.transpose(0, 2, 1)
        dv = pr.transpose(0, 2, 1) @ datt
        ds = (
            pr
            * (dpr - np.sum(pr * dpr, axis=-1, keepdims=True))
            * DT(1 / math.sqrt(hs))
        )
        dq = rope(ds @ k, cos, sin, back=True)
        dk = rope(ds.transpose(0, 2, 1) @ q, cos, sin, back=True)
        flat = lambda t: t.transpose(1, 0, 2).reshape(T, d)
        dq, dk, dv = flat(dq), flat(dk), flat(dv)
        G("wq")[...] += h.T @ dq
        G("wk")[...] += h.T @ dk
        G("wv")[...] += h.T @ dv
        dh = dq @ P("wq").T + dk @ P("wk").T + dv @ P("wv").T
        dx = dx + rmsnorm_back(xin, r1, P("attn_norm"), dh, G("attn_norm"))
    np.add.at(g["embed"], inp, dx)
    return loss, correct


# ---------------------------------------------------------------- training
class AdamW:
    def __init__(self, p: Params, lr: float, warmup: int) -> None:
        self.m, self.v = np.zeros_like(p.flat), np.zeros_like(p.flat)
        self.lr, self.warmup, self.t = lr, warmup, 0
        self.wd = np.where(p.decay, DT(0.1), DT(0.0))

    def step(self, p: Params, g: Params) -> None:
        self.t += 1
        norm = math.sqrt(float(np.sum(g.flat.astype(np.float64) ** 2)))
        coef = DT(min(1.0, 1.0 / (norm + 1e-6)))
        gr = g.flat * coef
        self.m = DT(0.9) * self.m + DT(0.1) * gr
        self.v = DT(0.95) * self.v + DT(0.05) * gr * gr
        mhat = self.m / DT(1 - 0.9**self.t)
        vhat = self.v / DT(1 - 0.95**self.t)
        lr = DT(self.lr * min(1.0, self.t / self.warmup))
        p.flat -= lr * (mhat / (np.sqrt(vhat) + DT(1e-8)) + self.wd * p.flat)


def windows_for_step(step: int, cfg: dict, n: int) -> list[int]:
    T, B = cfg["seq"], cfg["batch"]
    return [((step * B + b) * T) % (n - T - 1) for b in range(B)]


def train_loop(p: Params, data: np.ndarray, steps: int, lr: float, warmup: int):
    cfg = p.cfg
    T, B = cfg["seq"], cfg["batch"]
    if len(data) < T + 2:
        raise Fail("training data is shorter than one window")
    opt, losses = AdamW(p, lr, warmup), []
    g = p.like()
    for s in range(steps):
        g.flat[:] = 0
        total = 0.0
        for start in windows_for_step(s, cfg, len(data)):
            loss, _ = sequence_grad(p, g, data[start : start + T + 1], 1.0 / (B * T))
            total += loss
        opt.step(p, g)
        losses.append(total / (B * T))
    return losses


def evaluate(p: Params, data: np.ndarray, windows: int = 64):
    T = p.cfg["seq"]
    loss = correct = count = used = 0
    for start in range(0, len(data) - T, T):
        if used == windows or start + T + 1 > len(data):
            break
        l, c = sequence_grad(p, None, data[start : start + T + 1], 0.0)
        loss, correct, count, used = loss + l, correct + c, count + T, used + 1
    if not used:
        raise Fail("evaluation data is shorter than one window")
    return loss / count, correct / count, used


# ---------------------------------------------------------------- tokenizer
def bpe_train(data: bytes, vocab: int) -> list[tuple[int, int]]:
    ids, merges = list(data), []
    while 256 + len(merges) < vocab:
        pairs = Counter(itertools.pairwise(ids))
        if not pairs:
            break
        best = max(pairs.values())
        if best < 2:
            break
        pair = min(pr for pr, c in pairs.items() if c == best)
        ids = merge_ids(ids, pair, 256 + len(merges))
        merges.append(pair)
    return merges


def merge_ids(ids: list[int], pair: tuple[int, int], new: int) -> list[int]:
    out, i, a, b = [], 0, pair[0], pair[1]
    while i < len(ids):
        if i + 1 < len(ids) and ids[i] == a and ids[i + 1] == b:
            out.append(new)
            i += 2
        else:
            out.append(ids[i])
            i += 1
    return out


def bpe_save(merges, path: Path) -> bytes:
    text = "dcbpe 1\n" + "".join(f"{a} {b}\n" for a, b in merges)
    path.write_text(text, encoding="ascii")
    return text.encode()


def bpe_load(path: Path) -> list[tuple[int, int]]:
    lines = path.read_text(encoding="ascii").splitlines()
    if not lines or lines[0] != "dcbpe 1":
        raise Fail(f"{path} is not a dcbpe 1 tokenizer")
    merges = []
    for n, line in enumerate(lines[1:]):
        a, b = (int(v) for v in line.split())
        if not (0 <= a < 256 + n and 0 <= b < 256 + n):
            raise Fail(f"{path}: merge {n} uses an id that doesn't exist yet")
        merges.append((a, b))
    return merges


def bpe_encode(data: bytes, merges) -> list[int]:
    ids = list(data)
    for n, pair in enumerate(merges):
        ids = merge_ids(ids, pair, 256 + n)
    return ids


def bpe_decode(ids, merges) -> bytes:
    table = [bytes([i]) for i in range(256)]
    for a, b in merges:
        table.append(table[a] + table[b])
    return b"".join(table[i] for i in ids)


# ---------------------------------------------------------------- files
def read_tok(path: Path, vocab: int) -> np.ndarray:
    raw = Path(path).read_bytes()
    if len(raw) % 2:
        raise Fail(f"{path} has an odd number of bytes; it is not a .tok file")
    ids = np.frombuffer(raw, dtype="<u2").astype(np.int64)
    if ids.size and ids.max() >= vocab:
        raise Fail(f"{path} has token {ids.max()}, outside the vocabulary of {vocab}")
    return ids


def save_ckpt(p: Params, path: Path, step: int, parent: str, role: str) -> None:
    cfg = p.cfg
    meta = {
        "format": FORMAT,
        **{k: str(cfg[k]) for k in ("vocab", "dim", "layers", "heads", "ffn", "seq")},
        "step": str(step),
        "language": "python",
        "parent": parent,
        "role": role,
    }
    header, at = {"__metadata__": meta}, 0
    for name, shape in p.layout:
        n = int(np.prod(shape)) * 4
        header[name] = {
            "dtype": "F32",
            "shape": list(shape),
            "data_offsets": [at, at + n],
        }
        at += n
    hb = json.dumps(header, separators=(",", ":")).encode()
    hb += b" " * (-len(hb) % 8)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<Q", len(hb)) + hb)
        fh.write(p.flat.astype("<f4").tobytes())


def load_ckpt(path: Path) -> tuple[Params, dict]:
    raw = Path(path).read_bytes()
    if len(raw) < 8:
        raise Fail(f"{path} is too short to be a checkpoint")
    (hlen,) = struct.unpack("<Q", raw[:8])
    if hlen > len(raw) - 8 or hlen > 1 << 24:
        raise Fail(f"{path}: header length is wrong")
    try:
        header = json.loads(raw[8 : 8 + hlen])
        meta = header["__metadata__"]
        if meta.get("format") != FORMAT:
            raise Fail(f"{path} is not a {FORMAT} checkpoint")
        cfg = {
            k: int(meta[k]) for k in ("vocab", "dim", "layers", "heads", "ffn", "seq")
        }
    except (ValueError, KeyError, TypeError) as exc:
        raise Fail(f"{path}: bad header ({exc})") from exc
    if cfg["dim"] % cfg["heads"] or (cfg["dim"] // cfg["heads"]) % 2:
        raise Fail(f"{path}: dim must split into heads of even size")
    cfg["batch"] = next(
        (pr["batch"] for pr in PRESETS.values() if all(pr[k] == cfg[k] for k in cfg)), 1
    )
    at = 0
    for name, shape in layout(cfg):
        n = int(np.prod(shape)) * 4
        ent = header.get(name)
        if (
            not ent
            or ent.get("dtype") != "F32"
            or ent.get("shape") != list(shape)
            or ent.get("data_offsets") != [at, at + n]
        ):
            raise Fail(
                f"{path}: tensor {name} is missing or has the wrong size or place"
            )
        at += n
    data = raw[8 + hlen :]
    if len(data) != at:
        raise Fail(f"{path}: expected {at} bytes of weights, found {len(data)}")
    flat = np.frombuffer(data, dtype="<f4").astype(DT).copy()
    if not np.all(np.isfinite(flat)):
        raise Fail(f"{path}: weights contain NaN or infinity")
    return Params(cfg, flat), meta


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- commands
def kv(args: list[str]) -> dict:
    out = {}
    for a in args:
        if "=" not in a:
            raise Fail(f"expected key=value, got {a!r}")
        k, v = a.split("=", 1)
        out[k] = v
    return out


def need(o: dict, *keys: str) -> list[str]:
    miss = [k for k in keys if k not in o]
    if miss:
        raise Fail("missing: " + ", ".join(miss))
    return [o[k] for k in keys]


def preset(name: str) -> dict:
    if name not in PRESETS:
        raise Fail(f"unknown preset {name!r}; use one of {', '.join(PRESETS)}")
    return dict(PRESETS[name])


def cmd_train(o: dict) -> dict:
    data_p, eval_p, steps, out = need(o, "data", "eval", "steps", "out")
    if "init" in o:
        p, _ = load_ckpt(Path(o["init"]))
        parent = sha256(Path(o["init"]))
    else:
        p, parent = (
            init_params(preset(o.get("preset", "small")), int(o.get("seed", 12345))),
            "none",
        )
    data, ev = (
        read_tok(Path(data_p), p.cfg["vocab"]),
        read_tok(Path(eval_p), p.cfg["vocab"]),
    )
    start = p.flat.copy()
    eb, ab, _ = evaluate(p, ev)
    t0 = time.perf_counter()
    losses = train_loop(
        p, data, int(steps), float(o.get("lr", 0.003)), int(o.get("warmup", 10))
    )
    ms = (time.perf_counter() - t0) * 1000
    ea, aa, _ = evaluate(p, ev)
    save_ckpt(p, Path(out), int(steps), parent, o.get("role", "base"))
    toks = int(steps) * p.cfg["batch"] * p.cfg["seq"]
    return {
        "params": p.flat.size,
        "steps": int(steps),
        "loss_first": losses[0],
        "loss_last": losses[-1],
        "eval_before": eb,
        "eval_after": ea,
        "acc_before": ab,
        "acc_after": aa,
        "weight_delta_l2": float(np.linalg.norm((p.flat - start).astype(np.float64))),
        "train_ms": ms,
        "tokens_per_s": toks / (ms / 1000),
    }


def cmd_eval(o: dict) -> dict:
    ck, data_p = need(o, "ckpt", "data")
    p, _ = load_ckpt(Path(ck))
    loss, acc, used = evaluate(
        p, read_tok(Path(data_p), p.cfg["vocab"]), int(o.get("windows", 64))
    )
    return {"loss": loss, "accuracy": acc, "windows": used}


def cmd_generate(o: dict) -> dict:
    ck, bpe_p, prompt = need(o, "ckpt", "bpe", "prompt")
    p, _ = load_ckpt(Path(ck))
    merges = bpe_load(Path(bpe_p))
    ids = bpe_encode(prompt.encode(), merges)
    first = len(ids)
    for _ in range(int(o.get("tokens", 16))):
        window = ids[-p.cfg["seq"] :]
        nxt = next_token(p, window)
        ids.append(nxt)
    return {"text": bpe_decode(ids[first:], merges).decode("utf-8", "replace")}


def next_token(p: Params, window: list[int]) -> int:
    # Forward only: reuse the training pass with a dummy last target and read its argmax.
    cfg = p.cfg
    arr = np.array(window + [0], dtype=np.int64)
    d, H = cfg["dim"], cfg["heads"]
    hs, T = d // H, len(window)
    cos, sin = rope_tables(T, hs)
    mask = np.triu(np.ones((T, T), dtype=bool), 1)
    x = p["embed"][arr[:-1]]
    for l in range(cfg["layers"]):
        P = functools.partial(part, p, l)
        h, _ = rmsnorm(x, P("attn_norm"))
        q = rope((h @ P("wq")).reshape(T, H, hs).transpose(1, 0, 2), cos, sin)
        k = rope((h @ P("wk")).reshape(T, H, hs).transpose(1, 0, 2), cos, sin)
        v = (h @ P("wv")).reshape(T, H, hs).transpose(1, 0, 2)
        s = (q @ k.transpose(0, 2, 1)) * DT(1 / math.sqrt(hs))
        s[:, mask] = -np.inf
        pr = np.exp(s - s.max(axis=-1, keepdims=True))
        pr /= pr.sum(axis=-1, keepdims=True)
        x = x + (pr @ v).transpose(1, 0, 2).reshape(T, d) @ P("wo")
        h2, _ = rmsnorm(x, P("mlp_norm"))
        a = h2 @ P("wg")
        x = x + (a / (1 + np.exp(-a)) * (h2 @ P("wu"))) @ P("wd")
    hf, _ = rmsnorm(x[-1:], p["final_norm"])
    return int(np.argmax(hf @ p["embed"].T))


def cmd_continual(o: dict) -> dict:
    ck, data_p, guards, steps, out = need(o, "ckpt", "data", "guards", "steps", "out")
    tol = float(o.get("tol", 0.02))
    p, meta = load_ckpt(Path(ck))
    V = p.cfg["vocab"]
    gsets = [read_tok(Path(g), V) for g in guards.split(",") if g]
    new = read_tok(Path(data_p), V)
    before = [evaluate(p, g)[0] for g in gsets]
    nb = evaluate(p, new)[0]
    train_loop(p, new, int(steps), float(o.get("lr", 0.003)), int(o.get("warmup", 10)))
    after = [evaluate(p, g)[0] for g in gsets]
    na = evaluate(p, new)[0]
    ok = na < nb and all(a <= b + tol for a, b in zip(after, before))
    if ok:
        save_ckpt(
            p,
            Path(out),
            int(meta.get("step", 0)) + int(steps),
            sha256(Path(ck)),
            meta.get("role", "base"),
        )
    return {
        "accepted": ok,
        "guards_before": before,
        "guards_after": after,
        "new_before": nb,
        "new_after": na,
    }


def cmd_bench(o: dict) -> dict:
    cfg = preset(o.get("preset", "full"))
    t0 = time.perf_counter()
    p = init_params(cfg)
    init_ms = (time.perf_counter() - t0) * 1000
    ids = (np.arange(cfg["seq"] + 1) * 7919) % cfg["vocab"]
    g, opt = p.like(), AdamW(p, 0.003, 10)
    t0 = time.perf_counter()
    sequence_grad(p, g, ids, 1.0 / cfg["seq"])
    opt.step(p, g)
    ms = (time.perf_counter() - t0) * 1000
    n = p.flat.size
    return {
        "params": n,
        "param_bytes": n * 4,
        "train_state_bytes": n * 16,
        "init_ms": init_ms,
        "step_ms": ms,
        "tokens_per_s": cfg["seq"] / (ms / 1000),
    }


def cmd_bpe_train(o: dict) -> dict:
    text, vocab, out = need(o, "text", "vocab", "out")
    merges = bpe_train(Path(text).read_bytes(), int(vocab))
    raw = bpe_save(merges, Path(out))
    return {
        "merges": len(merges),
        "vocab": 256 + len(merges),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def cmd_encode(o: dict) -> dict:
    bpe_p, text, out = need(o, "bpe", "text", "out")
    ids = bpe_encode(Path(text).read_bytes(), bpe_load(Path(bpe_p)))
    Path(out).write_bytes(np.array(ids, dtype="<u2").tobytes())
    return {"tokens": len(ids)}


def cmd_gradcheck(o: dict) -> dict:
    """Compare the hand-written backward pass with finite differences, in float64."""
    global DT
    DT = np.float64
    try:
        cfg = preset("conf")
        p = init_params(cfg, 99)
        p.flat[:] = p.flat.astype(np.float64)
        ids = (np.arange(cfg["seq"] + 1) * 37 + 5) % cfg["vocab"]
        g = p.like()
        sequence_grad(p, g, ids, 1.0)
        idx = np.linspace(0, p.flat.size - 1, 400).astype(int)
        worst, eps = 0.0, 1e-4  # 1e-6 let round-off dominate tiny gradients
        for i in idx:
            keep = p.flat[i]
            p.flat[i] = keep + eps
            up, _ = sequence_grad(p, None, ids, 1.0)
            p.flat[i] = keep - eps
            dn, _ = sequence_grad(p, None, ids, 1.0)
            p.flat[i] = keep
            num = (up - dn) / (2 * eps)
            worst = max(
                worst, abs(num - g.flat[i]) / max(1e-6, abs(num) + abs(g.flat[i]))
            )
        if worst > 1e-5:
            raise Fail(f"gradient check failed: worst relative error {worst:.3g}")
        return {"checked": len(idx), "worst_relative_error": worst}
    finally:
        DT = np.float32


COMMANDS = {
    "train": cmd_train,
    "eval": cmd_eval,
    "generate": cmd_generate,
    "continual": cmd_continual,
    "bench": cmd_bench,
    "bpe-train": cmd_bpe_train,
    "encode": cmd_encode,
    "gradcheck": cmd_gradcheck,
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in COMMANDS:
        print(
            "usage: starter.py {" + ",".join(COMMANDS) + "} key=value ...",
            file=sys.stderr,
        )
        return 2
    try:
        print(json.dumps(COMMANDS[argv[0]](kv(argv[1:]))))
        return 0
    except (Fail, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
