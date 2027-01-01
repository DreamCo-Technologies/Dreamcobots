// JavaScript contender: Float64Array typed arrays (flat, unboxed memory) and tight
// monomorphic loops so V8's optimizing compiler turns them into machine code.
import { readFileSync } from "node:fs";

const V = 32, C = 4, E = 16, H = 128, B = 32, EPOCHS = 2, SPLIT = 135000, IN = C * E, LR = 0.3;

let s = 12345n;
const MASK = (1n << 64n) - 1n;
function fill(n, scale) {
  const w = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    s = (s * 6364136223846793005n + 1442695040888963407n) & MASK;
    w[i] = (Number(s >> 11n) / 9007199254740992 * 2 - 1) * scale;
  }
  return w;
}

const ids = readFileSync(process.argv[2]);
const n = ids.length;
const emb = fill(V * E, 1), w1 = fill(IN * H, 1 / Math.sqrt(IN)), w2 = fill(H * V, 1 / Math.sqrt(H));
const b1 = new Float64Array(H), b2 = new Float64Array(V);
const x = new Float64Array(B * IN), h = new Float64Array(B * H), z = new Float64Array(B * V);
const dh = new Float64Array(B * H), dx = new Float64Array(B * IN);
const gw1 = new Float64Array(IN * H), gw2 = new Float64Array(H * V), gb1 = new Float64Array(H), gb2 = new Float64Array(V);

function forward(t0, cnt) {
  for (let b = 0; b < cnt; b++) {
    const t = t0 + b, xo = b * IN, ho = b * H, zo = b * V;
    for (let j = 0; j < C; j++) {
      const r = ids[t - C + j] * E;
      for (let e = 0; e < E; e++) x[xo + j * E + e] = emb[r + e];
    }
    for (let o = 0; o < H; o++) h[ho + o] = b1[o];
    for (let i = 0; i < IN; i++) {
      const xi = x[xo + i], wo = i * H;
      for (let o = 0; o < H; o++) h[ho + o] += xi * w1[wo + o];
    }
    for (let o = 0; o < H; o++) h[ho + o] = Math.tanh(h[ho + o]);
    for (let v = 0; v < V; v++) z[zo + v] = b2[v];
    for (let o = 0; o < H; o++) {
      const hv = h[ho + o], wo = o * V;
      for (let v = 0; v < V; v++) z[zo + v] += hv * w2[wo + v];
    }
  }
}

const start = performance.now();
const steps = Math.floor((SPLIT - C) / B);
for (let ep = 0; ep < EPOCHS; ep++) {
  for (let k = 0; k < steps; k++) {
    const tb = C + B * k;
    forward(tb, B);
    for (let b = 0; b < B; b++) {
      const zo = b * V;
      let mx = z[zo], sum = 0;
      for (let v = 1; v < V; v++) if (z[zo + v] > mx) mx = z[zo + v];
      for (let v = 0; v < V; v++) { z[zo + v] = Math.exp(z[zo + v] - mx); sum += z[zo + v]; }
      for (let v = 0; v < V; v++) z[zo + v] /= sum;
      z[zo + ids[tb + b]] -= 1;
      for (let v = 0; v < V; v++) z[zo + v] /= B;
    }
    gw1.fill(0); gw2.fill(0); gb1.fill(0); gb2.fill(0);
    for (let b = 0; b < B; b++) {
      const zo = b * V, ho = b * H, xo = b * IN;
      for (let o = 0; o < H; o++) {
        const wo = o * V, hv = h[ho + o];
        let acc = 0;
        for (let v = 0; v < V; v++) { acc += z[zo + v] * w2[wo + v]; gw2[wo + v] += hv * z[zo + v]; }
        dh[ho + o] = acc * (1 - hv * hv);
      }
      for (let v = 0; v < V; v++) gb2[v] += z[zo + v];
      for (let i = 0; i < IN; i++) {
        const wo = i * H, xi = x[xo + i];
        let acc = 0;
        for (let o = 0; o < H; o++) { acc += dh[ho + o] * w1[wo + o]; gw1[wo + o] += xi * dh[ho + o]; }
        dx[xo + i] = acc;
      }
      for (let o = 0; o < H; o++) gb1[o] += dh[ho + o];
    }
    for (let i = 0; i < H * V; i++) w2[i] -= LR * gw2[i];
    for (let i = 0; i < V; i++) b2[i] -= LR * gb2[i];
    for (let i = 0; i < IN * H; i++) w1[i] -= LR * gw1[i];
    for (let i = 0; i < H; i++) b1[i] -= LR * gb1[i];
    for (let b = 0; b < B; b++)
      for (let j = 0; j < C; j++) {
        const r = ids[tb + b - C + j] * E, go = b * IN + j * E;
        for (let e = 0; e < E; e++) emb[r + e] -= LR * dx[go + e];
      }
  }
}
let total = 0;
for (let t = SPLIT; t < n; t += B) {
  const cnt = Math.min(B, n - t);
  forward(t, cnt);
  for (let b = 0; b < cnt; b++) {
    const zo = b * V;
    let mx = z[zo], sum = 0;
    for (let v = 1; v < V; v++) if (z[zo + v] > mx) mx = z[zo + v];
    for (let v = 0; v < V; v++) sum += Math.exp(z[zo + v] - mx);
    total += mx + Math.log(sum) - z[zo + ids[t + b]];
  }
}
const ms = performance.now() - start;
console.log(`{"holdout_loss": ${(total / (n - SPLIT)).toFixed(9)}, "train_ms": ${ms.toFixed(1)}, "steps": ${steps * EPOCHS}}`);
