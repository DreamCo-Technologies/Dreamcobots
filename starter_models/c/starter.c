/* DreamCo native starter model: the C package.
 *
 * C's job in the race is embedded and low-memory work. Everything the model needs is worked
 * out from its sizes and taken in ONE allocation before training starts; nothing is allocated
 * while it trains, so the memory need is exact and known in advance (`bench` prints it).
 * Only the C standard library and libm are used, and files are read byte by byte, so it also
 * runs on big-endian machines. See ../SPEC.md for the contract.
 *
 * Build: cc -O2 -std=c11 -o starter starter.c -lm
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define FORMAT "dreamco.starter.v1"

typedef struct { int vocab, dim, layers, heads, ffn, seq, batch; } Cfg;

static const char *PRESET_NAMES[] = {"conf", "small", "full"};
static const Cfg PRESETS[] = {{300, 32, 2, 4, 48, 16, 2},
                              {512, 64, 2, 4, 176, 64, 8},
                              {32000, 512, 12, 8, 1376, 64, 1}};
static const char *PARTS[] = {"attn_norm", "wq", "wk", "wv", "wo", "mlp_norm", "wg", "wu", "wd"};

static void die(const char *msg, const char *arg) {
    fprintf(stderr, "error: %s%s%s\n", msg, arg ? " " : "", arg ? arg : "");
    exit(1);
}

static long long param_count(const Cfg *c) {
    long long V = c->vocab, d = c->dim, L = c->layers, f = c->ffn;
    return V * d + L * (4 * d * d + 3 * d * f + 2 * d) + d;
}

/* Offsets of each tensor in the flat buffer, and its size. part -1 is embed, 9 final_norm. */
static long long part_size(const Cfg *c, int part) {
    long long d = c->dim, f = c->ffn;
    if (part < 0) return (long long)c->vocab * d;
    if (part == 9 || part == 0 || part == 5) return d;
    if (part >= 1 && part <= 4) return d * d;
    return d * f;
}
static long long layer_size(const Cfg *c) {
    long long s = 0;
    for (int p = 0; p < 9; p++) s += part_size(c, p);
    return s;
}
static long long off(const Cfg *c, int layer, int part) {
    long long o = part_size(c, -1) + (long long)layer * layer_size(c);
    for (int p = 0; p < part; p++) o += part_size(c, p);
    return o;
}
static long long final_off(const Cfg *c) { return part_size(c, -1) + c->layers * layer_size(c); }

/* ------------------------------------------------------------------ arena */
typedef struct {
    Cfg c;
    long long n;
    float *p, *g, *m, *v, *start;
    /* per-layer caches, [layers] blocks */
    float *xin, *r1, *h, *q, *k, *vv, *pr, *att, *xmid, *r2, *h2, *a, *b, *sg, *mm;
    float *xf, *rf, *hf, *logits;
    float *dx, *dh, *dq, *dk, *dv, *datt, *dm, *da, *db, *dlog, *dp, *tmp, *cosb, *sinb;
    size_t bytes;
} Model;

static float *take(char **at, size_t count) {
    float *r = (float *)*at;
    *at += count * sizeof(float);
    return r;
}

static void model_alloc(Model *M, const Cfg *c, int train) {
    M->c = *c;
    M->n = param_count(c);
    size_t T = c->seq, d = c->dim, f = c->ffn, H = c->heads, V = c->vocab, L = c->layers;
    size_t hs = d / H;
    size_t per_layer = T * d * 8 + T * 2 + H * T * T + T * f * 4;
    size_t total = (size_t)M->n * (train ? 5 : 1) + L * per_layer + T * d * 2 + T + T * V * 2 +
                   T * d * 6 + T * f * 3 + T * T + T * (f > d ? f : d) + T * (hs / 2) * 2;
    M->bytes = total * sizeof(float);
    char *at = malloc(M->bytes);
    if (!at) die("not enough memory for this model", NULL);
    memset(at, 0, M->bytes);
    M->p = take(&at, M->n);
    if (train) {
        M->g = take(&at, M->n); M->m = take(&at, M->n);
        M->v = take(&at, M->n); M->start = take(&at, M->n);
    }
    M->xin = take(&at, L * T * d); M->r1 = take(&at, L * T); M->h = take(&at, L * T * d);
    M->q = take(&at, L * T * d); M->k = take(&at, L * T * d); M->vv = take(&at, L * T * d);
    M->pr = take(&at, L * H * T * T); M->att = take(&at, L * T * d);
    M->xmid = take(&at, L * T * d); M->r2 = take(&at, L * T); M->h2 = take(&at, L * T * d);
    M->a = take(&at, L * T * f); M->b = take(&at, L * T * f); M->sg = take(&at, L * T * f);
    M->mm = take(&at, L * T * f);
    M->xf = take(&at, T * d); M->rf = take(&at, T); M->hf = take(&at, T * d);
    M->logits = take(&at, T * V); M->dlog = take(&at, T * V);
    M->dx = take(&at, T * d); M->dh = take(&at, T * d); M->dq = take(&at, T * d);
    M->dk = take(&at, T * d); M->dv = take(&at, T * d); M->datt = take(&at, T * d);
    M->dm = take(&at, T * f); M->da = take(&at, T * f); M->db = take(&at, T * f);
    M->dp = take(&at, T * T); M->tmp = take(&at, T * (f > d ? f : d));
    M->cosb = take(&at, T * (hs / 2)); M->sinb = take(&at, T * (hs / 2));
    for (size_t t = 0; t < T; t++)
        for (size_t i = 0; i < hs / 2; i++) {
            double ang = (double)t * pow(10000.0, -2.0 * (double)i / (double)hs);
            M->cosb[t * (hs / 2) + i] = (float)cos(ang);
            M->sinb[t * (hs / 2) + i] = (float)sin(ang);
        }
}

