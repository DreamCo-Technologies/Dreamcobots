// DreamCo native starter model: the JavaScript core.
//
// JavaScript's job in the race is browser and web AI. This file imports nothing, so the same
// code trains and runs a model inside a web page (see browser.html) or under Node (starter.mjs
// is a thin file-handling wrapper). Everything works on ArrayBuffers and typed arrays:
// weights live in Float32Array, tokens in Uint16Array, checkpoints are standard
// .safetensors bytes. Nothing leaves the user's device. See ../SPEC.md.

export const FORMAT = "dreamco.starter.v1";
export const PRESETS = {
  conf: { vocab: 300, dim: 32, layers: 2, heads: 4, ffn: 48, seq: 16, batch: 2 },
  small: { vocab: 512, dim: 64, layers: 2, heads: 4, ffn: 176, seq: 64, batch: 8 },
  full: { vocab: 32000, dim: 512, layers: 12, heads: 8, ffn: 1376, seq: 64, batch: 1 },
};
const PARTS = ["attn_norm", "wq", "wk", "wv", "wo", "mlp_norm", "wg", "wu", "wd"];

export function layout(c) {
  const out = [];
  let at = 0;
  const add = (name, shape, norm) => {
    const n = shape.reduce((a, b) => a * b, 1);
    out.push({ name, shape, at, n, norm });
    at += n;
  };
  const d = c.dim, f = c.ffn;
  add("embed", [c.vocab, d], false);
  for (let l = 0; l < c.layers; l++) {
    for (const p of PARTS) {
      const shape = p.endsWith("norm") ? [d] : p === "wg" || p === "wu" ? [d, f] : p === "wd" ? [f, d] : [d, d];
      add(`layers.${l}.${p}`, shape, p.endsWith("norm"));
    }
  }
  add("final_norm", [d], true);
  return out;
}

// ------------------------------------------------------------------ kernels
function mm(X, xo, T, inn, W, wo, out, Y) { // Y = X·W
  Y.fill(0, 0, T * out);
  for (let t = 0; t < T; t++)
    for (let i = 0; i < inn; i++) {
      const x = X[xo + t * inn + i], wr = wo + i * out, yr = t * out;
      for (let o = 0; o < out; o++) Y[yr + o] += x * W[wr + o];
    }
}
function mmBT(dY, T, out, W, wo, inn, dX, acc) { // dX (+)= dY·Wᵀ
  for (let t = 0; t < T; t++)
    for (let i = 0; i < inn; i++) {
      let s = 0;
      const wr = wo + i * out, dr = t * out;
      for (let o = 0; o < out; o++) s += dY[dr + o] * W[wr + o];
      dX[t * inn + i] = acc ? dX[t * inn + i] + s : s;
    }
}
function mmAT(X, T, inn, dY, out, dW, wo) { // dW += Xᵀ·dY
  for (let t = 0; t < T; t++)
    for (let i = 0; i < inn; i++) {
      const x = X[t * inn + i], wr = wo + i * out, dr = t * out;
      for (let o = 0; o < out; o++) dW[wr + o] += x * dY[dr + o];
    }
}
function rmsnorm(x, T, d, G, go, y, r) {
  for (let t = 0; t < T; t++) {
    let s = 0;
    for (let i = 0; i < d; i++) s += x[t * d + i] * x[t * d + i];
    r[t] = 1 / Math.sqrt(Math.fround(s) / d + 1e-5);
    for (let i = 0; i < d; i++) y[t * d + i] = x[t * d + i] * r[t] * G[go + i];
  }
}
function rmsnormBack(x, r, T, d, G, go, dy, dG, dx, acc) {
  for (let t = 0; t < T; t++) {
    let dot = 0;
    const rt = r[t];
    for (let i = 0; i < d; i++) {
      dG[go + i] += dy[t * d + i] * x[t * d + i] * rt;
      dot += dy[t * d + i] * G[go + i] * x[t * d + i];
    }
    dot /= d;
    for (let i = 0; i < d; i++) {
      const v = rt * dy[t * d + i] * G[go + i] - rt * rt * rt * x[t * d + i] * dot;
      dx[t * d + i] = acc ? dx[t * d + i] + v : v;
    }
  }
}

