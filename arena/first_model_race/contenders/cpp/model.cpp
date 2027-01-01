// C++ contender: compile-time sizes (constexpr + std::array), zero heap use in the hot
// loop, templates so the compiler can unroll fixed-size loops, -O3 -march=native -ffast-math.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <vector>

namespace {
constexpr int V = 32, C = 4, E = 16, H = 128, B = 32, EPOCHS = 2, SPLIT = 135000, IN = C * E;
constexpr double LR = 0.3;

template <std::size_t N> using Vec = std::array<double, N>;

struct Rng {
    std::uint64_t s = 12345;
    double next() {
        s = s * 6364136223846793005ULL + 1442695040888963407ULL;
        return static_cast<double>(s >> 11) / 9007199254740992.0;
    }
    template <std::size_t N> void fill(Vec<N>& w, double scale) {
        for (auto& v : w) v = (next() * 2 - 1) * scale;
    }
};

struct Model {
    Vec<V * E> emb{};
    Vec<IN * H> w1{};
    Vec<H> b1{};
    Vec<H * V> w2{};
    Vec<V> b2{};
};

struct Batch {
    Vec<B * IN> x{};
    Vec<B * H> h{};
    Vec<B * V> z{};
};

void forward(const Model& m, const std::vector<std::uint8_t>& ids, int t0, int n, Batch& bt) {
    for (int b = 0; b < n; ++b) {
        const int t = t0 + b;
        double* xb = &bt.x[b * IN];
        for (int j = 0; j < C; ++j)
            for (int e = 0; e < E; ++e) xb[j * E + e] = m.emb[ids[t - C + j] * E + e];
        double* hb = &bt.h[b * H];
        for (int o = 0; o < H; ++o) hb[o] = m.b1[o];
        for (int i = 0; i < IN; ++i)
            for (int o = 0; o < H; ++o) hb[o] += xb[i] * m.w1[i * H + o];
        for (int o = 0; o < H; ++o) hb[o] = std::tanh(hb[o]);
        double* zb = &bt.z[b * V];
        for (int v = 0; v < V; ++v) zb[v] = m.b2[v];
        for (int o = 0; o < H; ++o)
            for (int v = 0; v < V; ++v) zb[v] += hb[o] * m.w2[o * V + v];
    }
}
}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    std::ifstream in(argv[1], std::ios::binary);
    if (!in) return 2;
    const std::vector<std::uint8_t> ids{std::istreambuf_iterator<char>(in), {}};
    const int n = static_cast<int>(ids.size());

    static Model m;
    Rng rng;
    rng.fill(m.emb, 1.0);
    rng.fill(m.w1, 1 / std::sqrt(double(IN)));
    rng.fill(m.w2, 1 / std::sqrt(double(H)));

    static Batch bt;
    static Vec<B * H> dh;
    static Vec<B * IN> dx;
    static Model g;
    const auto start = std::chrono::steady_clock::now();
    constexpr int steps = (SPLIT - C) / B;
    for (int ep = 0; ep < EPOCHS; ++ep)
        for (int k = 0; k < steps; ++k) {
            const int tb = C + B * k;
            forward(m, ids, tb, B, bt);
            for (int b = 0; b < B; ++b) {
                double* zb = &bt.z[b * V];
                double mx = zb[0], sum = 0;
                for (int v = 1; v < V; ++v) mx = std::max(mx, zb[v]);
                for (int v = 0; v < V; ++v) sum += (zb[v] = std::exp(zb[v] - mx));
                for (int v = 0; v < V; ++v) zb[v] /= sum;
                zb[ids[tb + b]] -= 1;
                for (int v = 0; v < V; ++v) zb[v] /= B;
            }
            g.w1.fill(0); g.b1.fill(0); g.w2.fill(0); g.b2.fill(0);
            for (int b = 0; b < B; ++b) {
                const double* db = &bt.z[b * V];
                const double* hb = &bt.h[b * H];
                double* dhb = &dh[b * H];
                for (int o = 0; o < H; ++o) {
                    double acc = 0;
                    for (int v = 0; v < V; ++v) {
                        acc += db[v] * m.w2[o * V + v];
                        g.w2[o * V + v] += hb[o] * db[v];
                    }
                    dhb[o] = acc * (1 - hb[o] * hb[o]);
                }
                for (int v = 0; v < V; ++v) g.b2[v] += db[v];
                for (int i = 0; i < IN; ++i) {
                    const double xi = bt.x[b * IN + i];
                    double acc = 0;
                    for (int o = 0; o < H; ++o) {
                        acc += dhb[o] * m.w1[i * H + o];
                        g.w1[i * H + o] += xi * dhb[o];
                    }
                    dx[b * IN + i] = acc;
                }
                for (int o = 0; o < H; ++o) g.b1[o] += dhb[o];
            }
            for (int i = 0; i < H * V; ++i) m.w2[i] -= LR * g.w2[i];
            for (int i = 0; i < V; ++i) m.b2[i] -= LR * g.b2[i];
            for (int i = 0; i < IN * H; ++i) m.w1[i] -= LR * g.w1[i];
            for (int i = 0; i < H; ++i) m.b1[i] -= LR * g.b1[i];
            for (int b = 0; b < B; ++b)
                for (int j = 0; j < C; ++j)
                    for (int e = 0; e < E; ++e)
                        m.emb[ids[tb + b - C + j] * E + e] -= LR * dx[b * IN + j * E + e];
        }
    double total = 0;
    for (int t = SPLIT; t < n; t += B) {
        const int cnt = std::min(B, n - t);
        forward(m, ids, t, cnt, bt);
        for (int b = 0; b < cnt; ++b) {
            const double* zb = &bt.z[b * V];
            double mx = zb[0], sum = 0;
            for (int v = 1; v < V; ++v) mx = std::max(mx, zb[v]);
            for (int v = 0; v < V; ++v) sum += std::exp(zb[v] - mx);
            total += mx + std::log(sum) - zb[ids[t + b]];
        }
    }
    const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
    std::printf("{\"holdout_loss\": %.9f, \"train_ms\": %.1f, \"steps\": %d}\n", total / (n - SPLIT), ms,
                steps * EPOCHS);
    return 0;
}