static void init_params(Model *M, uint64_t seed) {
    const Cfg *c = &M->c;
    uint64_t s = seed;
    long long at = 0;
    for (int l = -1; l <= c->layers; l++) {
        int parts = (l < 0 || l == c->layers) ? 1 : 9;
        for (int pi = 0; pi < parts; pi++) {
            int part = l < 0 ? -1 : (l == c->layers ? 9 : pi);
            long long n = part_size(c, part);
            if (part == 0 || part == 5 || part == 9) {
                for (long long i = 0; i < n; i++) M->p[at + i] = 1.0f;
            } else {
                double scale = part < 0 ? 0.1 : 1.0 / sqrt((double)(part == 8 ? c->ffn : c->dim));
                for (long long i = 0; i < n; i++) {
                    s = s * 6364136223846793005ULL + 1442695040888963407ULL;
                    double u = (double)(s >> 11) / 9007199254740992.0;
                    M->p[at + i] = (float)((2.0 * u - 1.0) * scale);
                }
            }
            at += n;
        }
    }
}

/* ------------------------------------------------------------------ kernels */
static void mm(const float *X, int T, int in, const float *W, int out, float *Y) {
    memset(Y, 0, sizeof(float) * (size_t)T * out);
    for (int t = 0; t < T; t++)
        for (int i = 0; i < in; i++) {
            float x = X[(size_t)t * in + i];
            const float *w = W + (size_t)i * out;
            float *y = Y + (size_t)t * out;
            for (int o = 0; o < out; o++) y[o] += x * w[o];
        }
}
/* dX[t][i] (+)= sum_o dY[t][o] W[i][o] */
static void mm_bt(const float *dY, int T, int out, const float *W, int in, float *dX, int acc) {
    for (int t = 0; t < T; t++)
        for (int i = 0; i < in; i++) {
            const float *w = W + (size_t)i * out, *dy = dY + (size_t)t * out;
            float s = 0;
            for (int o = 0; o < out; o++) s += dy[o] * w[o];
            dX[(size_t)t * in + i] = acc ? dX[(size_t)t * in + i] + s : s;
        }
}
/* dW[i][o] += sum_t X[t][i] dY[t][o] */
static void mm_at(const float *X, int T, int in, const float *dY, int out, float *dW) {
    for (int t = 0; t < T; t++)
        for (int i = 0; i < in; i++) {
            float x = X[(size_t)t * in + i];
            float *w = dW + (size_t)i * out;
            const float *dy = dY + (size_t)t * out;
            for (int o = 0; o < out; o++) w[o] += x * dy[o];
        }
}
static void rmsnorm(const float *x, int T, int d, const float *g, float *y, float *r) {
    for (int t = 0; t < T; t++) {
        float s = 0;
        for (int i = 0; i < d; i++) s += x[t * d + i] * x[t * d + i];
        r[t] = 1.0f / sqrtf(s / d + 1e-5f);
        for (int i = 0; i < d; i++) y[t * d + i] = x[t * d + i] * r[t] * g[i];
    }
}
/* dx (+)= back through rmsnorm; dg += */
static void rmsnorm_back(const float *x, const float *r, int T, int d, const float *g,
                         const float *dy, float *dg, float *dx, int acc) {
    for (int t = 0; t < T; t++) {
        float dot = 0, rt = r[t];
        for (int i = 0; i < d; i++) {
            dg[i] += dy[t * d + i] * x[t * d + i] * rt;
            dot += dy[t * d + i] * g[i] * x[t * d + i];
        }
        dot /= d;
        for (int i = 0; i < d; i++) {
            float v = rt * dy[t * d + i] * g[i] - rt * rt * rt * x[t * d + i] * dot;
            dx[t * d + i] = acc ? dx[t * d + i] + v : v;
        }
    }
}
static void rope(Model *M, float *x, int T, int back) {
    int d = M->c.dim, hs = d / M->c.heads, half = hs / 2;
    for (int t = 0; t < T; t++)
        for (int hh = 0; hh < M->c.heads; hh++)
            for (int i = 0; i < half; i++) {
                float *pa = x + t * d + hh * hs + i, *pb = pa + half;
                float c = M->cosb[t * half + i], s = M->sinb[t * half + i], a = *pa, b = *pb;
                if (back) { *pa = a * c + b * s; *pb = -a * s + b * c; }
                else      { *pa = a * c - b * s; *pb = a * s + b * c; }
            }
}

/* One window: ids[0..T] inputs, ids[1..T] targets. Adds scale*dloss to M->g when scale > 0.
   Returns loss sum; *correct gets the argmax hits. */