// ------------------------------------------------------------------ model
export class Model {
  constructor(c, train = true) {
    this.c = { ...c };
    this.lay = layout(c);
    const last = this.lay[this.lay.length - 1];
    this.n = last.at + last.n;
    this.p = new Float32Array(this.n);
    if (train) { this.g = new Float32Array(this.n); this.m = new Float32Array(this.n); this.v = new Float32Array(this.n); }
    const T = c.seq, d = c.dim, f = c.ffn, H = c.heads, hs = d / H, F = (k) => new Float32Array(k);
    this.cache = [];
    for (let l = 0; l < c.layers; l++)
      this.cache.push({ xin: F(T * d), r1: F(T), h: F(T * d), q: F(T * d), k: F(T * d), v: F(T * d), pr: F(H * T * T),
        att: F(T * d), xmid: F(T * d), r2: F(T), h2: F(T * d), a: F(T * f), b: F(T * f), sg: F(T * f), mm: F(T * f) });
    this.cosb = F(T * hs / 2); this.sinb = F(T * hs / 2);
    for (let t = 0; t < T; t++)
      for (let i = 0; i < hs / 2; i++) {
        const ang = t * Math.pow(10000, -2 * i / hs);
        this.cosb[t * (hs / 2) + i] = Math.cos(ang);
        this.sinb[t * (hs / 2) + i] = Math.sin(ang);
      }
    Object.assign(this, { xf: F(T * d), rf: F(T), hf: F(T * d), logits: F(T * c.vocab), dlog: F(T * c.vocab),
      tmp: F(T * Math.max(d, f)), x: F(T * d), dx: F(T * d), dh: F(T * d), dq: F(T * d), dk: F(T * d), dv: F(T * d),
      datt: F(T * d), dm: F(T * f), da: F(T * f), db: F(T * f), dp: F(T) });
  }

  init(seed = 12345n) {
    let s = BigInt.asUintN(64, BigInt(seed));
    const A = 6364136223846793005n, C = 1442695040888963407n;
    for (const t of this.lay) {
      if (t.norm) { this.p.fill(1, t.at, t.at + t.n); continue; }
      const scale = t.name === "embed" ? 0.1 : 1 / Math.sqrt(t.name.endsWith("wd") ? this.c.ffn : this.c.dim);
      for (let i = 0; i < t.n; i++) {
        s = BigInt.asUintN(64, s * A + C);
        const u = Number(s >> 11n) / 9007199254740992;
        this.p[t.at + i] = (2 * u - 1) * scale;
      }
    }
  }

  at(l, part) { return this.lay[1 + l * 9 + part].at; }
  finalAt() { return this.lay[this.lay.length - 1].at; }

  rope(x, T, back) {
    const d = this.c.dim, hs = d / this.c.heads, half = hs / 2;
    for (let t = 0; t < T; t++)
      for (let h = 0; h < this.c.heads; h++)
        for (let i = 0; i < half; i++) {
          const ia = t * d + h * hs + i, ib = ia + half, co = this.cosb[t * half + i], si = this.sinb[t * half + i];
          const a = x[ia], b = x[ib];
          if (back) { x[ia] = a * co + b * si; x[ib] = -a * si + b * co; }
          else { x[ia] = a * co - b * si; x[ib] = a * si + b * co; }
        }
  }

