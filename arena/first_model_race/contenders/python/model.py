"""Python contender: NumPy does the heavy math in optimized C, which is Python's big edge."""

import json
import pathlib
import sys
import time

import numpy as np

V, C, E, H, B, LR, EPOCHS, SPLIT = 32, 4, 16, 128, 32, 0.3, 2, 135000


def init():
    s, mask = 12345, (1 << 64) - 1

    def fill(n, scale):
        nonlocal s
        out = np.empty(n)
        for i in range(n):
            s = (s * 6364136223846793005 + 1442695040888963407) & mask
            out[i] = ((s >> 11) / 9007199254740992.0 * 2 - 1) * scale
        return out

    emb = fill(V * E, 1.0).reshape(V, E)
    w1 = fill(C * E * H, 1 / np.sqrt(C * E)).reshape(C * E, H)
    w2 = fill(H * V, 1 / np.sqrt(H)).reshape(H, V)
    return emb, w1, np.zeros(H), w2, np.zeros(V)


def main():
    ids = np.frombuffer(pathlib.Path(sys.argv[1]).read_bytes(), dtype=np.uint8).astype(
        np.int64
    )
    emb, w1, b1, w2, b2 = init()
    t0 = time.perf_counter()
    # Context table: row t holds ids[t-4..t-1]; built once with fancy indexing.
    ctx = np.stack([np.roll(ids, C - j) for j in range(C)], axis=1)
    steps = (SPLIT - C) // B
    for _ in range(EPOCHS):
        for k in range(steps):
            t = slice(C + B * k, C + B * k + B)
            c, y = ctx[t], ids[t]
            x = emb[c].reshape(B, C * E)
            h = np.tanh(x @ w1 + b1)
            z = h @ w2 + b2
            p = np.exp(z - z.max(1, keepdims=True))
            p /= p.sum(1, keepdims=True)
            p[np.arange(B), y] -= 1
            d = p / B
            dh = (d @ w2.T) * (1 - h * h)
            dx = (dh @ w1.T).reshape(B, C, E)
            w2 -= LR * (h.T @ d)
            b2 -= LR * d.sum(0)
            w1 -= LR * (x.T @ dh)
            b1 -= LR * dh.sum(0)
            np.add.at(emb, c, -LR * dx)
    c, y = ctx[SPLIT:], ids[SPLIT:]
    z = np.tanh(emb[c].reshape(len(y), C * E) @ w1 + b1) @ w2 + b2
    m = z.max(1, keepdims=True)
    lse = m[:, 0] + np.log(np.exp(z - m).sum(1))
    loss = float(np.mean(lse - z[np.arange(len(y)), y]))
    ms = (time.perf_counter() - t0) * 1000
    print(
        json.dumps(
            {
                "holdout_loss": round(loss, 9),
                "train_ms": round(ms, 1),
                "steps": steps * EPOCHS,
            }
        )
    )


main()
