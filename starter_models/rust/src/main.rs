//! DreamCo native starter model: the Rust package.
//!
//! Rust's job in the race is safe, reliable concurrency. The whole program forbids `unsafe`;
//! the matrix kernels hand each thread its own rows with `chunks_mut` inside
//! `std::thread::scope`, so the compiler proves no two threads write the same memory, and
//! every output value is still added up in the same order, so answers match the other
//! languages exactly. Every file is checked before use and every failure is a typed error,
//! never a panic. Standard library only, so it builds offline. See ../SPEC.md.
#![forbid(unsafe_code)]

use std::collections::BTreeMap;
use std::fmt::Write as _;
use std::time::Instant;

const FORMAT: &str = "dreamco.starter.v1";
const PARTS: [&str; 9] = ["attn_norm", "wq", "wk", "wv", "wo", "mlp_norm", "wg", "wu", "wd"];

type R<T> = Result<T, String>;

#[derive(Clone, Copy, Debug, PartialEq)]
struct Cfg { vocab: usize, dim: usize, layers: usize, heads: usize, ffn: usize, seq: usize, batch: usize }

fn presets() -> [(&'static str, Cfg); 3] {
    [("conf", Cfg { vocab: 300, dim: 32, layers: 2, heads: 4, ffn: 48, seq: 16, batch: 2 }),
     ("small", Cfg { vocab: 512, dim: 64, layers: 2, heads: 4, ffn: 176, seq: 64, batch: 8 }),
     ("full", Cfg { vocab: 32000, dim: 512, layers: 12, heads: 8, ffn: 1376, seq: 64, batch: 1 })]
}

fn preset(name: &str) -> R<Cfg> {
    presets().iter().find(|p| p.0 == name).map(|p| p.1).ok_or(format!("unknown preset {name}"))
}

struct Tensor { name: String, shape: Vec<usize>, at: usize, n: usize, norm: bool }

fn layout(c: &Cfg) -> Vec<Tensor> {
    let (d, f) = (c.dim, c.ffn);
    let mut out = Vec::new();
    let mut at = 0;
    let mut add = |name: String, shape: Vec<usize>, norm: bool| {
        let n = shape.iter().product();
        out.push(Tensor { name, shape, at, n, norm });
        at += n;
    };
    add("embed".into(), vec![c.vocab, d], false);
    for l in 0..c.layers {
        for p in PARTS {
            let shape = match p { "attn_norm" | "mlp_norm" => vec![d], "wg" | "wu" => vec![d, f],
                                  "wd" => vec![f, d], _ => vec![d, d] };
            add(format!("layers.{l}.{p}"), shape, p.ends_with("norm"));
        }
    }
    add("final_norm".into(), vec![d], true);
    out
}

// ------------------------------------------------------------------ kernels
fn threads() -> usize { std::thread::available_parallelism().map(|n| n.get()).unwrap_or(1) }

/// Split `out` into row chunks (rows of `width`) and run `body(first_row, chunk)` on threads.
fn par_rows(out: &mut [f32], width: usize, work: usize, body: impl Fn(usize, &mut [f32]) + Sync) {
    let rows = out.len() / width.max(1);
    let k = if work < 200_000 { 1 } else { threads().min(rows.max(1)) };
    if k <= 1 { body(0, out); return; }
    let per = rows.div_ceil(k);
    std::thread::scope(|s| {
        for (n, chunk) in out.chunks_mut(per * width).enumerate() {
            let body = &body;
            s.spawn(move || body(n * per, chunk));
        }
    });
}

/// Y = X·W (X: t×i, W: i×o)
fn mm(x: &[f32], t: usize, i: usize, w: &[f32], o: usize, y: &mut [f32]) {
    par_rows(&mut y[..t * o], o, t * i * o, |r0, ch| {
        for (rr, yrow) in ch.chunks_mut(o).enumerate() {
            yrow.fill(0.0);
            let xr = &x[(r0 + rr) * i..(r0 + rr + 1) * i];
            for (ii, &xv) in xr.iter().enumerate() {
                for (yv, &wv) in yrow.iter_mut().zip(&w[ii * o..(ii + 1) * o]) { *yv += xv * wv; }
            }
        }
    });
}
/// dX (+)= dY·Wᵀ (dY: t×o, W: i×o)
fn mm_bt(dy: &[f32], t: usize, o: usize, w: &[f32], i: usize, dx: &mut [f32], acc: bool) {
    par_rows(&mut dx[..t * i], i, t * i * o, |r0, ch| {
        for (rr, drow) in ch.chunks_mut(i).enumerate() {
            let dyr = &dy[(r0 + rr) * o..(r0 + rr + 1) * o];
            for (ii, dv) in drow.iter_mut().enumerate() {
                let mut s = 0.0f32;
                for (&a, &b) in dyr.iter().zip(&w[ii * o..(ii + 1) * o]) { s += a * b; }
                *dv = if acc { *dv + s } else { s };
            }
        }
    });
}
/// dW += Xᵀ·dY (X: t×i, dY: t×o)
fn mm_at(x: &[f32], t: usize, i: usize, dy: &[f32], o: usize, dw: &mut [f32]) {
    par_rows(&mut dw[..i * o], o, t * i * o, |r0, ch| {
        for tt in 0..t {
            let dyr = &dy[tt * o..(tt + 1) * o];
            for (rr, wrow) in ch.chunks_mut(o).enumerate() {
                let xv = x[tt * i + r0 + rr];
                for (wv, &g) in wrow.iter_mut().zip(dyr) { *wv += xv * g; }
            }
        }
    });
}

fn rmsnorm(x: &[f32], t: usize, d: usize, g: &[f32], y: &mut [f32], r: &mut [f32]) {
    for tt in 0..t {
        let row = &x[tt * d..(tt + 1) * d];
        let mut s = 0.0f32;
        for &v in row { s += v * v; }
        r[tt] = 1.0 / (s / d as f32 + 1e-5).sqrt();
        for k in 0..d { y[tt * d + k] = row[k] * r[tt] * g[k]; }
    }
}
#[allow(clippy::too_many_arguments)]
fn rmsnorm_back(x: &[f32], r: &[f32], t: usize, d: usize, g: &[f32], dy: &[f32], dg: &mut [f32],
                dx: &mut [f32], acc: bool) {
    for tt in 0..t {
        let (mut dot, rt) = (0.0f32, r[tt]);
        for k in 0..d {
            dg[k] += dy[tt * d + k] * x[tt * d + k] * rt;
            dot += dy[tt * d + k] * g[k] * x[tt * d + k];
        }
        dot /= d as f32;
        for k in 0..d {
            let v = rt * dy[tt * d + k] * g[k] - rt * rt * rt * x[tt * d + k] * dot;
            dx[tt * d + k] = if acc { dx[tt * d + k] + v } else { v };
        }
    }
}

// ------------------------------------------------------------------ model
#[derive(Default)]
struct Cache { xin: Vec<f32>, r1: Vec<f32>, h: Vec<f32>, q: Vec<f32>, k: Vec<f32>, v: Vec<f32>,
               pr: Vec<f32>, att: Vec<f32>, xmid: Vec<f32>, r2: Vec<f32>, h2: Vec<f32>,
               a: Vec<f32>, b: Vec<f32>, sg: Vec<f32>, m: Vec<f32> }

struct Model {
    c: Cfg, lay: Vec<Tensor>, p: Vec<f32>, g: Vec<f32>, m: Vec<f32>, v: Vec<f32>,
    cache: Vec<Cache>, cosb: Vec<f32>, sinb: Vec<f32>, logits: Vec<f32>,
}

impl Model {
    fn new(c: Cfg, train: bool) -> Model {
        let lay = layout(&c);
        let n = lay.last().map(|t| t.at + t.n).unwrap_or(0);
        let (tt, d, f, h) = (c.seq, c.dim, c.ffn, c.heads);
        let hs = d / h;
        let z = |k: usize| vec![0.0f32; k];
        let cache = (0..c.layers).map(|_| Cache {
            xin: z(tt * d), r1: z(tt), h: z(tt * d), q: z(tt * d), k: z(tt * d), v: z(tt * d),
            pr: z(h * tt * tt), att: z(tt * d), xmid: z(tt * d), r2: z(tt), h2: z(tt * d),
            a: z(tt * f), b: z(tt * f), sg: z(tt * f), m: z(tt * f) }).collect();
        let (mut cosb, mut sinb) = (z(tt * hs / 2), z(tt * hs / 2));
        for t in 0..tt {
            for i in 0..hs / 2 {
                let ang = t as f64 * 10000f64.powf(-2.0 * i as f64 / hs as f64);
                cosb[t * (hs / 2) + i] = ang.cos() as f32;
                sinb[t * (hs / 2) + i] = ang.sin() as f32;
            }
        }
        let opt = if train { n } else { 0 };
        Model { c, lay, p: z(n), g: z(opt), m: z(opt), v: z(opt), cache, cosb, sinb,
                logits: z(tt * c.vocab) }
    }

    fn n(&self) -> usize { self.p.len() }

    fn init(&mut self, seed: u64) {
        let mut s = seed;
        for t in &self.lay {
            let w = &mut self.p[t.at..t.at + t.n];
            if t.norm { w.fill(1.0); continue; }
            let scale = if t.name == "embed" { 0.1 }
                        else { 1.0 / ((if t.name.ends_with("wd") { self.c.ffn } else { self.c.dim }) as f64).sqrt() };
            for x in w.iter_mut() {
                s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
                let u = (s >> 11) as f64 / 9007199254740992.0;
                *x = ((2.0 * u - 1.0) * scale) as f32;
            }
        }
    }

    fn at(&self, l: usize, part: usize) -> usize { self.lay[1 + l * 9 + part].at }
    fn final_at(&self) -> usize { self.lay[self.lay.len() - 1].at }

    fn rope(&self, x: &mut [f32], t: usize, back: bool) {
        let (d, hs) = (self.c.dim, self.c.dim / self.c.heads);
        let half = hs / 2;
        for tt in 0..t {
            for hh in 0..self.c.heads {
                for i in 0..half {
                    let (ia, ib) = (tt * d + hh * hs + i, tt * d + hh * hs + i + half);
                    let (co, si, a, b) = (self.cosb[tt * half + i], self.sinb[tt * half + i], x[ia], x[ib]);
                    if back { x[ia] = a * co + b * si; x[ib] = -a * si + b * co; }
                    else { x[ia] = a * co - b * si; x[ib] = a * si + b * co; }
                }
            }
        }
    }

    /// One window: ids[0..t] inputs, ids[1..=t] targets. Returns (loss sum, correct).
    fn sequence(&mut self, ids: &[u16], t: usize, scale: f32) -> (f64, usize) {
        let c = self.c;
        let (d, f, h, vv) = (c.dim, c.ffn, c.heads, c.vocab);
        let hs = d / h;
        let sc = 1.0 / (hs as f32).sqrt();
        let mut x = vec![0.0f32; t * d];
        for tt in 0..t { x[tt * d..(tt + 1) * d].copy_from_slice(&self.p[ids[tt] as usize * d..(ids[tt] as usize + 1) * d]); }
        let mut tmp = vec![0.0f32; t * d.max(f)];
        let mut caches = std::mem::take(&mut self.cache);
        for (l, ca) in caches.iter_mut().enumerate() {
            let p = &self.p;
            ca.xin[..t * d].copy_from_slice(&x);
            rmsnorm(&x, t, d, &p[self.at(l, 0)..], &mut ca.h, &mut ca.r1);
            mm(&ca.h, t, d, &p[self.at(l, 1)..], d, &mut ca.q);
            mm(&ca.h, t, d, &p[self.at(l, 2)..], d, &mut ca.k);
            mm(&ca.h, t, d, &p[self.at(l, 3)..], d, &mut ca.v);
            self.rope(&mut ca.q, t, false);
            self.rope(&mut ca.k, t, false);
            let att = &mut ca.att[..t * d];
            att.fill(0.0);
            for hh in 0..h {
                for tt in 0..t {
                    let row = &mut ca.pr[(hh * t + tt) * t..(hh * t + tt + 1) * t];
                    let mut mx = f32::NEG_INFINITY;
                    for u in 0..=tt {
                        let mut s = 0.0f32;
                        for i in 0..hs { s += ca.q[tt * d + hh * hs + i] * ca.k[u * d + hh * hs + i]; }
                        row[u] = s * sc;
                        if row[u] > mx { mx = row[u]; }
                    }
                    let mut sum = 0.0f32;
                    for u in 0..=tt { row[u] = (row[u] - mx).exp(); sum += row[u]; }
                    for (u, rv) in row.iter_mut().enumerate() { *rv = if u <= tt { *rv / sum } else { 0.0 }; }
                    for u in 0..=tt {
                        for i in 0..hs { att[tt * d + hh * hs + i] += row[u] * ca.v[u * d + hh * hs + i]; }
                    }
                }
            }
            mm(att, t, d, &p[self.at(l, 4)..], d, &mut tmp);
            for i in 0..t * d { x[i] += tmp[i]; }
            ca.xmid[..t * d].copy_from_slice(&x);
            rmsnorm(&x, t, d, &p[self.at(l, 5)..], &mut ca.h2, &mut ca.r2);
            mm(&ca.h2, t, d, &p[self.at(l, 6)..], f, &mut ca.a);
            mm(&ca.h2, t, d, &p[self.at(l, 7)..], f, &mut ca.b);
            for i in 0..t * f {
                ca.sg[i] = 1.0 / (1.0 + (-ca.a[i]).exp());
                ca.m[i] = ca.a[i] * ca.sg[i] * ca.b[i];
            }
            mm(&ca.m, t, f, &p[self.at(l, 8)..], d, &mut tmp);
            for i in 0..t * d { x[i] += tmp[i]; }
        }
        let xf = x;
        let (mut hf, mut rf) = (vec![0.0f32; t * d], vec![0.0f32; t]);
        rmsnorm(&xf, t, d, &self.p[self.final_at()..], &mut hf, &mut rf);
        let mut logits = std::mem::take(&mut self.logits);
        mm_bt(&hf, t, d, &self.p, vv, &mut logits, false);
        let (mut loss, mut hits) = (0.0f64, 0usize);
        let mut dlog = if scale > 0.0 { vec![0.0f32; t * vv] } else { Vec::new() };
        for tt in 0..t {
            let z = &logits[tt * vv..(tt + 1) * vv];
            let (mut mx, mut best) = (z[0], 0usize);
            for (j, &zv) in z.iter().enumerate().skip(1) { if zv > mx { mx = zv; best = j; } }
            let mut sum = 0.0f32;
            for &zv in z { sum += (zv - mx).exp(); }
            let tg = ids[tt + 1] as usize;
            loss += (sum.ln() - (z[tg] - mx)) as f64;
            if best == tg { hits += 1; }
            if scale > 0.0 {
                let dl = &mut dlog[tt * vv..(tt + 1) * vv];
                for j in 0..vv { dl[j] = (z[j] - mx).exp() / sum; }
                dl[tg] -= 1.0;
                for v in dl.iter_mut() { *v *= scale; }
            }
        }
        self.logits = logits;
        if scale <= 0.0 { self.cache = caches; return (loss, hits); }

        let mut g = std::mem::take(&mut self.g);
        let p = &self.p;
        mm_at(&dlog, t, vv, &hf, d, &mut g[..vv * d]);
        let mut dh = vec![0.0f32; t * d];
        mm(&dlog, t, vv, p, d, &mut dh);
        let mut dx = vec![0.0f32; t * d];
        let fa = self.final_at();
        rmsnorm_back(&xf, &rf, t, d, &p[fa..], &dh, &mut g[fa..fa + d], &mut dx, false);
        let (mut dm, mut da, mut db) = (vec![0.0f32; t * f], vec![0.0f32; t * f], vec![0.0f32; t * f]);
        let (mut datt, mut dq, mut dk, mut dv) = (vec![0.0f32; t * d], vec![0.0f32; t * d], vec![0.0f32; t * d], vec![0.0f32; t * d]);
        let mut dp = vec![0.0f32; t];
        for l in (0..c.layers).rev() {
            let ca = &caches[l];
            let o8 = self.at(l, 8);
            mm_at(&ca.m, t, f, &dx, d, &mut g[o8..o8 + f * d]);
            mm_bt(&dx, t, d, &p[o8..], f, &mut dm, false);
            for i in 0..t * f {
                da[i] = dm[i] * ca.b[i] * (ca.sg[i] * (1.0 + ca.a[i] * (1.0 - ca.sg[i])));
                db[i] = dm[i] * ca.a[i] * ca.sg[i];
            }
            let (o6, o7, o5) = (self.at(l, 6), self.at(l, 7), self.at(l, 5));
            mm_at(&ca.h2, t, d, &da, f, &mut g[o6..o6 + d * f]);
            mm_at(&ca.h2, t, d, &db, f, &mut g[o7..o7 + d * f]);
            mm_bt(&da, t, f, &p[o6..], d, &mut dh, false);
            mm_bt(&db, t, f, &p[o7..], d, &mut dh, true);
            rmsnorm_back(&ca.xmid, &ca.r2, t, d, &p[o5..], &dh, &mut g[o5..o5 + d], &mut dx, true);
            let o4 = self.at(l, 4);
            mm_at(&ca.att, t, d, &dx, d, &mut g[o4..o4 + d * d]);
            mm_bt(&dx, t, d, &p[o4..], d, &mut datt, false);
            dq.fill(0.0); dk.fill(0.0); dv.fill(0.0);
            for hh in 0..h {
                let o = hh * hs;
                for tt in 0..t {
                    let row = &ca.pr[(hh * t + tt) * t..(hh * t + tt + 1) * t];
                    let mut dot = 0.0f32;
                    for u in 0..=tt {
                        let mut s = 0.0f32;
                        for i in 0..hs { s += datt[tt * d + o + i] * ca.v[u * d + o + i]; }
                        dp[u] = s;
                        dot += row[u] * s;
                        for i in 0..hs { dv[u * d + o + i] += row[u] * datt[tt * d + o + i]; }
                    }
                    for u in 0..=tt {
                        let ds = row[u] * (dp[u] - dot) * sc;
                        for i in 0..hs {
                            dq[tt * d + o + i] += ds * ca.k[u * d + o + i];
                            dk[u * d + o + i] += ds * ca.q[tt * d + o + i];
                        }
                    }
                }
            }
            self.rope(&mut dq, t, true);
            self.rope(&mut dk, t, true);
            let (o1, o2, o3, o0) = (self.at(l, 1), self.at(l, 2), self.at(l, 3), self.at(l, 0));
            mm_at(&ca.h, t, d, &dq, d, &mut g[o1..o1 + d * d]);
            mm_at(&ca.h, t, d, &dk, d, &mut g[o2..o2 + d * d]);
            mm_at(&ca.h, t, d, &dv, d, &mut g[o3..o3 + d * d]);
            mm_bt(&dq, t, d, &p[o1..], d, &mut dh, false);
            mm_bt(&dk, t, d, &p[o2..], d, &mut dh, true);
            mm_bt(&dv, t, d, &p[o3..], d, &mut dh, true);
            rmsnorm_back(&ca.xin, &ca.r1, t, d, &p[o0..], &dh, &mut g[o0..o0 + d], &mut dx, true);
        }
        for tt in 0..t {
            let e = ids[tt] as usize * d;
            for i in 0..d { g[e + i] += dx[tt * d + i]; }
        }
        self.g = g;
        self.cache = caches;
        (loss, hits)
    }

    fn argmax_at(&self, t: usize) -> usize {
        let z = &self.logits[t * self.c.vocab..(t + 1) * self.c.vocab];
        let mut best = 0;
        for j in 1..z.len() { if z[j] > z[best] { best = j; } }
        best
    }
}

// ------------------------------------------------------------------ training
struct AdamW { lr: f64, warmup: usize, t: i32 }

impl AdamW {
    fn step(&mut self, m: &mut Model) {
        self.t += 1;
        let ss: f64 = m.g.iter().map(|&x| x as f64 * x as f64).sum();
        let coef = (1.0 / (ss.sqrt() + 1e-6)).min(1.0) as f32;
        let (bc1, bc2) = ((1.0 - 0.9f64.powi(self.t)) as f32, (1.0 - 0.95f64.powi(self.t)) as f32);
        let lrt = (self.lr * (self.t as f64 / self.warmup as f64).min(1.0)) as f32;
        for ten in &m.lay {
            let wd = if ten.norm { 0.0f32 } else { 0.1 };
            for i in ten.at..ten.at + ten.n {
                let g = m.g[i] * coef;
                m.m[i] = 0.9 * m.m[i] + 0.1 * g;
                m.v[i] = 0.95 * m.v[i] + 0.05 * g * g;
                let (mh, vh) = (m.m[i] / bc1, m.v[i] / bc2);
                m.p[i] -= lrt * (mh / (vh.sqrt() + 1e-8) + wd * m.p[i]);
            }
        }
    }
}

fn train(m: &mut Model, data: &[u16], steps: usize, lr: f64, warmup: usize) -> R<(f64, f64)> {
    let (t, b) = (m.c.seq, m.c.batch);
    let n = data.len();
    if n < t + 2 { return Err("training data is shorter than one window".into()); }
    m.m.fill(0.0);
    m.v.fill(0.0);
    let mut opt = AdamW { lr, warmup, t: 0 };
    let (mut first, mut last) = (0.0, 0.0);
    for s in 0..steps {
        m.g.fill(0.0);
        let mut total = 0.0;
        for bi in 0..b {
            let st = ((s * b + bi) * t) % (n - t - 1);
            total += m.sequence(&data[st..st + t + 1], t, 1.0 / (b * t) as f32).0;
        }
        opt.step(m);
        last = total / (b * t) as f64;
        if s == 0 { first = last; }
    }
    Ok((first, last))
}

fn evaluate(m: &mut Model, data: &[u16], windows: usize) -> R<(f64, f64, usize)> {
    let t = m.c.seq;
    let (mut loss, mut correct, mut used, mut st) = (0.0, 0usize, 0usize, 0usize);
    while st + t < data.len() && used < windows {
        let (l, c) = m.sequence(&data[st..st + t + 1], t, 0.0);
        loss += l;
        correct += c;
        used += 1;
        st += t;
    }
    if used == 0 { return Err("evaluation data is shorter than one window".into()); }
    Ok((loss / (used * t) as f64, correct as f64 / (used * t) as f64, used))
}

// ------------------------------------------------------------------ files
fn read(path: &str) -> R<Vec<u8>> { std::fs::read(path).map_err(|e| format!("can't read {path}: {e}")) }
fn write(path: &str, data: &[u8]) -> R<()> { std::fs::write(path, data).map_err(|e| format!("can't write {path}: {e}")) }

fn read_tok(path: &str, vocab: usize) -> R<Vec<u16>> {
    let raw = read(path)?;
    if raw.len() % 2 != 0 { return Err(format!("{path} has an odd number of bytes; not a .tok file")); }
    let ids: Vec<u16> = raw.chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect();
    if ids.iter().any(|&v| v as usize >= vocab) { return Err(format!("{path} has a token outside the vocabulary")); }
    Ok(ids)
}

fn sha256_hex(msg: &[u8]) -> String {
    const K: [u32; 64] = [
        0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
        0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
        0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
        0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
        0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
        0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
        0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
        0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
    let mut m = msg.to_vec();
    let bits = (msg.len() as u64).wrapping_mul(8);
    m.push(0x80);
    while m.len() % 64 != 56 { m.push(0); }
    m.extend_from_slice(&bits.to_be_bytes());
    let mut hv: [u32; 8] = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
    for blk in m.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 { w[i] = u32::from_be_bytes([blk[4 * i], blk[4 * i + 1], blk[4 * i + 2], blk[4 * i + 3]]); }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let mut s = hv;
        for i in 0..64 {
            let t1 = s[7].wrapping_add(s[4].rotate_right(6) ^ s[4].rotate_right(11) ^ s[4].rotate_right(25))
                .wrapping_add((s[4] & s[5]) ^ (!s[4] & s[6])).wrapping_add(K[i]).wrapping_add(w[i]);
            let t2 = (s[0].rotate_right(2) ^ s[0].rotate_right(13) ^ s[0].rotate_right(22))
                .wrapping_add((s[0] & s[1]) ^ (s[0] & s[2]) ^ (s[1] & s[2]));
            s = [t1.wrapping_add(t2), s[0], s[1], s[2], s[3].wrapping_add(t1), s[4], s[5], s[6]];
        }
        for i in 0..8 { hv[i] = hv[i].wrapping_add(s[i]); }
    }
    hv.iter().fold(String::new(), |mut acc, v| { let _ = write!(acc, "{v:08x}"); acc })
}

/// A small, strict JSON reader for the safetensors header.
#[derive(Debug)]
enum J { Obj(BTreeMap<String, J>), Arr(Vec<J>), Str(String), Num(i64) }

struct Rd<'a> { s: &'a [u8], i: usize }
impl Rd<'_> {
    fn ws(&mut self) { while self.i < self.s.len() && self.s[self.i].is_ascii_whitespace() { self.i += 1; } }
    fn peek(&mut self) -> R<u8> { self.ws(); self.s.get(self.i).copied().ok_or("checkpoint header ends early".into()) }
    fn expect(&mut self, c: u8) -> R<()> { if self.peek()? != c { return Err("checkpoint header is not valid JSON".into()); } self.i += 1; Ok(()) }
    fn value(&mut self, depth: usize) -> R<J> {
        if depth > 16 { return Err("checkpoint header nests too deep".into()); }
        match self.peek()? {
            b'{' => {
                self.i += 1;
                let mut m = BTreeMap::new();
                if self.peek()? == b'}' { self.i += 1; return Ok(J::Obj(m)); }
                loop {
                    let J::Str(k) = self.value(depth + 1)? else { return Err("header key is not a string".into()) };
                    self.expect(b':')?;
                    let v = self.value(depth + 1)?;
                    m.insert(k, v);
                    if self.peek()? == b',' { self.i += 1; continue; }
                    self.expect(b'}')?;
                    return Ok(J::Obj(m));
                }
            }
            b'[' => {
                self.i += 1;
                let mut a = Vec::new();
                if self.peek()? == b']' { self.i += 1; return Ok(J::Arr(a)); }
                loop {
                    a.push(self.value(depth + 1)?);
                    if self.peek()? == b',' { self.i += 1; continue; }
                    self.expect(b']')?;
                    return Ok(J::Arr(a));
                }
            }
            b'"' => {
                self.i += 1;
                let mut out = Vec::new();
                while self.i < self.s.len() && self.s[self.i] != b'"' {
                    if self.s[self.i] == b'\\' { self.i += 1; }
                    if let Some(&c) = self.s.get(self.i) { out.push(c); }
                    self.i += 1;
                }
                self.expect(b'"')?;
                Ok(J::Str(String::from_utf8_lossy(&out).into_owned()))
            }
            _ => {
                let st = self.i;
                if self.s[self.i] == b'-' { self.i += 1; }
                while self.i < self.s.len() && self.s[self.i].is_ascii_digit() { self.i += 1; }
                std::str::from_utf8(&self.s[st..self.i]).ok().and_then(|x| x.parse().ok()).map(J::Num)
                    .ok_or("checkpoint header is not valid JSON".into())
            }
        }
    }
}
fn obj<'a>(j: &'a J, k: &str) -> R<&'a J> {
    match j { J::Obj(m) => m.get(k).ok_or(format!("checkpoint header lacks {k}")), _ => Err("header is not an object".into()) }
}