  // One window of T+1 tokens starting at ids[o]. Adds scale*dloss to g when scale > 0.
  sequence(ids, o, T, scale) {
    const c = this.c, d = c.dim, f = c.ffn, H = c.heads, V = c.vocab, hs = d / H, sc = Math.fround(1 / Math.sqrt(hs));
    const P = this.p, x = this.x;
    for (let t = 0; t < T; t++) x.set(P.subarray(ids[o + t] * d, ids[o + t] * d + d), t * d);
    for (let l = 0; l < c.layers; l++) {
      const ca = this.cache[l];
      ca.xin.set(x.subarray(0, T * d));
      rmsnorm(x, T, d, P, this.at(l, 0), ca.h, ca.r1);
      mm(ca.h, 0, T, d, P, this.at(l, 1), d, ca.q);
      mm(ca.h, 0, T, d, P, this.at(l, 2), d, ca.k);
      mm(ca.h, 0, T, d, P, this.at(l, 3), d, ca.v);
      this.rope(ca.q, T, false);
      this.rope(ca.k, T, false);
      ca.att.fill(0, 0, T * d);
      for (let h = 0; h < H; h++)
        for (let t = 0; t < T; t++) {
          const ro = (h * T + t) * T;
          let mx = -Infinity, sum = 0;
          for (let u = 0; u <= t; u++) {
            let s = 0;
            for (let i = 0; i < hs; i++) s += ca.q[t * d + h * hs + i] * ca.k[u * d + h * hs + i];
            ca.pr[ro + u] = s * sc;
            if (ca.pr[ro + u] > mx) mx = ca.pr[ro + u];
          }
          for (let u = 0; u <= t; u++) { ca.pr[ro + u] = Math.exp(ca.pr[ro + u] - mx); sum += ca.pr[ro + u]; }
          sum = Math.fround(sum);
          for (let u = 0; u < T; u++) ca.pr[ro + u] = u <= t ? ca.pr[ro + u] / sum : 0;
          for (let u = 0; u <= t; u++)
            for (let i = 0; i < hs; i++) ca.att[t * d + h * hs + i] += ca.pr[ro + u] * ca.v[u * d + h * hs + i];
        }
      mm(ca.att, 0, T, d, P, this.at(l, 4), d, this.tmp);
      for (let i = 0; i < T * d; i++) x[i] += this.tmp[i];
      ca.xmid.set(x.subarray(0, T * d));
      rmsnorm(x, T, d, P, this.at(l, 5), ca.h2, ca.r2);
      mm(ca.h2, 0, T, d, P, this.at(l, 6), f, ca.a);
      mm(ca.h2, 0, T, d, P, this.at(l, 7), f, ca.b);
      for (let i = 0; i < T * f; i++) { ca.sg[i] = 1 / (1 + Math.exp(-ca.a[i])); ca.mm[i] = ca.a[i] * ca.sg[i] * ca.b[i]; }
      mm(ca.mm, 0, T, f, P, this.at(l, 8), d, this.tmp);
      for (let i = 0; i < T * d; i++) x[i] += this.tmp[i];
    }
    this.xf.set(x.subarray(0, T * d));
    rmsnorm(this.xf, T, d, P, this.finalAt(), this.hf, this.rf);
    mmBT(this.hf, T, d, P, 0, V, this.logits, false);
    let loss = 0, hits = 0;
    for (let t = 0; t < T; t++) {
      const zo = t * V, z = this.logits;
      let mx = z[zo], best = 0;
      for (let j = 1; j < V; j++) if (z[zo + j] > mx) { mx = z[zo + j]; best = j; }
      let sum = 0;
      for (let j = 0; j < V; j++) sum += Math.exp(z[zo + j] - mx);
      sum = Math.fround(sum);
      const tg = ids[o + t + 1];
      loss += Math.log(sum) - (z[zo + tg] - mx);
      if (best === tg) hits++;
      if (scale > 0) {
        for (let j = 0; j < V; j++) this.dlog[zo + j] = Math.exp(z[zo + j] - mx) / sum;
        this.dlog[zo + tg] -= 1;
        for (let j = 0; j < V; j++) this.dlog[zo + j] *= scale;
      }
    }
    if (scale <= 0) return [loss, hits];

    const G = this.g, dx = this.dx, dh = this.dh;
    mmAT(this.dlog, T, V, this.hf, d, G, 0);
    mm(this.dlog, 0, T, V, P, 0, d, dh);
    rmsnormBack(this.xf, this.rf, T, d, P, this.finalAt(), dh, G, dx, false);
    for (let l = c.layers - 1; l >= 0; l--) {
      const ca = this.cache[l];
      mmAT(ca.mm, T, f, dx, d, G, this.at(l, 8));
      mmBT(dx, T, d, P, this.at(l, 8), f, this.dm, false);
      for (let i = 0; i < T * f; i++) {
        this.da[i] = this.dm[i] * ca.b[i] * (ca.sg[i] * (1 + ca.a[i] * (1 - ca.sg[i])));
        this.db[i] = this.dm[i] * ca.a[i] * ca.sg[i];
      }
      mmAT(ca.h2, T, d, this.da, f, G, this.at(l, 6));
      mmAT(ca.h2, T, d, this.db, f, G, this.at(l, 7));
      mmBT(this.da, T, f, P, this.at(l, 6), d, dh, false);
      mmBT(this.db, T, f, P, this.at(l, 7), d, dh, true);
      rmsnormBack(ca.xmid, ca.r2, T, d, P, this.at(l, 5), dh, G, dx, true);
      mmAT(ca.att, T, d, dx, d, G, this.at(l, 4));
      mmBT(dx, T, d, P, this.at(l, 4), d, this.datt, false);
      this.dq.fill(0); this.dk.fill(0); this.dv.fill(0);
      for (let h = 0; h < H; h++) {
        const ho = h * hs;
        for (let t = 0; t < T; t++) {
          const ro = (h * T + t) * T;
          let dot = 0;
          for (let u = 0; u <= t; u++) {
            let s = 0;
            for (let i = 0; i < hs; i++) s += this.datt[t * d + ho + i] * ca.v[u * d + ho + i];
            this.dp[u] = s;
            dot += ca.pr[ro + u] * this.dp[u];
            for (let i = 0; i < hs; i++) this.dv[u * d + ho + i] += ca.pr[ro + u] * this.datt[t * d + ho + i];
          }
          dot = Math.fround(dot);
          for (let u = 0; u <= t; u++) {
            const ds = ca.pr[ro + u] * (this.dp[u] - dot) * sc;
            for (let i = 0; i < hs; i++) {
              this.dq[t * d + ho + i] += ds * ca.k[u * d + ho + i];
              this.dk[u * d + ho + i] += ds * ca.q[t * d + ho + i];
            }
          }
        }
      }
      this.rope(this.dq, T, true);
      this.rope(this.dk, T, true);
      mmAT(ca.h, T, d, this.dq, d, G, this.at(l, 1));
      mmAT(ca.h, T, d, this.dk, d, G, this.at(l, 2));
      mmAT(ca.h, T, d, this.dv, d, G, this.at(l, 3));
      mmBT(this.dq, T, d, P, this.at(l, 1), d, dh, false);
      mmBT(this.dk, T, d, P, this.at(l, 2), d, dh, true);
      mmBT(this.dv, T, d, P, this.at(l, 3), d, dh, true);
      rmsnormBack(ca.xin, ca.r1, T, d, P, this.at(l, 0), dh, G, dx, true);
    }
    for (let t = 0; t < T; t++) {
      const e = ids[o + t] * d;
      for (let i = 0; i < d; i++) G[e + i] += dx[t * d + i];
    }
    return [loss, hits];
  }

