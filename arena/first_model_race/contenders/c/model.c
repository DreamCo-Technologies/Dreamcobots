/* C contender: flat arrays, restrict pointers, no allocation in the hot loop,
   cache-friendly loop order, built with -O3 -march=native. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { V = 32, C = 4, E = 16, H = 128, B = 32, EPOCHS = 2, SPLIT = 135000, IN = C * E };
static const double LR = 0.3;

static uint64_t s = 12345;
static double next_u(void) {
    s = s * 6364136223846793005ULL + 1442695040888963407ULL;
    return (double)(s >> 11) / 9007199254740992.0;
}
static void fill(double *restrict w, int n, double scale) {
    for (int i = 0; i < n; i++) w[i] = (next_u() * 2 - 1) * scale;
}
static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

static double emb[V * E], w1[IN * H], b1[H], w2[H * V], b2[V];

/* Forward pass for n rows starting at position t0; fills x, h, z. */
static void forward(const uint8_t *restrict ids, int t0, int n, double *restrict x,
                    double *restrict h, double *restrict z) {
    for (int b = 0; b < n; b++) {
        int t = t0 + b;
        for (int j = 0; j < C; j++)
            memcpy(x + b * IN + j * E, emb + ids[t - C + j] * E, E * sizeof(double));
        double *restrict hb = h + b * H;
        memcpy(hb, b1, sizeof b1);
        for (int i = 0; i < IN; i++) {
            double xi = x[b * IN + i];
            const double *restrict wr = w1 + i * H;
            for (int o = 0; o < H; o++) hb[o] += xi * wr[o];
        }
        for (int o = 0; o < H; o++) hb[o] = tanh(hb[o]);
        double *restrict zb = z + b * V;
        memcpy(zb, b2, sizeof b2);
        for (int o = 0; o < H; o++) {
            double ho = hb[o];
            const double *restrict wr = w2 + o * V;
            for (int v = 0; v < V; v++) zb[v] += ho * wr[v];
        }
    }
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *ids = malloc(n);
    if (!ids || fread(ids, 1, n, f) != (size_t)n) return 2;
    fclose(f);

    fill(emb, V * E, 1.0);
    fill(w1, IN * H, 1 / sqrt(IN));
    fill(w2, H * V, 1 / sqrt(H));

    static double x[B * IN], h[B * H], z[B * V], dh[B * H], dx[B * IN];
    static double gw1[IN * H], gw2[H * V], gb1[H], gb2[V];
    double t0 = now_ms();
    int steps = (SPLIT - C) / B;
    for (int ep = 0; ep < EPOCHS; ep++)
        for (int k = 0; k < steps; k++) {
            int tb = C + B * k;
            forward(ids, tb, B, x, h, z);
            for (int b = 0; b < B; b++) { /* softmax -> d = (p - onehot) / B, kept in z */
                double *zb = z + b * V, m = zb[0], sum = 0;
                for (int v = 1; v < V; v++) if (zb[v] > m) m = zb[v];
                for (int v = 0; v < V; v++) sum += (zb[v] = exp(zb[v] - m));
                for (int v = 0; v < V; v++) zb[v] /= sum;
                zb[ids[tb + b]] -= 1;
                for (int v = 0; v < V; v++) zb[v] /= B;
            }
            memset(gw2, 0, sizeof gw2); memset(gb2, 0, sizeof gb2);
            memset(gw1, 0, sizeof gw1); memset(gb1, 0, sizeof gb1);
            for (int b = 0; b < B; b++) {
                const double *db = z + b * V, *hb = h + b * H;
                double *dhb = dh + b * H;
                for (int o = 0; o < H; o++) {
                    const double *wr = w2 + o * V;
                    double *gr = gw2 + o * V, acc = 0;
                    for (int v = 0; v < V; v++) { acc += db[v] * wr[v]; gr[v] += hb[o] * db[v]; }
                    dhb[o] = acc * (1 - hb[o] * hb[o]);
                }
                for (int v = 0; v < V; v++) gb2[v] += db[v];
                for (int i = 0; i < IN; i++) {
                    const double *wr = w1 + i * H;
                    double *gr = gw1 + i * H, xi = x[b * IN + i], acc = 0;
                    for (int o = 0; o < H; o++) { acc += dhb[o] * wr[o]; gr[o] += xi * dhb[o]; }
                    dx[b * IN + i] = acc;
                }
                for (int o = 0; o < H; o++) gb1[o] += dhb[o];
            }
            for (int i = 0; i < H * V; i++) w2[i] -= LR * gw2[i];
            for (int i = 0; i < V; i++) b2[i] -= LR * gb2[i];
            for (int i = 0; i < IN * H; i++) w1[i] -= LR * gw1[i];
            for (int i = 0; i < H; i++) b1[i] -= LR * gb1[i];
            for (int b = 0; b < B; b++)
                for (int j = 0; j < C; j++) {
                    double *er = emb + ids[tb + b - C + j] * E;
                    for (int e = 0; e < E; e++) er[e] -= LR * dx[b * IN + j * E + e];
                }
        }
    double total = 0;
    for (int t = SPLIT; t < n; t += B) {
        int m = n - t < B ? (int)(n - t) : B;
        forward(ids, t, m, x, h, z);
        for (int b = 0; b < m; b++) {
            double *zb = z + b * V, mx = zb[0], sum = 0;
            for (int v = 1; v < V; v++) if (zb[v] > mx) mx = zb[v];
            for (int v = 0; v < V; v++) sum += exp(zb[v] - mx);
            total += mx + log(sum) - zb[ids[t + b]];
        }
    }
    printf("{\"holdout_loss\": %.9f, \"train_ms\": %.1f, \"steps\": %d}\n",
           total / (n - SPLIT), now_ms() - t0, steps * EPOCHS);
    free(ids);
    return 0;
}