fn save_ckpt(m: &Model, path: &str, step: usize, parent: &str, role: &str) -> R<()> {
    let c = &m.c;
    let mut h = format!("{{\"__metadata__\":{{\"format\":\"{FORMAT}\",\"vocab\":\"{}\",\"dim\":\"{}\",\"layers\":\"{}\",\
\"heads\":\"{}\",\"ffn\":\"{}\",\"seq\":\"{}\",\"step\":\"{step}\",\"language\":\"rust\",\"parent\":\"{parent}\",\"role\":\"{role}\"}}",
        c.vocab, c.dim, c.layers, c.heads, c.ffn, c.seq);
    for t in &m.lay {
        let shape: Vec<String> = t.shape.iter().map(|s| s.to_string()).collect();
        let _ = write!(h, ",\"{}\":{{\"dtype\":\"F32\",\"shape\":[{}],\"data_offsets\":[{},{}]}}", t.name, shape.join(","), t.at * 4, (t.at + t.n) * 4);
    }
    h.push('}');
    while h.len() % 8 != 0 { h.push(' '); }
    let mut out = Vec::with_capacity(8 + h.len() + m.n() * 4);
    out.extend_from_slice(&(h.len() as u64).to_le_bytes());
    out.extend_from_slice(h.as_bytes());
    for x in &m.p { out.extend_from_slice(&x.to_le_bytes()); }
    write(path, &out)
}