static double sequence(Model *M, const uint16_t *ids, int T, float scale, int *correct) {
    const Cfg *c = &M->c;
    int d = c->dim, f = c->ffn, H = c->heads, V = c->vocab, hs = d / H;
    float sc = 1.0f / sqrtf((float)hs);
    float *x = M->dx; /* the running residual lives in dx during the forward pass */
    for (int t = 0; t < T; t++) memcpy(x + t * d, M->p + (size_t)ids[t] * d, sizeof(float) * d);
    for (int l = 0; l < c->layers; l++) {
        size_t L1 = (size_t)l * T * d, Lf = (size_t)l * T * f, Lp = (size_t)l * H * T * T;
        float *P = M->p;
        float *xin = M->xin + L1, *h = M->h + L1, *q = M->q + L1, *k = M->k + L1, *v = M->vv + L1;
        float *att = M->att + L1, *pr = M->pr + Lp;
        memcpy(xin, x, sizeof(float) * T * d);
        rmsnorm(x, T, d, P + off(c, l, 0), h, M->r1 + (size_t)l * T);
        mm(h, T, d, P + off(c, l, 1), d, q);
        mm(h, T, d, P + off(c, l, 2), d, k);
        mm(h, T, d, P + off(c, l, 3), d, v);
        rope(M, q, T, 0); rope(M, k, T, 0);
        memset(att, 0, sizeof(float) * T * d);
        for (int hh = 0; hh < H; hh++)
            for (int t = 0; t < T; t++) {
                float *row = pr + ((size_t)hh * T + t) * T, mx = -INFINITY, sum = 0;
                for (int u = 0; u <= t; u++) {
                    float s = 0;
                    for (int i = 0; i < hs; i++) s += q[t * d + hh * hs + i] * k[u * d + hh * hs + i];
                    row[u] = s * sc;
                    if (row[u] > mx) mx = row[u];
                }
                for (int u = 0; u <= t; u++) { row[u] = expf(row[u] - mx); sum += row[u]; }
                for (int u = 0; u < T; u++) row[u] = u <= t ? row[u] / sum : 0.0f;
                for (int u = 0; u <= t; u++)
                    for (int i = 0; i < hs; i++) att[t * d + hh * hs + i] += row[u] * v[u * d + hh * hs + i];
            }
        mm(att, T, d, P + off(c, l, 4), d, M->tmp);
        for (int i = 0; i < T * d; i++) x[i] += M->tmp[i];
        memcpy(M->xmid + L1, x, sizeof(float) * T * d);
        float *h2 = M->h2 + L1, *a = M->a + Lf, *b = M->b + Lf, *sg = M->sg + Lf, *m = M->mm + Lf;
        rmsnorm(x, T, d, P + off(c, l, 5), h2, M->r2 + (size_t)l * T);
        mm(h2, T, d, P + off(c, l, 6), f, a);
        mm(h2, T, d, P + off(c, l, 7), f, b);
        for (int i = 0; i < T * f; i++) { sg[i] = 1.0f / (1.0f + expf(-a[i])); m[i] = a[i] * sg[i] * b[i]; }
        mm(m, T, f, P + off(c, l, 8), d, M->tmp);
        for (int i = 0; i < T * d; i++) x[i] += M->tmp[i];
    }
    memcpy(M->xf, x, sizeof(float) * T * d);
    rmsnorm(M->xf, T, d, M->p + final_off(c), M->hf, M->rf);
    mm_bt(M->hf, T, d, M->p, V, M->logits, 0); /* logits = hf · embedᵀ */
    double loss = 0;
    int hits = 0;
    for (int t = 0; t < T; t++) {
        float *z = M->logits + (size_t)t * V, mx = z[0];
        int best = 0;
        for (int j = 1; j < V; j++) if (z[j] > mx) { mx = z[j]; best = j; }
        float sum = 0;
        for (int j = 0; j < V; j++) sum += expf(z[j] - mx);
        int tg = ids[t + 1];
        loss += (double)(logf(sum) - (z[tg] - mx));
        hits += best == tg;
        if (scale > 0) {
            float *dl = M->dlog + (size_t)t * V;
            for (int j = 0; j < V; j++) dl[j] = expf(z[j] - mx) / sum;
            dl[tg] -= 1.0f;
            for (int j = 0; j < V; j++) dl[j] *= scale;
        }
    }
    if (correct) *correct = hits;
    if (scale <= 0) return loss;

    float *G = M->g, *P = M->p;
    mm_at(M->dlog, T, V, M->hf, d, G);                 /* dembed += dlogᵀ hf */
    mm(M->dlog, T, V, P, d, M->dh);                    /* dhf = dlog · embed */
    rmsnorm_back(M->xf, M->rf, T, d, P + final_off(c), M->dh, G + final_off(c), M->dx, 0);
    for (int l = c->layers - 1; l >= 0; l--) {
        size_t L1 = (size_t)l * T * d, Lf = (size_t)l * T * f, Lp = (size_t)l * H * T * T;
        float *h2 = M->h2 + L1, *a = M->a + Lf, *b = M->b + Lf, *sg = M->sg + Lf, *m = M->mm + Lf;
        mm_at(m, T, f, M->dx, d, G + off(c, l, 8));
        mm_bt(M->dx, T, d, P + off(c, l, 8), f, M->dm, 0);
        for (int i = 0; i < T * f; i++) {
            M->da[i] = M->dm[i] * b[i] * (sg[i] * (1.0f + a[i] * (1.0f - sg[i])));
            M->db[i] = M->dm[i] * a[i] * sg[i];
        }
        mm_at(h2, T, d, M->da, f, G + off(c, l, 6));
        mm_at(h2, T, d, M->db, f, G + off(c, l, 7));
        mm_bt(M->da, T, f, P + off(c, l, 6), d, M->dh, 0);
        mm_bt(M->db, T, f, P + off(c, l, 7), d, M->dh, 1);
        rmsnorm_back(M->xmid + L1, M->r2 + (size_t)l * T, T, d, P + off(c, l, 5), M->dh,
                     G + off(c, l, 5), M->dx, 1);
        float *h = M->h + L1, *q = M->q + L1, *k = M->k + L1, *v = M->vv + L1, *pr = M->pr + Lp;
        mm_at(M->att + L1, T, d, M->dx, d, G + off(c, l, 4));
        mm_bt(M->dx, T, d, P + off(c, l, 4), d, M->datt, 0);
        memset(M->dq, 0, sizeof(float) * T * d);
        memset(M->dk, 0, sizeof(float) * T * d);
        memset(M->dv, 0, sizeof(float) * T * d);
        for (int hh = 0; hh < H; hh++) {
            int o = hh * hs;
            for (int t = 0; t < T; t++) {
                float *row = pr + ((size_t)hh * T + t) * T, *dp = M->dp + (size_t)t * T, dot = 0;
                for (int u = 0; u <= t; u++) {
                    float s = 0;
                    for (int i = 0; i < hs; i++) s += M->datt[t * d + o + i] * v[u * d + o + i];
                    dp[u] = s;
                    dot += row[u] * s;
                    for (int i = 0; i < hs; i++) M->dv[u * d + o + i] += row[u] * M->datt[t * d + o + i];
                }
                for (int u = 0; u <= t; u++) {
                    float ds = row[u] * (dp[u] - dot) * sc;
                    for (int i = 0; i < hs; i++) {
                        M->dq[t * d + o + i] += ds * k[u * d + o + i];
                        M->dk[u * d + o + i] += ds * q[t * d + o + i];
                    }
                }
            }
        }
        rope(M, M->dq, T, 1); rope(M, M->dk, T, 1);
        mm_at(h, T, d, M->dq, d, G + off(c, l, 1));
        mm_at(h, T, d, M->dk, d, G + off(c, l, 2));
        mm_at(h, T, d, M->dv, d, G + off(c, l, 3));
        mm_bt(M->dq, T, d, P + off(c, l, 1), d, M->dh, 0);
        mm_bt(M->dk, T, d, P + off(c, l, 2), d, M->dh, 1);
        mm_bt(M->dv, T, d, P + off(c, l, 3), d, M->dh, 1);
        rmsnorm_back(M->xin + L1, M->r1 + (size_t)l * T, T, d, P + off(c, l, 0), M->dh,
                     G + off(c, l, 0), M->dx, 1);
    }
    for (int t = 0; t < T; t++) {
        float *ge = G + (size_t)ids[t] * d;
        for (int i = 0; i < d; i++) ge[i] += M->dx[t * d + i];
    }
    return loss;
}

