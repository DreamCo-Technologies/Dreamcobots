// DreamCo native starter model: the C++ package.
//
// C++'s job in the race is high-performance work. The three matrix kernels are split across
// every CPU core with std::thread, and each output value is still added up by one thread in
// the same order, so the answers match the other languages exactly. Tensors are RAII
// std::vector buffers; the model is a class. A GPU build would replace the three kernels in
// `Kernels`; that is not built yet, and the judge says so rather than guessing.
// See ../SPEC.md. Build: c++ -O2 -std=c++17 -pthread -o starter starter.cpp
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace dc {

using Vec = std::vector<float>;
struct Fail : std::runtime_error { using std::runtime_error::runtime_error; };

struct Cfg { int vocab, dim, layers, heads, ffn, seq, batch; };
const std::map<std::string, Cfg> PRESETS = {{"conf", {300, 32, 2, 4, 48, 16, 2}},
                                            {"small", {512, 64, 2, 4, 176, 64, 8}},
                                            {"full", {32000, 512, 12, 8, 1376, 64, 1}}};
const std::array<const char *, 9> PARTS = {"attn_norm", "wq", "wk", "wv", "wo",
                                           "mlp_norm", "wg", "wu", "wd"};
constexpr const char *FORMAT = "dreamco.starter.v1";

// ----------------------------------------------------------------- layout
struct Tensor { std::string name; std::vector<long long> shape; long long at, n; bool norm; };

std::vector<Tensor> layout(const Cfg &c) {
    std::vector<Tensor> out;
    long long at = 0, d = c.dim, f = c.ffn;
    auto add = [&](std::string name, std::vector<long long> shape, bool norm) {
        long long n = 1;
        for (auto s : shape) n *= s;
        out.push_back({std::move(name), std::move(shape), at, n, norm});
        at += n;
    };
    add("embed", {c.vocab, d}, false);
    for (int l = 0; l < c.layers; l++) {
        std::string p = "layers." + std::to_string(l) + ".";
        add(p + "attn_norm", {d}, true);
        for (auto w : {"wq", "wk", "wv", "wo"}) add(p + w, {d, d}, false);
        add(p + "mlp_norm", {d}, true);
        add(p + "wg", {d, f}, false);
        add(p + "wu", {d, f}, false);
        add(p + "wd", {f, d}, false);
    }
    add("final_norm", {d}, true);
    return out;
}

// ----------------------------------------------------------------- kernels
struct Kernels {
    unsigned threads = std::max(1u, std::thread::hardware_concurrency());

    // Run body(lo, hi) over [0, n), in parallel when the work is big enough to pay for threads.
    void split(int n, long long work, const std::function<void(int, int)> &body) const {
        unsigned k = work < 200000 ? 1u : std::min<unsigned>(threads, (unsigned)n);
        if (k <= 1) { body(0, n); return; }
        std::vector<std::thread> pool;
        int step = (n + (int)k - 1) / (int)k;
        for (int lo = 0; lo < n; lo += step) pool.emplace_back(body, lo, std::min(n, lo + step));
        for (auto &t : pool) t.join();
    }
    // Y = X·W
    void mm(const float *X, int T, int in, const float *W, int out, float *Y) const {
        split(T, (long long)T * in * out, [=](int lo, int hi) {
            for (int t = lo; t < hi; t++) {
                float *y = Y + (size_t)t * out;
                std::fill(y, y + out, 0.0f);
                for (int i = 0; i < in; i++) {
                    float x = X[(size_t)t * in + i];
                    const float *w = W + (size_t)i * out;
                    for (int o = 0; o < out; o++) y[o] += x * w[o];
                }
            }
        });
    }
    // dX (+)= dY·Wᵀ
    void mm_bt(const float *dY, int T, int out, const float *W, int in, float *dX, bool acc) const {
        split(in, (long long)T * in * out, [=](int lo, int hi) {
            for (int t = 0; t < T; t++)
                for (int i = lo; i < hi; i++) {
                    const float *w = W + (size_t)i * out, *dy = dY + (size_t)t * out;
                    float s = 0;
                    for (int o = 0; o < out; o++) s += dy[o] * w[o];
                    float &dst = dX[(size_t)t * in + i];
                    dst = acc ? dst + s : s;
                }
        });
    }
    // dW += Xᵀ·dY
    void mm_at(const float *X, int T, int in, const float *dY, int out, float *dW) const {
        split(in, (long long)T * in * out, [=](int lo, int hi) {
            for (int t = 0; t < T; t++)
                for (int i = lo; i < hi; i++) {
                    float x = X[(size_t)t * in + i];
                    float *w = dW + (size_t)i * out;
                    const float *dy = dY + (size_t)t * out;
                    for (int o = 0; o < out; o++) w[o] += x * dy[o];
                }
        });
    }
};

// ----------------------------------------------------------------- model
class Model {
  public:
    Cfg c;
    std::vector<Tensor> lay;
    long long n;
    Vec p, g, m, v;
    Kernels K;

    Model(const Cfg &cfg, bool train) : c(cfg), lay(layout(cfg)), n(lay.back().at + lay.back().n) {
        p.assign(n, 0.0f);
        if (train) { g.assign(n, 0.0f); m.assign(n, 0.0f); v.assign(n, 0.0f); }
        size_t T = c.seq, d = c.dim, f = c.ffn, H = c.heads, L = c.layers, hs = d / H;
        for (auto *b : {&xin, &h, &q, &k, &vv, &att, &xmid, &h2}) b->assign(L * T * d, 0.0f);
        for (auto *b : {&r1, &r2}) b->assign(L * T, 0.0f);
        for (auto *b : {&a, &bb, &sg, &mm}) b->assign(L * T * f, 0.0f);
        pr.assign(L * H * T * T, 0.0f);
        for (auto *b : {&xf, &hf, &dx, &dh, &dq, &dk, &dv, &datt}) b->assign(T * d, 0.0f);
        rf.assign(T, 0.0f);
        logits.assign(T * c.vocab, 0.0f);
        dlog.assign(T * c.vocab, 0.0f);
        for (auto *b : {&dm, &da, &db}) b->assign(T * f, 0.0f);
        tmp.assign(T * std::max(d, f), 0.0f);
        dp.assign(T, 0.0f);
        cosb.assign(T * hs / 2, 0.0f);
        sinb.assign(T * hs / 2, 0.0f);
        for (size_t t = 0; t < T; t++)
            for (size_t i = 0; i < hs / 2; i++) {
                double ang = (double)t * std::pow(10000.0, -2.0 * (double)i / (double)hs);
                cosb[t * (hs / 2) + i] = (float)std::cos(ang);
                sinb[t * (hs / 2) + i] = (float)std::sin(ang);
            }
    }

    size_t bytes() const {
        size_t s = 0;
        for (auto *b : {&p, &g, &m, &v, &xin, &h, &q, &k, &vv, &att, &xmid, &h2, &r1, &r2, &a, &bb,
                        &sg, &mm, &pr, &xf, &hf, &dx, &dh, &dq, &dk, &dv, &datt, &rf, &logits,
                        &dlog, &dm, &da, &db, &tmp, &dp, &cosb, &sinb})
            s += b->size() * sizeof(float);
        return s;
    }

    void init(uint64_t seed) {
        uint64_t s = seed;
        for (auto &t : lay) {
            float *w = p.data() + t.at;
            if (t.norm) { std::fill(w, w + t.n, 1.0f); continue; }
            bool wd = t.name.size() > 2 && t.name.compare(t.name.size() - 2, 2, "wd") == 0;
            double scale = t.name == "embed" ? 0.1 : 1.0 / std::sqrt((double)(wd ? c.ffn : c.dim));
            for (long long i = 0; i < t.n; i++) {
                s = s * 6364136223846793005ULL + 1442695040888963407ULL;
                double u = (double)(s >> 11) / 9007199254740992.0;
                w[i] = (float)((2.0 * u - 1.0) * scale);
            }
        }
    }

    long long at(int layer, int part) const { return lay[1 + layer * 9 + part].at; }
    long long final_at() const { return lay.back().at; }

    int argmax_at(int t) const {
        const float *z = &logits[(size_t)t * c.vocab];
        return (int)(std::max_element(z, z + c.vocab) - z);
    }

    // One window; returns the loss sum and adds scale*dloss to g when scale > 0.
    double sequence(const uint16_t *ids, int T, float scale, int *correct);

  private:
    Vec xin, r1, h, q, k, vv, pr, att, xmid, r2, h2, a, bb, sg, mm, xf, rf, hf, logits;
    Vec dx, dh, dq, dk, dv, datt, dm, da, db, dlog, dp, tmp, cosb, sinb;

    static void rmsnorm(const float *x, int T, int d, const float *gn, float *y, float *r) {
        for (int t = 0; t < T; t++) {
            float s = 0;
            for (int i = 0; i < d; i++) s += x[t * d + i] * x[t * d + i];
            r[t] = 1.0f / std::sqrt(s / d + 1e-5f);
            for (int i = 0; i < d; i++) y[t * d + i] = x[t * d + i] * r[t] * gn[i];
        }
    }
    static void rmsnorm_back(const float *x, const float *r, int T, int d, const float *gn,
                             const float *dy, float *dg, float *dxo, bool acc) {
        for (int t = 0; t < T; t++) {
            float dot = 0, rt = r[t];
            for (int i = 0; i < d; i++) {
                dg[i] += dy[t * d + i] * x[t * d + i] * rt;
                dot += dy[t * d + i] * gn[i] * x[t * d + i];
            }
            dot /= d;
            for (int i = 0; i < d; i++) {
                float val = rt * dy[t * d + i] * gn[i] - rt * rt * rt * x[t * d + i] * dot;
                dxo[t * d + i] = acc ? dxo[t * d + i] + val : val;
            }
        }
    }
    void rope(float *x, int T, bool back) const {
        int d = c.dim, hs = d / c.heads, half = hs / 2;
        for (int t = 0; t < T; t++)
            for (int hh = 0; hh < c.heads; hh++)
                for (int i = 0; i < half; i++) {
                    float *pa = x + t * d + hh * hs + i, *pb = pa + half;
                    float co = cosb[t * half + i], si = sinb[t * half + i], x0 = *pa, x1 = *pb;
                    if (back) { *pa = x0 * co + x1 * si; *pb = -x0 * si + x1 * co; }
                    else      { *pa = x0 * co - x1 * si; *pb = x0 * si + x1 * co; }
                }
    }
};

double Model::sequence(const uint16_t *ids, int T, float scale, int *correct) {
    int d = c.dim, f = c.ffn, H = c.heads, V = c.vocab, hs = d / H;
    float sc = 1.0f / std::sqrt((float)hs);
    float *x = dx.data(), *P = p.data();
    for (int t = 0; t < T; t++) std::copy_n(P + (size_t)ids[t] * d, d, x + t * d);
    for (int l = 0; l < c.layers; l++) {
        size_t L1 = (size_t)l * T * d, Lf = (size_t)l * T * f, Lp = (size_t)l * H * T * T;
        float *Xin = &xin[L1], *Hn = &h[L1], *Q = &q[L1], *Kk = &k[L1], *Vv = &vv[L1],
              *Att = &att[L1], *Pr = &pr[Lp];
        std::copy_n(x, T * d, Xin);
        rmsnorm(x, T, d, P + at(l, 0), Hn, &r1[(size_t)l * T]);
        K.mm(Hn, T, d, P + at(l, 1), d, Q);
        K.mm(Hn, T, d, P + at(l, 2), d, Kk);
        K.mm(Hn, T, d, P + at(l, 3), d, Vv);
        rope(Q, T, false);
        rope(Kk, T, false);
        std::fill(Att, Att + T * d, 0.0f);
        K.split(H, (long long)H * T * T * hs, [&](int lo, int hi) {
            for (int hh = lo; hh < hi; hh++)
                for (int t = 0; t < T; t++) {
                    float *row = Pr + ((size_t)hh * T + t) * T, mx = -INFINITY, sum = 0;
                    for (int u = 0; u <= t; u++) {
                        float s = 0;
                        for (int i = 0; i < hs; i++) s += Q[t * d + hh * hs + i] * Kk[u * d + hh * hs + i];
                        row[u] = s * sc;
                        mx = std::max(mx, row[u]);
                    }
                    for (int u = 0; u <= t; u++) { row[u] = std::exp(row[u] - mx); sum += row[u]; }
                    for (int u = 0; u < T; u++) row[u] = u <= t ? row[u] / sum : 0.0f;
                    for (int u = 0; u <= t; u++)
                        for (int i = 0; i < hs; i++) Att[t * d + hh * hs + i] += row[u] * Vv[u * d + hh * hs + i];
                }
        });
        K.mm(Att, T, d, P + at(l, 4), d, tmp.data());
        for (int i = 0; i < T * d; i++) x[i] += tmp[i];
        std::copy_n(x, T * d, &xmid[L1]);
        float *H2 = &h2[L1], *A = &a[Lf], *B = &bb[Lf], *S = &sg[Lf], *M = &mm[Lf];
        rmsnorm(x, T, d, P + at(l, 5), H2, &r2[(size_t)l * T]);
        K.mm(H2, T, d, P + at(l, 6), f, A);
        K.mm(H2, T, d, P + at(l, 7), f, B);
        for (int i = 0; i < T * f; i++) { S[i] = 1.0f / (1.0f + std::exp(-A[i])); M[i] = A[i] * S[i] * B[i]; }
        K.mm(M, T, f, P + at(l, 8), d, tmp.data());
        for (int i = 0; i < T * d; i++) x[i] += tmp[i];
    }
    std::copy_n(x, T * d, xf.data());
    rmsnorm(xf.data(), T, d, P + final_at(), hf.data(), rf.data());
    K.mm_bt(hf.data(), T, d, P, V, logits.data(), false);
    double loss = 0;
    int hits = 0;
    for (int t = 0; t < T; t++) {
        float *z = &logits[(size_t)t * V], mx = z[0];
        int best = 0;
        for (int j = 1; j < V; j++) if (z[j] > mx) { mx = z[j]; best = j; }
        float sum = 0;
        for (int j = 0; j < V; j++) sum += std::exp(z[j] - mx);
        int tg = ids[t + 1];
        loss += (double)(std::log(sum) - (z[tg] - mx));
        hits += best == tg;
        if (scale > 0) {
            float *dl = &dlog[(size_t)t * V];
            for (int j = 0; j < V; j++) dl[j] = std::exp(z[j] - mx) / sum;
            dl[tg] -= 1.0f;
            for (int j = 0; j < V; j++) dl[j] *= scale;
        }
    }
    if (correct) *correct = hits;
    if (scale <= 0) return loss;

    float *G = g.data();
    K.mm_at(dlog.data(), T, V, hf.data(), d, G);
    K.mm(dlog.data(), T, V, P, d, dh.data());
    rmsnorm_back(xf.data(), rf.data(), T, d, P + final_at(), dh.data(), G + final_at(), dx.data(), false);
    for (int l = c.layers - 1; l >= 0; l--) {
        size_t L1 = (size_t)l * T * d, Lf = (size_t)l * T * f, Lp = (size_t)l * H * T * T;
        float *H2 = &h2[L1], *A = &a[Lf], *B = &bb[Lf], *S = &sg[Lf], *M = &mm[Lf];
        K.mm_at(M, T, f, dx.data(), d, G + at(l, 8));
        K.mm_bt(dx.data(), T, d, P + at(l, 8), f, dm.data(), false);
        for (int i = 0; i < T * f; i++) {
            da[i] = dm[i] * B[i] * (S[i] * (1.0f + A[i] * (1.0f - S[i])));
            db[i] = dm[i] * A[i] * S[i];
        }
        K.mm_at(H2, T, d, da.data(), f, G + at(l, 6));
        K.mm_at(H2, T, d, db.data(), f, G + at(l, 7));
        K.mm_bt(da.data(), T, f, P + at(l, 6), d, dh.data(), false);
        K.mm_bt(db.data(), T, f, P + at(l, 7), d, dh.data(), true);
        rmsnorm_back(&xmid[L1], &r2[(size_t)l * T], T, d, P + at(l, 5), dh.data(), G + at(l, 5), dx.data(), true);
        float *Hn = &h[L1], *Q = &q[L1], *Kk = &k[L1], *Vv = &vv[L1], *Pr = &pr[Lp];
        K.mm_at(&att[L1], T, d, dx.data(), d, G + at(l, 4));
        K.mm_bt(dx.data(), T, d, P + at(l, 4), d, datt.data(), false);
        std::fill(dq.begin(), dq.end(), 0.0f);
        std::fill(dk.begin(), dk.end(), 0.0f);
        std::fill(dv.begin(), dv.end(), 0.0f);
        // Heads touch separate columns, so they can run on separate threads safely.
        K.split(H, (long long)H * T * T * hs * 3, [&](int lo, int hi) {
            Vec dpl(T);
            for (int hh = lo; hh < hi; hh++) {
                int o = hh * hs;
                for (int t = 0; t < T; t++) {
                    float *row = Pr + ((size_t)hh * T + t) * T, dot = 0;
                    for (int u = 0; u <= t; u++) {
                        float s = 0;
                        for (int i = 0; i < hs; i++) s += datt[t * d + o + i] * Vv[u * d + o + i];
                        dpl[u] = s;
                        dot += row[u] * s;
                        for (int i = 0; i < hs; i++) dv[u * d + o + i] += row[u] * datt[t * d + o + i];
                    }
                    for (int u = 0; u <= t; u++) {
                        float ds = row[u] * (dpl[u] - dot) * sc;
                        for (int i = 0; i < hs; i++) {
                            dq[t * d + o + i] += ds * Kk[u * d + o + i];
                            dk[u * d + o + i] += ds * Q[t * d + o + i];
                        }
                    }
                }
            }
        });
        rope(dq.data(), T, true);
        rope(dk.data(), T, true);
        K.mm_at(Hn, T, d, dq.data(), d, G + at(l, 1));
        K.mm_at(Hn, T, d, dk.data(), d, G + at(l, 2));
        K.mm_at(Hn, T, d, dv.data(), d, G + at(l, 3));
        K.mm_bt(dq.data(), T, d, P + at(l, 1), d, dh.data(), false);
        K.mm_bt(dk.data(), T, d, P + at(l, 2), d, dh.data(), true);
        K.mm_bt(dv.data(), T, d, P + at(l, 3), d, dh.data(), true);
        rmsnorm_back(&xin[L1], &r1[(size_t)l * T], T, d, P + at(l, 0), dh.data(), G + at(l, 0), dx.data(), true);
    }
    for (int t = 0; t < T; t++)
        for (int i = 0; i < d; i++) G[(size_t)ids[t] * d + i] += dx[t * d + i];
    return loss;
}

// ----------------------------------------------------------------- training
struct Trainer {
    Model &M;
    double lr;
    int warmup, t = 0;
    void step() {
        t++;
        double ss = 0;
        for (float x : M.g) ss += (double)x * x;
        float coef = (float)std::min(1.0, 1.0 / (std::sqrt(ss) + 1e-6));
        float bc1 = (float)(1 - std::pow(0.9, t)), bc2 = (float)(1 - std::pow(0.95, t));
        float lrt = (float)(lr * std::min(1.0, (double)t / warmup));
        for (auto &ten : M.lay) {
            float wd = ten.norm ? 0.0f : 0.1f;
            for (long long i = ten.at; i < ten.at + ten.n; i++) {
                float gr = M.g[i] * coef;
                M.m[i] = 0.9f * M.m[i] + 0.1f * gr;
                M.v[i] = 0.95f * M.v[i] + 0.05f * gr * gr;
                float mh = M.m[i] / bc1, vh = M.v[i] / bc2;
                M.p[i] -= lrt * (mh / (std::sqrt(vh) + 1e-8f) + wd * M.p[i]);
            }
        }
    }
};

std::pair<double, double> train(Model &M, const std::vector<uint16_t> &data, int steps, double lr, int warmup) {
    int T = M.c.seq, B = M.c.batch;
    long long n = data.size();
    if (n < T + 2) throw Fail("training data is shorter than one window");
    std::fill(M.m.begin(), M.m.end(), 0.0f);
    std::fill(M.v.begin(), M.v.end(), 0.0f);
    Trainer tr{M, lr, warmup};
    double first = 0, last = 0;
    for (int s = 0; s < steps; s++) {
        std::fill(M.g.begin(), M.g.end(), 0.0f);
        double total = 0;
        for (int b = 0; b < B; b++) {
            long long st = (((long long)s * B + b) * T) % (n - T - 1);
            total += M.sequence(&data[st], T, 1.0f / (B * T), nullptr);
        }
        tr.step();
        last = total / (B * T);
        if (s == 0) first = last;
    }
    return {first, last};
}

struct Score { double loss, acc; int used; };
Score evaluate(Model &M, const std::vector<uint16_t> &data, int windows = 64) {
    int T = M.c.seq, used = 0, correct = 0, count = 0, hits;
    double loss = 0;
    for (long long st = 0; st + T + 1 <= (long long)data.size() && used < windows; st += T, used++) {
        loss += M.sequence(&data[st], T, 0.0f, &hits);
        correct += hits;
        count += T;
    }
    if (!used) throw Fail("evaluation data is shorter than one window");
    return {loss / count, (double)correct / count, used};
}

// ----------------------------------------------------------------- files
std::string read_all(const std::string &path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) throw Fail("can't open " + path);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}
void write_all(const std::string &path, const std::string &data) {
    std::ofstream out(path, std::ios::binary);
    out.write(data.data(), (std::streamsize)data.size());
    if (!out) throw Fail("can't write " + path);
}