struct Loaded { m: Model, meta: BTreeMap<String, String>, sha: String }

fn load_ckpt(path: &str, train: bool) -> R<Loaded> {
    let raw = read(path)?;
    if raw.len() < 8 { return Err(format!("{path} is too short to be a checkpoint")); }
    let hl = u64::from_le_bytes(raw[..8].try_into().map_err(|_| "bad header")?) as usize;
    if hl > raw.len() - 8 || hl > 1 << 24 { return Err(format!("{path}: header length is wrong")); }
    let hdr = Rd { s: &raw[8..8 + hl], i: 0 }.value(0)?;
    let mut meta = BTreeMap::new();
    if let J::Obj(mm) = obj(&hdr, "__metadata__")? {
        for (k, v) in mm { if let J::Str(s) = v { meta.insert(k.clone(), s.clone()); } }
    }
    if meta.get("format").map(String::as_str) != Some(FORMAT) { return Err(format!("{path} is not a {FORMAT} checkpoint")); }
    let num = |k: &str| -> R<usize> { meta.get(k).and_then(|v| v.parse().ok()).ok_or(format!("{path}: bad {k}")) };
    let mut c = Cfg { vocab: num("vocab")?, dim: num("dim")?, layers: num("layers")?, heads: num("heads")?,
                      ffn: num("ffn")?, seq: num("seq")?, batch: 1 };
    if c.vocab < 2 || c.vocab > 65536 || c.dim < 2 || c.layers < 1 || c.heads < 1 || c.dim % c.heads != 0
        || (c.dim / c.heads) % 2 != 0 || c.ffn < 1 || c.seq < 1 {
        return Err(format!("{path}: checkpoint sizes are not valid"));
    }
    if let Some(p) = presets().iter().find(|p| Cfg { batch: p.1.batch, ..c } == p.1) { c.batch = p.1.batch; }
    let mut m = Model::new(c, train);
    for t in &m.lay {
        let e = obj(&hdr, &t.name)?;
        let okd = matches!(obj(e, "dtype")?, J::Str(s) if s == "F32");
        let oks = matches!(obj(e, "shape")?, J::Arr(a) if a.len() == t.shape.len()
            && a.iter().zip(&t.shape).all(|(x, &y)| matches!(x, J::Num(v) if *v == y as i64)));
        let oko = matches!(obj(e, "data_offsets")?, J::Arr(a) if a.len() == 2
            && matches!(a[0], J::Num(v) if v == (t.at * 4) as i64) && matches!(a[1], J::Num(v) if v == ((t.at + t.n) * 4) as i64));
        if !(okd && oks && oko) { return Err(format!("{path}: tensor {} has the wrong type, size or place", t.name)); }
    }
    let data = &raw[8 + hl..];
    if data.len() != m.n() * 4 { return Err(format!("{path}: weight data has the wrong length")); }
    for (w, ch) in m.p.iter_mut().zip(data.chunks_exact(4)) {
        *w = f32::from_le_bytes([ch[0], ch[1], ch[2], ch[3]]);
        if !w.is_finite() { return Err(format!("{path}: weights contain NaN or infinity")); }
    }
    Ok(Loaded { m, meta, sha: sha256_hex(&raw) })
}