/* ------------------------------------------------------------------ training */
static void adamw(Model *M, int t, double lr, int warmup) {
    double ss = 0;
    for (long long i = 0; i < M->n; i++) ss += (double)M->g[i] * M->g[i];
    double norm = sqrt(ss), cl = 1.0 / (norm + 1e-6);
    float coef = (float)(cl < 1.0 ? cl : 1.0);
    float bc1 = (float)(1 - pow(0.9, t)), bc2 = (float)(1 - pow(0.95, t));
    float lrt = (float)(lr * (t < warmup ? (double)t / warmup : 1.0));
    long long e = part_size(&M->c, -1), ls = layer_size(&M->c), fo = final_off(&M->c);
    long long n5 = off(&M->c, 0, 5) - e;
    for (long long i = 0; i < M->n; i++) {
        float g = M->g[i] * coef;
        M->m[i] = 0.9f * M->m[i] + 0.1f * g;
        M->v[i] = 0.95f * M->v[i] + 0.05f * g * g;
        float mh = M->m[i] / bc1, vh = M->v[i] / bc2;
        int norm_gain = i >= fo || (i >= e && ((i - e) % ls < M->c.dim ||
                        ((i - e) % ls >= n5 && (i - e) % ls < n5 + M->c.dim)));
        float wd = norm_gain ? 0.0f : 0.1f;
        M->p[i] -= lrt * (mh / (sqrtf(vh) + 1e-8f) + wd * M->p[i]);
    }
}

static double train(Model *M, const uint16_t *data, long long n, int steps, double lr,
                    int warmup, double *first) {
    int T = M->c.seq, B = M->c.batch;
    if (n < T + 2) die("training data is shorter than one window", NULL);
    double last = 0;
    memset(M->m, 0, sizeof(float) * M->n);
    memset(M->v, 0, sizeof(float) * M->n);
    for (int s = 0; s < steps; s++) {
        memset(M->g, 0, sizeof(float) * M->n);
        double total = 0;
        for (int b = 0; b < B; b++) {
            long long st = (((long long)s * B + b) * T) % (n - T - 1);
            total += sequence(M, data + st, T, 1.0f / (B * T), NULL);
        }
        adamw(M, s + 1, lr, warmup);
        last = total / (B * T);
        if (s == 0 && first) *first = last;
    }
    return last;
}

static double evaluate(Model *M, const uint16_t *data, long long n, int windows, double *acc,
                       int *used) {
    int T = M->c.seq, u = 0, hits, count = 0, correct = 0;
    double loss = 0;
    for (long long st = 0; st + T + 1 <= n && u < windows; st += T, u++) {
        loss += sequence(M, data + st, T, 0.0f, &hits);
        correct += hits;
        count += T;
    }
    if (!u) die("evaluation data is shorter than one window", NULL);
    if (acc) *acc = (double)correct / count;
    if (used) *used = u;
    return loss / count;
}

/* ------------------------------------------------------------------ files */
static unsigned char *read_file(const char *path, long long *len) {
    FILE *fh = fopen(path, "rb");
    if (!fh) die("can't open", path);
    fseek(fh, 0, SEEK_END);
    long sz = ftell(fh);
    fseek(fh, 0, SEEK_SET);
    unsigned char *buf = malloc(sz + 1);
    if (!buf || fread(buf, 1, sz, fh) != (size_t)sz) die("can't read", path);
    fclose(fh);
    buf[sz] = 0;
    *len = sz;
    return buf;
}

static uint16_t *read_tok(const char *path, int vocab, long long *n) {
    long long len;
    unsigned char *raw = read_file(path, &len);
    if (len % 2) die("odd number of bytes, not a .tok file:", path);
    *n = len / 2;
    uint16_t *ids = malloc(sizeof(uint16_t) * (*n + 1));
    for (long long i = 0; i < *n; i++) {
        ids[i] = (uint16_t)(raw[2 * i] | (raw[2 * i + 1] << 8));
        if (ids[i] >= vocab) die("token outside the vocabulary in", path);
    }
    free(raw);
    return ids;
}

