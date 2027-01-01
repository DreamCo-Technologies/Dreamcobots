//! Rust contender: fixed-size arrays and slices, iterator zips that remove bounds checks,
//! chunks_exact for the batch, compiled with -C opt-level=3 -C target-cpu=native.
//! Rust does not allow fast-math reordering, so sums use 4 separate accumulators instead.
use std::time::Instant;

const V: usize = 32;
const C: usize = 4;
const E: usize = 16;
const H: usize = 128;
const B: usize = 32;
const EPOCHS: usize = 2;
const SPLIT: usize = 135_000;
const IN: usize = C * E;
const LR: f64 = 0.3;

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 / 9007199254740992.0
    }
    fn fill(&mut self, n: usize, scale: f64) -> Vec<f64> {
        (0..n).map(|_| (self.next() * 2.0 - 1.0) * scale).collect()
    }
}

struct Model {
    emb: Vec<f64>,
    w1: Vec<f64>,
    b1: [f64; H],
    w2: Vec<f64>,
    b2: [f64; V],
}

/// y += a * x, written so LLVM vectorizes it.
#[inline(always)]
fn axpy(y: &mut [f64], a: f64, x: &[f64]) {
    for (yi, xi) in y.iter_mut().zip(x) {
        *yi += a * xi;
    }
}

/// Dot product with 4 accumulators so the CPU can overlap additions.
#[inline(always)]
fn dot(a: &[f64], b: &[f64]) -> f64 {
    let mut acc = [0.0f64; 4];
    for (ca, cb) in a.chunks_exact(4).zip(b.chunks_exact(4)) {
        for k in 0..4 {
            acc[k] += ca[k] * cb[k];
        }
    }
    (acc[0] + acc[1]) + (acc[2] + acc[3])
}

fn forward(m: &Model, ids: &[u8], t0: usize, n: usize, x: &mut [f64], h: &mut [f64], z: &mut [f64]) {
    for b in 0..n {
        let t = t0 + b;
        let xb = &mut x[b * IN..(b + 1) * IN];
        for j in 0..C {
            let row = ids[t - C + j] as usize * E;
            xb[j * E..(j + 1) * E].copy_from_slice(&m.emb[row..row + E]);
        }
        let hb = &mut h[b * H..(b + 1) * H];
        hb.copy_from_slice(&m.b1);
        for (xi, wr) in xb.iter().zip(m.w1.chunks_exact(H)) {
            axpy(hb, *xi, wr);
        }
        hb.iter_mut().for_each(|v| *v = v.tanh());
        let zb = &mut z[b * V..(b + 1) * V];
        zb.copy_from_slice(&m.b2);
        for (ho, wr) in hb.iter().zip(m.w2.chunks_exact(V)) {
            axpy(zb, *ho, wr);
        }
    }
}

fn main() {
    let path = std::env::args().nth(1).expect("corpus path");
    let ids = std::fs::read(path).expect("read corpus");
    let n = ids.len();
    let mut rng = Rng(12345);
    let mut m = Model {
        emb: rng.fill(V * E, 1.0),
        w1: rng.fill(IN * H, 1.0 / (IN as f64).sqrt()),
        b1: [0.0; H],
        w2: rng.fill(H * V, 1.0 / (H as f64).sqrt()),
        b2: [0.0; V],
    };
    let (mut x, mut h, mut z) = (vec![0.0; B * IN], vec![0.0; B * H], vec![0.0; B * V]);
    let (mut dh, mut dx) = (vec![0.0; B * H], vec![0.0; B * IN]);
    let (mut gw1, mut gw2) = (vec![0.0; IN * H], vec![0.0; H * V]);
    let (mut gb1, mut gb2): ([f64; H], [f64; V]);

    let start = Instant::now();
    let steps = (SPLIT - C) / B;
    for _ in 0..EPOCHS {
        for k in 0..steps {
            let tb = C + B * k;
            forward(&m, &ids, tb, B, &mut x, &mut h, &mut z);
            for (b, zb) in z.chunks_exact_mut(V).enumerate() {
                let mx = zb.iter().cloned().fold(f64::MIN, f64::max);
                let mut sum = 0.0;
                for v in zb.iter_mut() {
                    *v = (*v - mx).exp();
                    sum += *v;
                }
                zb.iter_mut().for_each(|v| *v /= sum);
                zb[ids[tb + b] as usize] -= 1.0;
                zb.iter_mut().for_each(|v| *v /= B as f64);
            }
            gw1.fill(0.0);
            gw2.fill(0.0);
            gb1 = [0.0; H];
            gb2 = [0.0; V];
            for b in 0..B {
                let db = &z[b * V..(b + 1) * V];
                let hb = &h[b * H..(b + 1) * H];
                let dhb = &mut dh[b * H..(b + 1) * H];
                for o in 0..H {
                    let wr = &m.w2[o * V..(o + 1) * V];
                    dhb[o] = dot(db, wr) * (1.0 - hb[o] * hb[o]);
                    axpy(&mut gw2[o * V..(o + 1) * V], hb[o], db);
                }
                axpy(&mut gb2, 1.0, db);
                let xb = &x[b * IN..(b + 1) * IN];
                for i in 0..IN {
                    let wr = &m.w1[i * H..(i + 1) * H];
                    dx[b * IN + i] = dot(dhb, wr);
                    axpy(&mut gw1[i * H..(i + 1) * H], xb[i], dhb);
                }
                axpy(&mut gb1, 1.0, dhb);
            }
            axpy(&mut m.w2, -LR, &gw2);
            axpy(&mut m.b2, -LR, &gb2);
            axpy(&mut m.w1, -LR, &gw1);
            axpy(&mut m.b1, -LR, &gb1);
            for b in 0..B {
                for j in 0..C {
                    let row = ids[tb + b - C + j] as usize * E;
                    let g = &dx[b * IN + j * E..b * IN + (j + 1) * E];
                    axpy(&mut m.emb[row..row + E], -LR, g);
                }
            }
        }
    }
    let mut total = 0.0;
    let mut t = SPLIT;
    while t < n {
        let cnt = B.min(n - t);
        forward(&m, &ids, t, cnt, &mut x, &mut h, &mut z);
        for b in 0..cnt {
            let zb = &z[b * V..(b + 1) * V];
            let mx = zb.iter().cloned().fold(f64::MIN, f64::max);
            let sum: f64 = zb.iter().map(|v| (v - mx).exp()).sum();
            total += mx + sum.ln() - zb[ids[t + b] as usize];
        }
        t += B;
    }
    let ms = start.elapsed().as_secs_f64() * 1000.0;
    println!(
        "{{\"holdout_loss\": {:.9}, \"train_ms\": {:.1}, \"steps\": {}}}",
        total / (n - SPLIT) as f64,
        ms,
        steps * EPOCHS
    );
}