// ------------------------------------------------------------------ tokenizer
fn apply_merge(ids: &mut Vec<u32>, a: u32, b: u32, id: u32) {
    let (mut w, mut i) = (0, 0);
    while i < ids.len() {
        if i + 1 < ids.len() && ids[i] == a && ids[i + 1] == b { ids[w] = id; i += 2; }
        else { ids[w] = ids[i]; i += 1; }
        w += 1;
    }
    ids.truncate(w);
}
fn bpe_load(path: &str) -> R<Vec<(u32, u32)>> {
    let text = String::from_utf8(read(path)?).map_err(|_| format!("{path} is not text"))?;
    let mut lines = text.lines();
    if lines.next() != Some("dcbpe 1") { return Err(format!("{path} is not a dcbpe 1 tokenizer")); }
    let mut m = Vec::new();
    for line in lines.filter(|l| !l.is_empty()) {
        let v: Vec<u32> = line.split_whitespace().filter_map(|x| x.parse().ok()).collect();
        let lim = 256 + m.len() as u32;
        if v.len() != 2 || v[0] >= lim || v[1] >= lim { return Err(format!("{path}: bad merge line")); }
        m.push((v[0], v[1]));
    }
    Ok(m)
}
fn bpe_encode(text: &[u8], m: &[(u32, u32)]) -> Vec<u32> {
    let mut ids: Vec<u32> = text.iter().map(|&b| b as u32).collect();
    for (n, &(a, b)) in m.iter().enumerate() { apply_merge(&mut ids, a, b, 256 + n as u32); }
    ids
}