  argmaxAt(t) {
    const V = this.c.vocab, z = this.logits;
    let best = 0;
    for (let j = 1; j < V; j++) if (z[t * V + j] > z[t * V + best]) best = j;
    return best;
  }

  adamw(t, lr, warmup) {
    let ss = 0;
    for (let i = 0; i < this.n; i++) ss += this.g[i] * this.g[i];
    const coef = Math.fround(Math.min(1, 1 / (Math.sqrt(ss) + 1e-6)));
    const bc1 = Math.fround(1 - 0.9 ** t), bc2 = Math.fround(1 - 0.95 ** t);
    const lrt = Math.fround(lr * Math.min(1, t / warmup));
    const P = this.p, M = this.m, Vv = this.v, G = this.g;
    for (const ten of this.lay) {
      const wd = ten.norm ? 0 : Math.fround(0.1);
      for (let i = ten.at; i < ten.at + ten.n; i++) {
        const g = Math.fround(G[i] * coef);
        M[i] = Math.fround(0.9) * M[i] + Math.fround(0.1) * g;
        Vv[i] = Math.fround(0.95) * Vv[i] + Math.fround(0.05) * g * g;
        const mh = Math.fround(M[i] / bc1), vh = Math.fround(Vv[i] / bc2);
        P[i] -= lrt * (mh / (Math.fround(Math.sqrt(vh)) + 1e-8) + wd * P[i]);
      }
    }
  }

  train(data, steps, lr = 0.003, warmup = 10, onStep = null) {
    const T = this.c.seq, B = this.c.batch, n = data.length;
    if (n < T + 2) throw new Error("training data is shorter than one window");
    this.m.fill(0); this.v.fill(0);
    let first = 0, last = 0;
    for (let s = 0; s < steps; s++) {
      this.g.fill(0);
      let total = 0;
      for (let b = 0; b < B; b++) total += this.sequence(data, ((s * B + b) * T) % (n - T - 1), T, Math.fround(1 / (B * T)))[0];
      this.adamw(s + 1, lr, warmup);
      last = total / (B * T);
      if (s === 0) first = last;
      if (onStep) onStep(s, last);
    }
    return [first, last];
  }