std::vector<uint16_t> read_tok(const std::string &path, int vocab) {
    std::string raw = read_all(path);
    if (raw.size() % 2) throw Fail(path + " has an odd number of bytes; not a .tok file");
    std::vector<uint16_t> ids(raw.size() / 2);
    for (size_t i = 0; i < ids.size(); i++) {
        ids[i] = (uint16_t)((unsigned char)raw[2 * i] | ((unsigned char)raw[2 * i + 1] << 8));
        if (ids[i] >= vocab) throw Fail(path + " has a token outside the vocabulary");
    }
    return ids;
}

std::string sha256_hex(const std::string &msg) {
    static const uint32_t K[64] = {
        0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
        0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
        0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
        0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
        0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
        0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
        0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
        0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
    auto ror = [](uint32_t x, int n) { return (x >> n) | (x << (32 - n)); };
    std::string m = msg;
    uint64_t bits = (uint64_t)msg.size() * 8;
    m.push_back((char)0x80);
    while (m.size() % 64 != 56) m.push_back(0);
    for (int i = 7; i >= 0; i--) m.push_back((char)(bits >> (8 * i)));
    uint32_t hv[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    for (size_t blk = 0; blk < m.size(); blk += 64) {
        uint32_t w[64];
        for (int i = 0; i < 16; i++)
            w[i] = ((uint32_t)(unsigned char)m[blk + 4 * i] << 24) | ((uint32_t)(unsigned char)m[blk + 4 * i + 1] << 16) |
                   ((uint32_t)(unsigned char)m[blk + 4 * i + 2] << 8) | (uint32_t)(unsigned char)m[blk + 4 * i + 3];
        for (int i = 16; i < 64; i++)
            w[i] = w[i - 16] + (ror(w[i - 15], 7) ^ ror(w[i - 15], 18) ^ (w[i - 15] >> 3)) + w[i - 7] +
                   (ror(w[i - 2], 17) ^ ror(w[i - 2], 19) ^ (w[i - 2] >> 10));
        uint32_t a = hv[0], b = hv[1], c = hv[2], d = hv[3], e = hv[4], f = hv[5], g = hv[6], h = hv[7];
        for (int i = 0; i < 64; i++) {
            uint32_t t1 = h + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i];
            uint32_t t2 = (ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
            h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        uint32_t add[8] = {a, b, c, d, e, f, g, h};
        for (int i = 0; i < 8; i++) hv[i] += add[i];
    }
    char out[65];
    for (int i = 0; i < 8; i++) std::snprintf(out + i * 8, 9, "%08x", hv[i]);
    return std::string(out, 64);
}

// A small, strict reader for the safetensors header: objects, strings, integers, arrays.
struct Json {
    enum Kind { OBJ, ARR, STR, NUM } kind = NUM;
    std::map<std::string, Json> obj;
    std::vector<Json> arr;
    std::string str;
    long long num = 0;
    const Json &at(const std::string &k) const {
        auto it = obj.find(k);
        if (kind != OBJ || it == obj.end()) throw Fail("checkpoint header lacks " + k);
        return it->second;
    }
};
struct JsonReader {
    const std::string &s;
    size_t i = 0;
    void ws() { while (i < s.size() && std::isspace((unsigned char)s[i])) i++; }
    char peek() { ws(); if (i >= s.size()) throw Fail("checkpoint header ends early"); return s[i]; }
    void expect(char ch) { if (peek() != ch) throw Fail("checkpoint header is not valid JSON"); i++; }
    Json value() {
        Json j;
        char ch = peek();
        if (ch == '{') {
            j.kind = Json::OBJ; i++;
            if (peek() == '}') { i++; return j; }
            while (true) {
                std::string key = value().str;
                expect(':');
                j.obj[key] = value();
                if (peek() == ',') { i++; continue; }
                expect('}');
                return j;
            }
        }
        if (ch == '[') {
            j.kind = Json::ARR; i++;
            if (peek() == ']') { i++; return j; }
            while (true) {
                j.arr.push_back(value());
                if (peek() == ',') { i++; continue; }
                expect(']');
                return j;
            }
        }
        if (ch == '"') {
            j.kind = Json::STR; i++;
            while (i < s.size() && s[i] != '"') {
                if (s[i] == '\\') { i++; if (i >= s.size()) break; }
                j.str.push_back(s[i++]);
            }
            expect('"');
            return j;
        }
        size_t start = i;
        if (s[i] == '-') i++;
        while (i < s.size() && std::isdigit((unsigned char)s[i])) i++;
        if (start == i) throw Fail("checkpoint header is not valid JSON");
        j.num = std::stoll(s.substr(start, i - start));
        return j;
    }
};

const char *preset_batch_name(const Cfg &c) {
    for (auto &kv : PRESETS) {
        const Cfg &p = kv.second;
        if (p.vocab == c.vocab && p.dim == c.dim && p.layers == c.layers && p.heads == c.heads &&
            p.ffn == c.ffn && p.seq == c.seq) return kv.first.c_str();
    }
    return nullptr;
}

void save_ckpt(const Model &M, const std::string &path, long long step, const std::string &parent,
               const std::string &role) {
    const Cfg &c = M.c;
    std::ostringstream h;
    h << "{\"__metadata__\":{\"format\":\"" << FORMAT << "\",\"vocab\":\"" << c.vocab << "\",\"dim\":\"" << c.dim
      << "\",\"layers\":\"" << c.layers << "\",\"heads\":\"" << c.heads << "\",\"ffn\":\"" << c.ffn
      << "\",\"seq\":\"" << c.seq << "\",\"step\":\"" << step << "\",\"language\":\"cpp\",\"parent\":\"" << parent
      << "\",\"role\":\"" << role << "\"}";
    for (auto &t : M.lay) {
        h << ",\"" << t.name << "\":{\"dtype\":\"F32\",\"shape\":[";
        for (size_t i = 0; i < t.shape.size(); i++) h << (i ? "," : "") << t.shape[i];
        h << "],\"data_offsets\":[" << t.at * 4 << "," << (t.at + t.n) * 4 << "]}";
    }
    h << "}";
    std::string hdr = h.str();
    while (hdr.size() % 8) hdr.push_back(' ');
    std::string out(8, '\0');
    for (int i = 0; i < 8; i++) out[i] = (char)((uint64_t)hdr.size() >> (8 * i));
    out += hdr;
    out.reserve(out.size() + M.n * 4);
    for (float x : M.p) {
        uint32_t u;
        std::memcpy(&u, &x, 4);
        for (int j = 0; j < 4; j++) out.push_back((char)(u >> (8 * j)));
    }
    write_all(path, out);
}

struct Loaded { Model M; std::map<std::string, std::string> meta; std::string sha; };

Loaded load_ckpt(const std::string &path, bool train) {
    std::string raw = read_all(path);
    if (raw.size() < 8) throw Fail(path + " is too short to be a checkpoint");
    uint64_t hl = 0;
    for (int i = 7; i >= 0; i--) hl = (hl << 8) | (unsigned char)raw[i];
    if (hl > raw.size() - 8 || hl > (1u << 24)) throw Fail(path + ": header length is wrong");
    std::string hs = raw.substr(8, hl);
    JsonReader rd{hs};
    Json hdr = rd.value();
    std::map<std::string, std::string> meta;
    for (auto &kv : hdr.at("__metadata__").obj) meta[kv.first] = kv.second.str;
    if (meta["format"] != FORMAT) throw Fail(path + " is not a " + FORMAT + " checkpoint");
    auto num = [&](const char *k) {
        try { return std::stoi(meta.at(k)); } catch (...) { throw Fail(path + ": bad " + k); }
    };
    Cfg c{num("vocab"), num("dim"), num("layers"), num("heads"), num("ffn"), num("seq"), 1};
    if (c.vocab < 2 || c.vocab > 65536 || c.dim < 2 || c.layers < 1 || c.heads < 1 || c.dim % c.heads ||
        (c.dim / c.heads) % 2 || c.ffn < 1 || c.seq < 1)
        throw Fail(path + ": checkpoint sizes are not valid");
    if (auto *nm = preset_batch_name(c)) c.batch = PRESETS.at(nm).batch;
    Model M(c, train);
    for (auto &t : M.lay) {
        const Json &e = hdr.at(t.name);
        if (e.at("dtype").str != "F32") throw Fail(path + ": " + t.name + " is not F32");
        const auto &sh = e.at("shape").arr;
        const auto &of = e.at("data_offsets").arr;
        if (sh.size() != t.shape.size() || of.size() != 2 || of[0].num != t.at * 4 || of[1].num != (t.at + t.n) * 4)
            throw Fail(path + ": tensor " + t.name + " has the wrong size or place");
        for (size_t i = 0; i < sh.size(); i++)
            if (sh[i].num != t.shape[i]) throw Fail(path + ": tensor " + t.name + " has the wrong shape");
    }
    if (raw.size() - 8 - hl != (size_t)M.n * 4) throw Fail(path + ": weight data has the wrong length");
    const unsigned char *d = (const unsigned char *)raw.data() + 8 + hl;
    for (long long i = 0; i < M.n; i++) {
        uint32_t u = d[4 * i] | (d[4 * i + 1] << 8) | (d[4 * i + 2] << 16) | ((uint32_t)d[4 * i + 3] << 24);
        std::memcpy(&M.p[i], &u, 4);
        if (!std::isfinite(M.p[i])) throw Fail(path + ": weights contain NaN or infinity");
    }
    return {std::move(M), meta, sha256_hex(raw)};
}

// ----------------------------------------------------------------- tokenizer
using Merges = std::vector<std::pair<int, int>>;

void apply_merge(std::vector<int> &ids, int a, int b, int id) {
    size_t w = 0;
    for (size_t i = 0; i < ids.size(); i++) {
        if (i + 1 < ids.size() && ids[i] == a && ids[i + 1] == b) { ids[w++] = id; i++; }
        else ids[w++] = ids[i];
    }
    ids.resize(w);
}

Merges bpe_load(const std::string &path) {
    std::istringstream in(read_all(path));
    std::string line;
    if (!std::getline(in, line) || line != "dcbpe 1") throw Fail(path + " is not a dcbpe 1 tokenizer");
    Merges m;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream ls(line);
        int a, b;
        if (!(ls >> a >> b) || a < 0 || b < 0 || a >= 256 + (int)m.size() || b >= 256 + (int)m.size())
            throw Fail(path + ": bad merge line");
        m.push_back({a, b});
    }
    return m;
}

std::vector<int> bpe_encode(const std::string &text, const Merges &m) {
    std::vector<int> ids(text.begin(), text.end());
    for (auto &x : ids) x &= 0xff;
    for (size_t i = 0; i < m.size(); i++) apply_merge(ids, m[i].first, m[i].second, 256 + (int)i);
    return ids;
}

// ----------------------------------------------------------------- commands
struct Args {
    std::map<std::string, std::string> kv;
    std::string get(const std::string &k) const {
        auto it = kv.find(k);
        if (it == kv.end()) throw Fail("missing: " + k);
        return it->second;
    }
    std::string get(const std::string &k, const std::string &def) const {
        auto it = kv.find(k);
        return it == kv.end() ? def : it->second;
    }
};

const Cfg &preset(const std::string &n) {
    auto it = PRESETS.find(n);
    if (it == PRESETS.end()) throw Fail("unknown preset " + n);
    return it->second;
}
double now_ms() {
    using namespace std::chrono;
    return duration<double, std::milli>(steady_clock::now().time_since_epoch()).count();
}
std::string num(double x) { char b[64]; std::snprintf(b, sizeof b, "%.9f", x); return b; }

int run(const std::string &cmd, const Args &A) {
    if (cmd == "train") {
        std::string parent = "none";
        std::unique_ptr<Model> Mp;
        if (A.kv.count("init")) {
            auto L = load_ckpt(A.get("init"), true);
            parent = L.sha;
            Mp.reset(new Model(std::move(L.M)));
        } else {
            Mp.reset(new Model(preset(A.get("preset", "small")), true));
            Mp->init(std::stoull(A.get("seed", "12345")));
        }
        Model &M = *Mp;
        auto data = read_tok(A.get("data"), M.c.vocab), ev = read_tok(A.get("eval"), M.c.vocab);
        int steps = std::stoi(A.get("steps"));
        if (steps < 1) throw Fail("steps must be at least 1");
        Vec start = M.p;
        Score before = evaluate(M, ev);
        double t0 = now_ms();
        auto fl = train(M, data, steps, std::stod(A.get("lr", "0.003")), std::stoi(A.get("warmup", "10")));
        double ms = now_ms() - t0;
        Score after = evaluate(M, ev);
        save_ckpt(M, A.get("out"), steps, parent, A.get("role", "base"));
        double delta = 0;
        for (long long i = 0; i < M.n; i++) { double df = (double)M.p[i] - start[i]; delta += df * df; }
        std::printf("{\"params\":%lld,\"steps\":%d,\"loss_first\":%s,\"loss_last\":%s,\"eval_before\":%s,"
                    "\"eval_after\":%s,\"acc_before\":%s,\"acc_after\":%s,\"weight_delta_l2\":%s,"
                    "\"train_ms\":%.3f,\"tokens_per_s\":%.3f,\"threads\":%u}\n",
                    M.n, steps, num(fl.first).c_str(), num(fl.second).c_str(), num(before.loss).c_str(),
                    num(after.loss).c_str(), num(before.acc).c_str(), num(after.acc).c_str(),
                    num(std::sqrt(delta)).c_str(), ms, (double)steps * M.c.batch * M.c.seq / (ms / 1000), M.K.threads);
    } else if (cmd == "eval") {
        auto L = load_ckpt(A.get("ckpt"), false);
        Score s = evaluate(L.M, read_tok(A.get("data"), L.M.c.vocab), std::stoi(A.get("windows", "64")));
        std::printf("{\"loss\":%s,\"accuracy\":%s,\"windows\":%d}\n", num(s.loss).c_str(), num(s.acc).c_str(), s.used);
    } else if (cmd == "generate") {
        auto L = load_ckpt(A.get("ckpt"), false);
        Model &M = L.M;
        Merges mg = bpe_load(A.get("bpe"));
        std::vector<int> ids = bpe_encode(A.get("prompt"), mg);
        size_t first = ids.size();
        int want = std::stoi(A.get("tokens", "16"));
        std::vector<uint16_t> win(M.c.seq + 1);
        for (int s = 0; s < want; s++) {
            int T = std::min<int>((int)ids.size(), M.c.seq);
            for (int i = 0; i < T; i++) win[i] = (uint16_t)ids[ids.size() - T + i];
            win[T] = 0;
            M.sequence(win.data(), T, 0.0f, nullptr);
            ids.push_back(M.argmax_at(T - 1));
        }
        std::vector<std::string> tab(256);
        for (int i = 0; i < 256; i++) tab[i] = std::string(1, (char)i);
        for (auto &pr : mg) tab.push_back(tab[pr.first] + tab[pr.second]);
        std::string text;
        for (size_t i = first; i < ids.size(); i++) text += tab[ids[i]];
        std::string esc;
        for (unsigned char ch : text) {
            if (ch == '"' || ch == '\\') { esc += '\\'; esc += (char)ch; }
            else if (ch < 32) { char b[8]; std::snprintf(b, sizeof b, "\\u%04x", ch); esc += b; }
            else esc += (char)ch;
        }
        std::printf("{\"text\":\"%s\"}\n", esc.c_str());
    } else if (cmd == "continual") {
        auto L = load_ckpt(A.get("ckpt"), true);
        Model &M = L.M;
        double tol = std::stod(A.get("tol", "0.02"));
        auto data = read_tok(A.get("data"), M.c.vocab);
        std::vector<std::vector<uint16_t>> guards;
        std::istringstream gl(A.get("guards"));
        for (std::string g; std::getline(gl, g, ',');) if (!g.empty()) guards.push_back(read_tok(g, M.c.vocab));
        std::vector<double> before, after;
        for (auto &g : guards) before.push_back(evaluate(M, g).loss);
        double nb = evaluate(M, data).loss;
        int steps = std::stoi(A.get("steps"));
        train(M, data, steps, std::stod(A.get("lr", "0.003")), std::stoi(A.get("warmup", "10")));
        double na = evaluate(M, data).loss;
        bool ok = na < nb;
        for (size_t i = 0; i < guards.size(); i++) {
            after.push_back(evaluate(M, guards[i]).loss);
            if (after[i] > before[i] + tol) ok = false;
        }
        long long step = L.meta.count("step") ? std::stoll(L.meta["step"]) : 0;
        if (ok) save_ckpt(M, A.get("out"), step + steps, L.sha, L.meta.count("role") ? L.meta["role"] : "base");
        auto list = [](const std::vector<double> &v) {
            std::string s = "[";
            for (size_t i = 0; i < v.size(); i++) s += (i ? "," : "") + num(v[i]);
            return s + "]";
        };
        std::printf("{\"accepted\":%s,\"guards_before\":%s,\"guards_after\":%s,\"new_before\":%s,\"new_after\":%s}\n",
                    ok ? "true" : "false", list(before).c_str(), list(after).c_str(), num(nb).c_str(), num(na).c_str());
    } else if (cmd == "bench") {
        double t0 = now_ms();
        Model M(preset(A.get("preset", "full")), true);
        M.init(12345);
        double init_ms = now_ms() - t0;
        int T = M.c.seq;
        std::vector<uint16_t> ids(T + 1);
        for (int i = 0; i <= T; i++) ids[i] = (uint16_t)(((long long)i * 7919) % M.c.vocab);
        Trainer tr{M, 0.003, 10};
        t0 = now_ms();
        M.sequence(ids.data(), T, 1.0f / T, nullptr);
        tr.step();
        double ms = now_ms() - t0;
        std::printf("{\"params\":%lld,\"param_bytes\":%lld,\"train_state_bytes\":%lld,\"buffer_bytes\":%zu,"
                    "\"init_ms\":%.3f,\"step_ms\":%.3f,\"tokens_per_s\":%.3f,\"threads\":%u}\n",
                    M.n, M.n * 4, M.n * 16, M.bytes(), init_ms, ms, T / (ms / 1000), M.K.threads);
    } else if (cmd == "bpe-train") {
        std::string text = read_all(A.get("text"));
        int vocab = std::stoi(A.get("vocab"));
        std::vector<int> ids(text.begin(), text.end());
        for (auto &x : ids) x &= 0xff;
        Merges mg;
        while (256 + (int)mg.size() < vocab) {
            std::map<std::pair<int, int>, int> cnt;
            for (size_t i = 0; i + 1 < ids.size(); i++) cnt[{ids[i], ids[i + 1]}]++;
            int best = 0;
            std::pair<int, int> bp{0, 0};
            for (auto &kv : cnt) if (kv.second > best) { best = kv.second; bp = kv.first; }  // map order breaks ties
            if (best < 2) break;
            apply_merge(ids, bp.first, bp.second, 256 + (int)mg.size());
            mg.push_back(bp);
        }
        std::string out = "dcbpe 1\n";
        for (auto &pr : mg) out += std::to_string(pr.first) + " " + std::to_string(pr.second) + "\n";
        write_all(A.get("out"), out);
        std::printf("{\"merges\":%zu,\"vocab\":%zu,\"sha256\":\"%s\"}\n", mg.size(), 256 + mg.size(), sha256_hex(out).c_str());
    } else if (cmd == "encode") {
        auto ids = bpe_encode(read_all(A.get("text")), bpe_load(A.get("bpe")));
        std::string out;
        for (int x : ids) { out.push_back((char)(x & 0xff)); out.push_back((char)(x >> 8)); }
        write_all(A.get("out"), out);
        std::printf("{\"tokens\":%zu}\n", ids.size());
    } else {
        throw Fail("unknown command " + cmd);
    }
    return 0;
}

}  // namespace dc

int main(int argc, char **argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: starter {train,eval,generate,continual,bench,bpe-train,encode} key=value ...\n");
        return 2;
    }
    try {
        dc::Args A;
        for (int i = 2; i < argc; i++) {
            std::string a = argv[i];
            auto eq = a.find('=');
            if (eq == std::string::npos) throw dc::Fail("expected key=value, got " + a);
            A.kv[a.substr(0, eq)] = a.substr(eq + 1);
        }
        return dc::run(argv[1], A);
    } catch (const std::exception &e) {
        std::fprintf(stderr, "error: %s\n", e.what());
        return 1;
    }
}
