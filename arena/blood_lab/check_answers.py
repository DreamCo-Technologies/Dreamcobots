#!/usr/bin/env python3
"""Work out every AI test's answer again in plain Python and compare it with the
WANT lines. A wrong answer key would blame Blood for our own mistake."""

import itertools
import math
import pathlib
import sys
from collections import Counter

r3 = lambda x: math.floor(x * 1000 + 0.5)
sig = lambda x: 1 / (1 + math.exp(-x))


def xor():
    w, seed = [], 42
    for _ in range(17):
        seed = seed * 48271 % 2147483647
        w.append(seed / 2147483647 * 2 - 1)
    data = [(0, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 0)]

    def fwd(a, b):
        h = [sig(w[j * 3] * a + w[j * 3 + 1] * b + w[j * 3 + 2]) for j in range(4)]
        return h, sig(w[16] + sum(w[12 + j] * h[j] for j in range(4)))

    for _ in range(8000):
        for a, b, y in data:
            h, p = fwd(a, b)
            d = (p - y) * p * (1 - p)
            for j in range(4):
                dh = d * w[12 + j] * h[j] * (1 - h[j])
                w[12 + j] -= 0.8 * d * h[j]
                w[j * 3] -= 0.8 * dh * a
                w[j * 3 + 1] -= 0.8 * dh * b
                w[j * 3 + 2] -= 0.8 * dh
            w[16] -= 0.8 * d
    return [int(fwd(a, b)[1] > 0.5) for a, b, _ in data]


def line():
    w = b = 0.0
    for _ in range(2000):
        e = [w * x + b - (2 * x + 1) for x in range(5)]
        gw, gb = sum(2 * e[x] * x / 5 for x in range(5)), sum(2 * v / 5 for v in e)
        w, b = w - 0.05 * gw, b - 0.05 * gb
    return [r3(w), r3(b)]


def matmul():
    a, b = [[1, 2, 3], [4, 5, 6]], [[7, 8], [9, 10], [11, 12]]
    return [
        r3(sum(a[i][t] * b[t][j] for t in range(3))) for i in range(2) for j in range(2)
    ]


def softmax():
    e = [math.exp(x) for x in (-2, -1, 0)]
    return [r3(x / sum(e)) for x in e]


def attention():
    out, v = [], [[1, 2], [3, 4]]
    for i in range(2):
        s = [math.exp((i == j) / math.sqrt(2)) for j in range(2)]
        out += [r3(sum(s[j] * v[j][c] for j in range(2)) / sum(s)) for c in range(2)]
    return out


def pairs():
    t = b"aaabdaaabac"
    ((k, n),) = Counter(x * 256 + y for x, y in itertools.pairwise(t)).most_common(1)
    return [k, n]


def search():
    rows, q = [(1, 0, 0), (0, 1, 0), (0.6, 0.8, 0.1)], (0.5, 0.8, 0.2)
    cos = [
        sum(a * b for a, b in zip(r, q)) / math.hypot(*r) / math.hypot(*q) for r in rows
    ]
    return [cos.index(max(cos)), r3(max(cos))]


def sequence():
    T = [
        [0.1, 0.2, 0.6, 0.1],
        [0.1, 0.1, 0.2, 0.6],
        [0.1, 0.7, 0.1, 0.1],
        [0.9, 0, 0.1, 0],
    ]
    t, out = 0, []
    for _ in range(4):
        t = T[t].index(max(T[t]))
        out.append(t)
    return out


ANSWERS = {
    "a01": [r3(sum(i + 0.005 for i in range(100)))],
    "a02": matmul(),
    "a03": softmax(),
    "a04": attention(),
    "a05": line(),
    "a06": xor(),
    "a07": pairs(),
    "a08": search(),
    "a09": [127 * -32],
    "a10": [r3(1.5 * 4 + 2 * 5.5 + 3 * 5.166666)],
    "a11": [sum(range(1, 10001))],
    "a12": [123456],
    "a13": [105, -1, 2],
    "a14": [],
    "a15": [42, 7],
    "a16": [r3(1_000_000)],
    "a17": sequence(),
    "a18": [2 * 32 + 4 * 32 * 32 + 3 * 32 * 48],  # one layer of the conf starter model
}

bad = 0
files = sorted((pathlib.Path(__file__).parent / "tests/ai").glob("*.blood"))
for f in files:
    want = [
        l[9:].strip() for l in f.read_text().splitlines() if l.startswith("// WANT:")
    ]
    mine = [str(x) for x in ANSWERS[f.name[:3]]]
    if want != mine:
        bad += 1
        print(f"WRONG KEY {f.name}: file says {want}, Python says {mine}")
print(f"{len(files) - bad} of {len(files)} AI answer keys confirmed")
sys.exit(bool(bad))