  evaluate(data, windows = 64) {
    const T = this.c.seq;
    let loss = 0, correct = 0, used = 0;
    for (let st = 0; st + T + 1 <= data.length && used < windows; st += T, used++) {
      const [l, h] = this.sequence(data, st, T, 0);
      loss += l; correct += h;
    }
    if (!used) throw new Error("evaluation data is shorter than one window");
    return { loss: loss / (used * T), accuracy: correct / (used * T), windows: used };
  }

  generate(prompt, merges, want = 16) {
    const ids = bpeEncode(new TextEncoder().encode(prompt), merges), first = ids.length;
    const win = new Uint16Array(this.c.seq + 1);
    for (let s = 0; s < want && ids.length; s++) {
      const T = Math.min(ids.length, this.c.seq);
      for (let i = 0; i < T; i++) win[i] = ids[ids.length - T + i];
      win[T] = 0;
      this.sequence(win, 0, T, 0);
      ids.push(this.argmaxAt(T - 1));
    }
    return new TextDecoder().decode(bpeDecode(ids.slice(first), merges));
  }
}

// ------------------------------------------------------------------ tokenizer
function applyMerge(ids, a, b, id) {
  let w = 0;
  for (let i = 0; i < ids.length; i++) {
    if (i + 1 < ids.length && ids[i] === a && ids[i + 1] === b) { ids[w++] = id; i++; }
    else ids[w++] = ids[i];
  }
  ids.length = w;
  return ids;
}
export function bpeTrain(bytes, vocab) {
  const ids = Array.from(bytes), merges = [];
  while (256 + merges.length < vocab) {
    const cnt = new Map();
    for (let i = 0; i + 1 < ids.length; i++) { const k = ids[i] * 65536 + ids[i + 1]; cnt.set(k, (cnt.get(k) || 0) + 1); }
    let best = 0, bk = Infinity;
    for (const [k, c] of cnt) if (c > best || (c === best && k < bk)) { best = c; bk = k; }
    if (best < 2) break;
    const pair = [Math.floor(bk / 65536), bk % 65536];
    applyMerge(ids, pair[0], pair[1], 256 + merges.length);
    merges.push(pair);
  }
  return merges;
}
export function bpeText(merges) { return "dcbpe 1\n" + merges.map(([a, b]) => `${a} ${b}\n`).join(""); }
export function bpeParse(text) {
  const lines = text.split("\n");
  if (lines[0] !== "dcbpe 1") throw new Error("not a dcbpe 1 tokenizer");
  const m = [];
  for (const line of lines.slice(1)) {
    if (!line) continue;
    const [a, b] = line.split(" ").map(Number);
    if (!Number.isInteger(a) || !Number.isInteger(b) || a < 0 || b < 0 || a >= 256 + m.length || b >= 256 + m.length)
      throw new Error("bad merge line");
    m.push([a, b]);
  }
  return m;
}
export function bpeEncode(bytes, merges) {
  const ids = Array.from(bytes);
  merges.forEach(([a, b], n) => applyMerge(ids, a, b, 256 + n));
  return ids;
}
export function bpeDecode(ids, merges) {
  const tab = [];
  for (let i = 0; i < 256; i++) tab.push([i]);
  for (const [a, b] of merges) tab.push(tab[a].concat(tab[b]));
  return Uint8Array.from(ids.flatMap((i) => tab[i]));
}

// ------------------------------------------------------------------ files as bytes
export function parseTok(bytes, vocab) {
  if (bytes.length % 2) throw new Error("odd number of bytes; not a .tok file");
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength), ids = new Uint16Array(bytes.length / 2);
  for (let i = 0; i < ids.length; i++) {
    ids[i] = dv.getUint16(2 * i, true);
    if (ids[i] >= vocab) throw new Error("token outside the vocabulary");
  }
  return ids;
}
export function tokBytes(ids) {
  const out = new Uint8Array(ids.length * 2), dv = new DataView(out.buffer);
  ids.forEach((v, i) => dv.setUint16(2 * i, v, true));
  return out;
}