// ------------------------------------------------------------------ commands
fn num(x: f64) -> String { format!("{x:.9}") }
fn list(v: &[f64]) -> String { format!("[{}]", v.iter().map(|x| num(*x)).collect::<Vec<_>>().join(",")) }

fn run(cmd: &str, a: &BTreeMap<String, String>) -> R<String> {
    let get = |k: &str| a.get(k).cloned().ok_or(format!("missing: {k}"));
    let opt = |k: &str, d: &str| a.get(k).cloned().unwrap_or_else(|| d.to_string());
    let int = |s: String| s.parse::<usize>().map_err(|_| format!("not a whole number: {s}"));
    let flt = |s: String| s.parse::<f64>().map_err(|_| format!("not a number: {s}"));
    match cmd {
        "train" => {
            let (mut m, parent) = match a.get("init") {
                Some(p) => { let l = load_ckpt(p, true)?; (l.m, l.sha) }
                None => { let mut m = Model::new(preset(&opt("preset", "small"))?, true);
                          m.init(opt("seed", "12345").parse().map_err(|_| "bad seed")?); (m, "none".into()) }
            };
            let data = read_tok(&get("data")?, m.c.vocab)?;
            let ev = read_tok(&get("eval")?, m.c.vocab)?;
            let steps = int(get("steps")?)?;
            if steps < 1 { return Err("steps must be at least 1".into()); }
            let start = m.p.clone();
            let (eb, ab, _) = evaluate(&mut m, &ev, 64)?;
            let t0 = Instant::now();
            let (first, last) = train(&mut m, &data, steps, flt(opt("lr", "0.003"))?, int(opt("warmup", "10"))?)?;
            let ms = t0.elapsed().as_secs_f64() * 1000.0;
            let (ea, aa, _) = evaluate(&mut m, &ev, 64)?;
            save_ckpt(&m, &get("out")?, steps, &parent, &opt("role", "base"))?;
            let delta: f64 = m.p.iter().zip(&start).map(|(x, y)| { let d = *x as f64 - *y as f64; d * d }).sum();
            Ok(format!("{{\"params\":{},\"steps\":{steps},\"loss_first\":{},\"loss_last\":{},\"eval_before\":{},\"eval_after\":{},\
\"acc_before\":{},\"acc_after\":{},\"weight_delta_l2\":{},\"train_ms\":{ms:.3},\"tokens_per_s\":{:.3},\"threads\":{}}}",
                m.n(), num(first), num(last), num(eb), num(ea), num(ab), num(aa), num(delta.sqrt()),
                (steps * m.c.batch * m.c.seq) as f64 / (ms / 1000.0), threads()))
        }
        "eval" => {
            let mut l = load_ckpt(&get("ckpt")?, false)?;
            let data = read_tok(&get("data")?, l.m.c.vocab)?;
            let (loss, acc, used) = evaluate(&mut l.m, &data, int(opt("windows", "64"))?)?;
            Ok(format!("{{\"loss\":{},\"accuracy\":{},\"windows\":{used}}}", num(loss), num(acc)))
        }
        "generate" => {
            let mut m = load_ckpt(&get("ckpt")?, false)?.m;
            let mg = bpe_load(&get("bpe")?)?;
            let mut ids = bpe_encode(get("prompt")?.as_bytes(), &mg);
            let first = ids.len();
            for _ in 0..int(opt("tokens", "16"))? {
                let t = ids.len().min(m.c.seq);
                let mut win: Vec<u16> = ids[ids.len() - t..].iter().map(|&x| x as u16).collect();
                win.push(0);
                m.sequence(&win, t, 0.0);
                ids.push(m.argmax_at(t - 1) as u32);
            }
            let mut tab: Vec<Vec<u8>> = (0..256u32).map(|b| vec![b as u8]).collect();
            for &(x, y) in &mg { let mut v = tab[x as usize].clone(); v.extend_from_slice(&tab[y as usize].clone()); tab.push(v); }
            let mut esc = String::new();
            for &b in ids[first..].iter().flat_map(|&i| tab[i as usize].iter()) {
                match b { b'"' | b'\\' => { esc.push('\\'); esc.push(b as char) }
                          0..=31 => { let _ = write!(esc, "\\u{b:04x}"); }
                          _ => esc.push(b as char) }
            }
            Ok(format!("{{\"text\":\"{esc}\"}}"))
        }
        "continual" => {
            let Loaded { mut m, meta, sha } = load_ckpt(&get("ckpt")?, true)?;
            let tol = flt(opt("tol", "0.02"))?;
            let data = read_tok(&get("data")?, m.c.vocab)?;
            let guards: Vec<Vec<u16>> = get("guards")?.split(',').filter(|s| !s.is_empty())
                .map(|g| read_tok(g, m.c.vocab)).collect::<R<_>>()?;
            let mut before = Vec::new();
            for g in &guards { before.push(evaluate(&mut m, g, 64)?.0); }
            let nb = evaluate(&mut m, &data, 64)?.0;
            let steps = int(get("steps")?)?;
            train(&mut m, &data, steps, flt(opt("lr", "0.003"))?, int(opt("warmup", "10"))?)?;
            let na = evaluate(&mut m, &data, 64)?.0;
            let mut after = Vec::new();
            for g in &guards { after.push(evaluate(&mut m, g, 64)?.0); }
            let ok = na < nb && after.iter().zip(&before).all(|(x, y)| *x <= *y + tol);
            if ok {
                let step: usize = meta.get("step").and_then(|s| s.parse().ok()).unwrap_or(0);
                save_ckpt(&m, &get("out")?, step + steps, &sha, meta.get("role").map(String::as_str).unwrap_or("base"))?;
            }
            Ok(format!("{{\"accepted\":{ok},\"guards_before\":{},\"guards_after\":{},\"new_before\":{},\"new_after\":{}}}",
                list(&before), list(&after), num(nb), num(na)))
        }
        "bench" => {
            let t0 = Instant::now();
            let mut m = Model::new(preset(&opt("preset", "full"))?, true);
            m.init(12345);
            let init_ms = t0.elapsed().as_secs_f64() * 1000.0;
            let t = m.c.seq;
            let ids: Vec<u16> = (0..=t).map(|i| ((i * 7919) % m.c.vocab) as u16).collect();
            let t0 = Instant::now();
            m.sequence(&ids, t, 1.0 / t as f32);
            AdamW { lr: 0.003, warmup: 10, t: 0 }.step(&mut m);
            let ms = t0.elapsed().as_secs_f64() * 1000.0;
            let n = m.n();
            Ok(format!("{{\"params\":{n},\"param_bytes\":{},\"train_state_bytes\":{},\"init_ms\":{init_ms:.3},\
\"step_ms\":{ms:.3},\"tokens_per_s\":{:.3},\"threads\":{}}}", n * 4, n * 16, t as f64 / (ms / 1000.0), threads()))
        }
        "bpe-train" => {
            let text = read(&get("text")?)?;
            let vocab = int(get("vocab")?)?;
            let mut ids: Vec<u32> = text.iter().map(|&b| b as u32).collect();
            let mut mg: Vec<(u32, u32)> = Vec::new();
            while 256 + mg.len() < vocab {
                let mut cnt: BTreeMap<(u32, u32), usize> = BTreeMap::new();
                for w in ids.windows(2) { *cnt.entry((w[0], w[1])).or_default() += 1; }
                // BTreeMap walks pairs in ascending order, so the first maximum is the tie-break winner.
                let best = cnt.iter().fold(None, |acc: Option<(&(u32, u32), &usize)>, kv| match acc {
                    Some(b) if b.1 >= kv.1 => Some(b), _ => Some(kv) });
                let Some((&pair, &c)) = best else { break };
                if c < 2 { break; }
                apply_merge(&mut ids, pair.0, pair.1, 256 + mg.len() as u32);
                mg.push(pair);
            }
            let mut out = String::from("dcbpe 1\n");
            for (x, y) in &mg { let _ = writeln!(out, "{x} {y}"); }
            write(&get("out")?, out.as_bytes())?;
            Ok(format!("{{\"merges\":{},\"vocab\":{},\"sha256\":\"{}\"}}", mg.len(), 256 + mg.len(), sha256_hex(out.as_bytes())))
        }
        "encode" => {
            let ids = bpe_encode(&read(&get("text")?)?, &bpe_load(&get("bpe")?)?);
            let out: Vec<u8> = ids.iter().flat_map(|&x| (x as u16).to_le_bytes()).collect();
            write(&get("out")?, &out)?;
            Ok(format!("{{\"tokens\":{}}}", ids.len()))
        }
        _ => Err(format!("unknown command {cmd}")),
    }
}

fn main() {
    let argv: Vec<String> = std::env::args().collect();
    if argv.len() < 2 {
        eprintln!("usage: starter {{train,eval,generate,continual,bench,bpe-train,encode}} key=value ...");
        std::process::exit(2);
    }
    let mut a = BTreeMap::new();
    for arg in &argv[2..] {
        match arg.split_once('=') {
            Some((k, v)) => { a.insert(k.to_string(), v.to_string()); }
            None => { eprintln!("error: expected key=value, got {arg}"); std::process::exit(1); }
        }
    }
    match run(&argv[1], &a) {
        Ok(line) => println!("{line}"),
        Err(e) => { eprintln!("error: {e}"); std::process::exit(1); }
    }
}