/* --- SHA-256 (FIPS 180-4), for the parent hash --- */
static const uint32_t K256[64] = {
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
#define ROR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))
static void sha256_hex(const unsigned char *msg, long long len, char out[65]) {
    uint32_t hv[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    long long total = ((len + 9 + 63) / 64) * 64;
    for (long long blk = 0; blk < total; blk += 64) {
        uint32_t w[64];
        for (int i = 0; i < 16; i++) {
            uint32_t word = 0;
            for (int j = 0; j < 4; j++) {
                long long at = blk + i * 4 + j;
                unsigned char byte;
                if (at < len) byte = msg[at];
                else if (at == len) byte = 0x80;
                else if (at >= total - 8) byte = (unsigned char)(((uint64_t)len * 8) >> (8 * (total - 1 - at)));
                else byte = 0;
                word = (word << 8) | byte;
            }
            w[i] = word;
        }
        for (int i = 16; i < 64; i++) {
            uint32_t s0 = ROR(w[i-15], 7) ^ ROR(w[i-15], 18) ^ (w[i-15] >> 3);
            uint32_t s1 = ROR(w[i-2], 17) ^ ROR(w[i-2], 19) ^ (w[i-2] >> 10);
            w[i] = w[i-16] + s0 + w[i-7] + s1;
        }
        uint32_t a = hv[0], b = hv[1], c = hv[2], d = hv[3], e = hv[4], f = hv[5], g = hv[6], h = hv[7];
        for (int i = 0; i < 64; i++) {
            uint32_t t1 = h + (ROR(e, 6) ^ ROR(e, 11) ^ ROR(e, 25)) + ((e & f) ^ (~e & g)) + K256[i] + w[i];
            uint32_t t2 = (ROR(a, 2) ^ ROR(a, 13) ^ ROR(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
            h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        hv[0] += a; hv[1] += b; hv[2] += c; hv[3] += d; hv[4] += e; hv[5] += f; hv[6] += g; hv[7] += h;
    }
    for (int i = 0; i < 8; i++) sprintf(out + i * 8, "%08x", hv[i]);
}

static void file_sha(const char *path, char out[65]) {
    long long len;
    unsigned char *raw = read_file(path, &len);
    sha256_hex(raw, len, out);
    free(raw);
}

static void tensor_name(const Cfg *c, int idx, char *buf) {
    /* idx 0 embed, then 9 per layer, then final_norm */
    if (idx == 0) strcpy(buf, "embed");
    else if (idx == 1 + 9 * c->layers) strcpy(buf, "final_norm");
    else sprintf(buf, "layers.%d.%s", (idx - 1) / 9, PARTS[(idx - 1) % 9]);
}
static long long tensor_size(const Cfg *c, int idx, long long *r, long long *cc) {
    int part = idx == 0 ? -1 : (idx == 1 + 9 * c->layers ? 9 : (idx - 1) % 9);
    long long n = part_size(c, part);
    *r = part < 0 ? c->vocab : (part == 8 ? c->ffn : c->dim);
    *cc = (part == 0 || part == 5 || part == 9) ? 0 : n / *r;
    return n;
}

static void save_ckpt(Model *M, const char *path, long long step, const char *parent, const char *role) {
    const Cfg *c = &M->c;
    size_t cap = 4096 + (size_t)c->layers * 9 * 128;
    char *hdr = malloc(cap), name[64];
    int len = snprintf(hdr, cap, "{\"__metadata__\":{\"format\":\"%s\",\"vocab\":\"%d\",\"dim\":\"%d\","
        "\"layers\":\"%d\",\"heads\":\"%d\",\"ffn\":\"%d\",\"seq\":\"%d\",\"step\":\"%lld\","
        "\"language\":\"c\",\"parent\":\"%s\",\"role\":\"%s\"}", FORMAT, c->vocab, c->dim,
        c->layers, c->heads, c->ffn, c->seq, step, parent, role);
    long long at = 0, r, cc;
    int count = 2 + 9 * c->layers;
    for (int i = 0; i < count; i++) {
        long long n = tensor_size(c, i, &r, &cc) * 4;
        tensor_name(c, i, name);
        if (cc) len += snprintf(hdr + len, cap - len, ",\"%s\":{\"dtype\":\"F32\",\"shape\":[%lld,%lld],\"data_offsets\":[%lld,%lld]}", name, r, cc, at, at + n);
        else len += snprintf(hdr + len, cap - len, ",\"%s\":{\"dtype\":\"F32\",\"shape\":[%lld],\"data_offsets\":[%lld,%lld]}", name, r, at, at + n);
        at += n;
    }
    len += snprintf(hdr + len, cap - len, "}");
    while (len % 8) hdr[len++] = ' ';
    FILE *fh = fopen(path, "wb");
    if (!fh) die("can't write", path);
    unsigned char lb[8];
    for (int i = 0; i < 8; i++) lb[i] = (unsigned char)((uint64_t)len >> (8 * i));
    fwrite(lb, 1, 8, fh);
    fwrite(hdr, 1, len, fh);
    unsigned char fb[4];
    for (long long i = 0; i < M->n; i++) {
        uint32_t u;
        memcpy(&u, &M->p[i], 4);
        for (int j = 0; j < 4; j++) fb[j] = (unsigned char)(u >> (8 * j));
        fwrite(fb, 1, 4, fh);
    }
    if (fclose(fh)) die("can't finish writing", path);
    free(hdr);
}

/* Find "key" in the header and return the text right after the colon. */
static const char *after_key(const char *hdr, const char *key) {
    char pat[96];
    snprintf(pat, sizeof pat, "\"%s\"", key);
    const char *at = strstr(hdr, pat);
    if (!at) return NULL;
    at += strlen(pat);
    while (*at == ' ') at++;
    return *at == ':' ? at + 1 : NULL;
}
static int meta_int(const char *hdr, const char *key) {
    const char *at = after_key(hdr, key);
    if (!at) die("checkpoint header lacks", key);
    while (*at == ' ' || *at == '"') at++;
    return atoi(at);
}
static void meta_str(const char *hdr, const char *key, char *out, size_t cap) {
    const char *at = after_key(hdr, key);
    out[0] = 0;
    if (!at) return;
    while (*at == ' ') at++;
    if (*at != '"') return;
    at++;
    size_t i = 0;
    while (*at && *at != '"' && i + 1 < cap) out[i++] = *at++;
    out[i] = 0;
}
static int read_ints(const char *at, long long *v, int maxn) {
    int n = 0;
    while (*at && *at != '[') at++;
    if (!*at) return -1;
    at++;
    while (*at && *at != ']') {
        while (*at == ' ' || *at == ',') at++;
        if (*at == ']') break;
        if (n == maxn) return -1;
        v[n++] = strtoll(at, (char **)&at, 10);
    }
    return n;
}

static void load_ckpt(Model *M, const char *path, int train, char *role, long long *step) {
    long long len;
    unsigned char *raw = read_file(path, &len);
    if (len < 8) die("too short to be a checkpoint:", path);
    uint64_t hl = 0;
    for (int i = 7; i >= 0; i--) hl = (hl << 8) | raw[i];
    if (hl > (uint64_t)len - 8 || hl > (1u << 24)) die("bad header length in", path);
    char *hdr = malloc(hl + 1);
    memcpy(hdr, raw + 8, hl);
    hdr[hl] = 0;
    char fmt[64];
    meta_str(hdr, "format", fmt, sizeof fmt);
    if (strcmp(fmt, FORMAT)) die("not a " FORMAT " checkpoint:", path);
    Cfg c = {meta_int(hdr, "vocab"), meta_int(hdr, "dim"), meta_int(hdr, "layers"),
             meta_int(hdr, "heads"), meta_int(hdr, "ffn"), meta_int(hdr, "seq"), 1};
    if (c.vocab < 2 || c.vocab > 65536 || c.dim < 2 || c.layers < 1 || c.heads < 1 ||
        c.dim % c.heads || (c.dim / c.heads) % 2 || c.ffn < 1 || c.seq < 1)
        die("checkpoint sizes are not valid:", path);
    for (int i = 0; i < 3; i++) {
        const Cfg *pr = &PRESETS[i];
        if (pr->vocab == c.vocab && pr->dim == c.dim && pr->layers == c.layers &&
            pr->heads == c.heads && pr->ffn == c.ffn && pr->seq == c.seq) c.batch = pr->batch;
    }
    model_alloc(M, &c, train);
    long long at = 0, r, cc, v[4];
    char name[64];
    for (int i = 0; i < 2 + 9 * c.layers; i++) {
        long long n = tensor_size(&c, i, &r, &cc) * 4;
        tensor_name(&c, i, name);
        char key[80];
        snprintf(key, sizeof key, "%s", name);
        const char *obj = after_key(hdr, key);
        if (!obj) die("checkpoint lacks tensor", name);
        const char *dt = strstr(obj, "\"dtype\""), *sh = strstr(obj, "\"shape\""),
                   *of = strstr(obj, "\"data_offsets\""), *end = strchr(obj, '}');
        if (!dt || !sh || !of || !end || dt > end || sh > end || of > end ||
            !strstr(dt, "\"F32\"") || strstr(dt, "\"F32\"") > end)
            die("bad entry for tensor", name);
        int k = read_ints(sh, v, 4);
        if (k != (cc ? 2 : 1) || v[0] != r || (cc && v[1] != cc)) die("wrong shape for", name);
        if (read_ints(of, v, 4) != 2 || v[0] != at || v[1] != at + n) die("wrong offsets for", name);
        at += n;
    }
    if ((long long)(len - 8 - hl) != at) die("weight data has the wrong length in", path);
    const unsigned char *d = raw + 8 + hl;
    for (long long i = 0; i < M->n; i++) {
        uint32_t u = d[4 * i] | (d[4 * i + 1] << 8) | (d[4 * i + 2] << 16) | ((uint32_t)d[4 * i + 3] << 24);
        memcpy(&M->p[i], &u, 4);
        if (!isfinite(M->p[i])) die("weights contain NaN or infinity in", path);
    }
    if (role) meta_str(hdr, "role", role, 64);
    if (step) { const char *s = after_key(hdr, "step"); *step = s ? meta_int(hdr, "step") : 0; }
    free(hdr);
    free(raw);
}

/* --- BPE --- */
typedef struct { int a, b; } Pair;

static int *bpe_apply(int *ids, long long *n, int a, int b, int id) {
    long long w = 0;
    for (long long i = 0; i < *n; i++) {
        if (i + 1 < *n && ids[i] == a && ids[i + 1] == b) { ids[w++] = id; i++; }
        else ids[w++] = ids[i];
    }
    *n = w;
    return ids;
}

static Pair *bpe_load(const char *path, int *count) {
    long long len;
    char *raw = (char *)read_file(path, &len), *line = strtok(raw, "\n");
    if (!line || strcmp(line, "dcbpe 1")) die("not a dcbpe 1 tokenizer:", path);
    int cap = 1024, n = 0;
    Pair *m = malloc(sizeof(Pair) * cap);
    while ((line = strtok(NULL, "\n"))) {
        int a, b;
        if (sscanf(line, "%d %d", &a, &b) != 2 || a < 0 || b < 0 || a >= 256 + n || b >= 256 + n)
            die("bad merge line in", path);
        if (n == cap) m = realloc(m, sizeof(Pair) * (cap *= 2));
        m[n].a = a; m[n].b = b; n++;
    }
    free(raw);
    *count = n;
    return m;
}

/* ------------------------------------------------------------------ commands */
static int nargs;
static char **args;
static const char *opt(const char *key, const char *def) {
    size_t k = strlen(key);
    for (int i = 0; i < nargs; i++)
        if (!strncmp(args[i], key, k) && args[i][k] == '=') return args[i] + k + 1;
    if (!def) die("missing:", key);
    return def;
}
static const Cfg *preset(const char *name) {
    for (int i = 0; i < 3; i++) if (!strcmp(name, PRESET_NAMES[i])) return &PRESETS[i];
    die("unknown preset", name);
    return NULL;
}
static double now_ms(void) {
    struct timespec ts;
    timespec_get(&ts, TIME_UTC);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static void cmd_train(void) {
    Model M;
    char parent[65] = "none";
    const char *init = opt("init", "");
    if (*init) { load_ckpt(&M, init, 1, NULL, NULL); file_sha(init, parent); }
    else {
        model_alloc(&M, preset(opt("preset", "small")), 1);
        init_params(&M, strtoull(opt("seed", "12345"), NULL, 10));
    }
    long long n, ne;
    uint16_t *data = read_tok(opt("data", NULL), M.c.vocab, &n);
    uint16_t *ev = read_tok(opt("eval", NULL), M.c.vocab, &ne);
    int steps = atoi(opt("steps", NULL));
    if (steps < 1) die("steps must be at least 1", NULL);
    memcpy(M.start, M.p, sizeof(float) * M.n);
    double ab, aa, first = 0;
    double eb = evaluate(&M, ev, ne, 64, &ab, NULL);
    double t0 = now_ms();
    double last = train(&M, data, n, steps, atof(opt("lr", "0.003")), atoi(opt("warmup", "10")), &first);
    double ms = now_ms() - t0;
    double ea = evaluate(&M, ev, ne, 64, &aa, NULL);
    save_ckpt(&M, opt("out", NULL), steps, parent, opt("role", "base"));
    double delta = 0;
    for (long long i = 0; i < M.n; i++) { double df = (double)M.p[i] - M.start[i]; delta += df * df; }
    printf("{\"params\":%lld,\"steps\":%d,\"loss_first\":%.9f,\"loss_last\":%.9f,\"eval_before\":%.9f,"
           "\"eval_after\":%.9f,\"acc_before\":%.9f,\"acc_after\":%.9f,\"weight_delta_l2\":%.9f,"
           "\"train_ms\":%.3f,\"tokens_per_s\":%.3f,\"arena_bytes\":%zu}\n",
           M.n, steps, first, last, eb, ea, ab, aa, sqrt(delta), ms,
           (double)steps * M.c.batch * M.c.seq / (ms / 1000), M.bytes);
}

static void cmd_eval(void) {
    Model M;
    load_ckpt(&M, opt("ckpt", NULL), 0, NULL, NULL);
    long long n;
    uint16_t *data = read_tok(opt("data", NULL), M.c.vocab, &n);
    double acc;
    int used;
    double loss = evaluate(&M, data, n, atoi(opt("windows", "64")), &acc, &used);
    printf("{\"loss\":%.9f,\"accuracy\":%.9f,\"windows\":%d}\n", loss, acc, used);
}

static void cmd_generate(void) {
    Model M;
    load_ckpt(&M, opt("ckpt", NULL), 0, NULL, NULL);
    int nm;
    Pair *mg = bpe_load(opt("bpe", NULL), &nm);
    const char *prompt = opt("prompt", NULL);
    int want = atoi(opt("tokens", "16"));
    long long n = strlen(prompt);
    int *ids = malloc(sizeof(int) * (n + want + 1));
    for (long long i = 0; i < n; i++) ids[i] = (unsigned char)prompt[i];
    for (int i = 0; i < nm; i++) bpe_apply(ids, &n, mg[i].a, mg[i].b, 256 + i);
    long long first = n;
    uint16_t *win = malloc(sizeof(uint16_t) * (M.c.seq + 1));
    for (int s = 0; s < want; s++) {
        int T = n < M.c.seq ? (int)n : M.c.seq;
        for (int i = 0; i < T; i++) win[i] = (uint16_t)ids[n - T + i];
        win[T] = 0;
        sequence(&M, win, T, 0.0f, NULL);
        float *z = M.logits + (size_t)(T - 1) * M.c.vocab;
        int best = 0;
        for (int j = 1; j < M.c.vocab; j++) if (z[j] > z[best]) best = j;
        ids[n++] = best;
    }
    /* decode into a JSON string */
    int total = 256 + nm;
    int *lenb = malloc(sizeof(int) * total);
    unsigned char **tab = malloc(sizeof(char *) * total);
    for (int i = 0; i < 256; i++) { tab[i] = malloc(1); tab[i][0] = (unsigned char)i; lenb[i] = 1; }
    for (int i = 0; i < nm; i++) {
        int a = mg[i].a, b = mg[i].b, id = 256 + i;
        lenb[id] = lenb[a] + lenb[b];
        tab[id] = malloc(lenb[id]);
        memcpy(tab[id], tab[a], lenb[a]);
        memcpy(tab[id] + lenb[a], tab[b], lenb[b]);
    }
    printf("{\"text\":\"");
    for (long long i = first; i < n; i++)
        for (int j = 0; j < lenb[ids[i]]; j++) {
            unsigned char ch = tab[ids[i]][j];
            if (ch == '"' || ch == '\\') printf("\\%c", ch);
            else if (ch < 32) printf("\\u%04x", ch);
            else putchar(ch);
        }
    printf("\"}\n");
}

static void cmd_continual(void) {
    Model M;
    char role[64] = "base", parent[65];
    long long step = 0;
    const char *ck = opt("ckpt", NULL);
    load_ckpt(&M, ck, 1, role, &step);
    file_sha(ck, parent);
    double tol = atof(opt("tol", "0.02"));
    long long n;
    uint16_t *data = read_tok(opt("data", NULL), M.c.vocab, &n);
    const char *gsrc = opt("guards", NULL);
    char *gl = malloc(strlen(gsrc) + 1);
    strcpy(gl, gsrc);
    uint16_t *gs[32];
    long long gn[32];
    int ng = 0;
    for (char *tk = strtok(gl, ","); tk && ng < 32; tk = strtok(NULL, ","))
        gs[ng] = read_tok(tk, M.c.vocab, &gn[ng]), ng++;
    double before[32], after[32];
    for (int i = 0; i < ng; i++) before[i] = evaluate(&M, gs[i], gn[i], 64, NULL, NULL);
    double nb = evaluate(&M, data, n, 64, NULL, NULL);
    int steps = atoi(opt("steps", NULL));
    train(&M, data, n, steps, atof(opt("lr", "0.003")), atoi(opt("warmup", "10")), NULL);
    double na = evaluate(&M, data, n, 64, NULL, NULL);
    int ok = na < nb;
    for (int i = 0; i < ng; i++) {
        after[i] = evaluate(&M, gs[i], gn[i], 64, NULL, NULL);
        if (after[i] > before[i] + tol) ok = 0;
    }
    if (ok) save_ckpt(&M, opt("out", NULL), step + steps, parent, role);
    printf("{\"accepted\":%s,\"guards_before\":[", ok ? "true" : "false");
    for (int i = 0; i < ng; i++) printf("%s%.9f", i ? "," : "", before[i]);
    printf("],\"guards_after\":[");
    for (int i = 0; i < ng; i++) printf("%s%.9f", i ? "," : "", after[i]);
    printf("],\"new_before\":%.9f,\"new_after\":%.9f}\n", nb, na);
}

static void cmd_bench(void) {
    Model M;
    double t0 = now_ms();
    model_alloc(&M, preset(opt("preset", "full")), 1);
    init_params(&M, 12345);
    double init_ms = now_ms() - t0;
    int T = M.c.seq;
    uint16_t *ids = malloc(sizeof(uint16_t) * (T + 1));
    for (int i = 0; i <= T; i++) ids[i] = (uint16_t)(((long long)i * 7919) % M.c.vocab);
    t0 = now_ms();
    memset(M.g, 0, sizeof(float) * M.n);
    sequence(&M, ids, T, 1.0f / T, NULL);
    adamw(&M, 1, 0.003, 10);
    double ms = now_ms() - t0;
    printf("{\"params\":%lld,\"param_bytes\":%lld,\"train_state_bytes\":%lld,\"arena_bytes\":%zu,"
           "\"init_ms\":%.3f,\"step_ms\":%.3f,\"tokens_per_s\":%.3f}\n",
           M.n, M.n * 4, M.n * 16, M.bytes, init_ms, ms, T / (ms / 1000));
}

static void cmd_bpe_train(void) {
    long long len;
    unsigned char *raw = read_file(opt("text", NULL), &len);
    int vocab = atoi(opt("vocab", NULL));
    long long n = len;
    int *ids = malloc(sizeof(int) * (len + 1));
    for (long long i = 0; i < len; i++) ids[i] = raw[i];
    int cap = vocab > 256 ? vocab - 256 : 1, nm = 0;
    Pair *mg = malloc(sizeof(Pair) * cap);
    size_t hsz = 1 << 20;
    uint64_t *keys = malloc(sizeof(uint64_t) * hsz);
    int *cnt = malloc(sizeof(int) * hsz);
    while (256 + nm < vocab) {
        memset(keys, 0xff, sizeof(uint64_t) * hsz);
        int best = 0;
        uint64_t bkey = UINT64_MAX;
        for (long long i = 0; i + 1 < n; i++) {
            uint64_t key = ((uint64_t)ids[i] << 32) | (uint32_t)ids[i + 1];
            size_t h = (size_t)((key * 11400714819323198485ULL) >> 44) & (hsz - 1);
            while (keys[h] != UINT64_MAX && keys[h] != key) h = (h + 1) & (hsz - 1);
            if (keys[h] == UINT64_MAX) { keys[h] = key; cnt[h] = 0; }
            int c = ++cnt[h];
            if (c > best || (c == best && key < bkey)) { best = c; bkey = key; }
        }
        if (best < 2) break;
        mg[nm].a = (int)(bkey >> 32); mg[nm].b = (int)(bkey & 0xffffffff);
        bpe_apply(ids, &n, mg[nm].a, mg[nm].b, 256 + nm);
        nm++;
    }
    size_t tl = 16 + (size_t)nm * 16, w = 0;
    char *text = malloc(tl);
    w += sprintf(text, "dcbpe 1\n");
    for (int i = 0; i < nm; i++) w += sprintf(text + w, "%d %d\n", mg[i].a, mg[i].b);
    FILE *fh = fopen(opt("out", NULL), "wb");
    if (!fh || fwrite(text, 1, w, fh) != w || fclose(fh)) die("can't write tokenizer", NULL);
    char hex[65];
    sha256_hex((unsigned char *)text, (long long)w, hex);
    printf("{\"merges\":%d,\"vocab\":%d,\"sha256\":\"%s\"}\n", nm, 256 + nm, hex);
}

static void cmd_encode(void) {
    int nm;
    Pair *mg = bpe_load(opt("bpe", NULL), &nm);
    long long len;
    unsigned char *raw = read_file(opt("text", NULL), &len);
    long long n = len;
    int *ids = malloc(sizeof(int) * (len + 1));
    for (long long i = 0; i < len; i++) ids[i] = raw[i];
    for (int i = 0; i < nm; i++) bpe_apply(ids, &n, mg[i].a, mg[i].b, 256 + i);
    FILE *fh = fopen(opt("out", NULL), "wb");
    if (!fh) die("can't write", opt("out", NULL));
    for (long long i = 0; i < n; i++) { fputc(ids[i] & 0xff, fh); fputc(ids[i] >> 8, fh); }
    if (fclose(fh)) die("can't finish writing tokens", NULL);
    printf("{\"tokens\":%lld}\n", n);
}

int main(int argc, char **argv) {
    if (argc < 2) die("usage: starter {train,eval,generate,continual,bench,bpe-train,encode} key=value ...", NULL);
    nargs = argc - 2;
    args = argv + 2;
    for (int i = 0; i < nargs; i++) if (!strchr(args[i], '=')) die("expected key=value, got", args[i]);
    const char *c = argv[1];
    if (!strcmp(c, "train")) cmd_train();
    else if (!strcmp(c, "eval")) cmd_eval();
    else if (!strcmp(c, "generate")) cmd_generate();
    else if (!strcmp(c, "continual")) cmd_continual();
    else if (!strcmp(c, "bench")) cmd_bench();
    else if (!strcmp(c, "bpe-train")) cmd_bpe_train();
    else if (!strcmp(c, "encode")) cmd_encode();
    else die("unknown command", c);
    return 0;
}