export function ckptBytes(m, step, parent, role) {
  const c = m.c, hdr = { __metadata__: { format: FORMAT, vocab: `${c.vocab}`, dim: `${c.dim}`, layers: `${c.layers}`,
    heads: `${c.heads}`, ffn: `${c.ffn}`, seq: `${c.seq}`, step: `${step}`, language: "javascript", parent, role } };
  for (const t of m.lay) hdr[t.name] = { dtype: "F32", shape: t.shape, data_offsets: [t.at * 4, (t.at + t.n) * 4] };
  let h = JSON.stringify(hdr);
  while (h.length % 8) h += " ";
  const hb = new TextEncoder().encode(h), out = new Uint8Array(8 + hb.length + m.n * 4), dv = new DataView(out.buffer);
  dv.setBigUint64(0, BigInt(hb.length), true);
  out.set(hb, 8);
  for (let i = 0; i < m.n; i++) dv.setFloat32(8 + hb.length + 4 * i, m.p[i], true);
  return out;
}

export function parseCkpt(bytes, train = false) {
  if (bytes.length < 8) throw new Error("too short to be a checkpoint");
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength), hl = Number(dv.getBigUint64(0, true));
  if (hl > bytes.length - 8 || hl > 1 << 24) throw new Error("header length is wrong");
  const hdr = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + hl))), meta = hdr.__metadata__ || {};
  if (meta.format !== FORMAT) throw new Error(`not a ${FORMAT} checkpoint`);
  const c = {};
  for (const k of ["vocab", "dim", "layers", "heads", "ffn", "seq"]) {
    c[k] = Number(meta[k]);
    if (!Number.isInteger(c[k]) || c[k] < 1) throw new Error(`bad ${k}`);
  }
  if (c.vocab > 65536 || c.dim % c.heads || (c.dim / c.heads) % 2) throw new Error("checkpoint sizes are not valid");
  const pre = Object.values(PRESETS).find((p) => ["vocab", "dim", "layers", "heads", "ffn", "seq"].every((k) => p[k] === c[k]));
  c.batch = pre ? pre.batch : 1;
  const m = new Model(c, train);
  for (const t of m.lay) {
    const e = hdr[t.name];
    if (!e || e.dtype !== "F32" || JSON.stringify(e.shape) !== JSON.stringify(t.shape) ||
        JSON.stringify(e.data_offsets) !== JSON.stringify([t.at * 4, (t.at + t.n) * 4]))
      throw new Error(`tensor ${t.name} is missing or has the wrong type, size or place`);
  }
  if (bytes.length - 8 - hl !== m.n * 4) throw new Error("weight data has the wrong length");
  for (let i = 0; i < m.n; i++) {
    m.p[i] = dv.getFloat32(8 + hl + 4 * i, true);
    if (!Number.isFinite(m.p[i])) throw new Error("weights contain NaN or infinity");
  }
  return { model: m, meta };
}

// SHA-256, synchronous so it works the same in a page and in Node.
const K = new Uint32Array([
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,
  0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,
  0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
  0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
export function sha256Hex(bytes) {
  const len = bytes.length, total = Math.ceil((len + 9) / 64) * 64, m = new Uint8Array(total);
  m.set(bytes); m[len] = 0x80;
  const dv = new DataView(m.buffer);
  dv.setUint32(total - 8, Math.floor((len * 8) / 2 ** 32)); dv.setUint32(total - 4, (len * 8) >>> 0);
  const hv = new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
  const w = new Uint32Array(64), ror = (x, n) => (x >>> n) | (x << (32 - n));
  for (let b = 0; b < total; b += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(b + 4 * i);
    for (let i = 16; i < 64; i++)
      w[i] = w[i - 16] + (ror(w[i - 15], 7) ^ ror(w[i - 15], 18) ^ (w[i - 15] >>> 3)) + w[i - 7] + (ror(w[i - 2], 17) ^ ror(w[i - 2], 19) ^ (w[i - 2] >>> 10));
    let [a, bb, c, d, e, f, g, h] = hv;
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
      const t2 = ((ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + ((a & bb) ^ (a & c) ^ (bb & c))) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = bb; bb = a; a = (t1 + t2) >>> 0;
    }
    [a, bb, c, d, e, f, g, h].forEach((x, i) => { hv[i] += x; });
  }
  return Array.from(hv, (x) => x.toString(16).padStart(8, "0")).join("");
}
