#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static long long now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000000000LL + t.tv_nsec;
}
int main(void) {
    size_t n = 160;
    double *a = malloc(n * n * 8), *b = malloc(n * n * 8), *c = calloc(n * n, 8);
    if (!a || !b || !c) return 1;
    for (size_t i = 0; i < n * n; i++) { a[i] = i % 7; b[i] = i % 5; }
    long long t0 = now();
    for (size_t i = 0; i < n; i++)
        for (size_t k = 0; k < n; k++) {
            double x = a[i * n + k];
            for (size_t j = 0; j < n; j++) c[i * n + j] += x * b[k * n + j];
        }
    long long t1 = now();
    double sum = 0;
    for (size_t i = 0; i < n * n; i++) sum += c[i];
    printf("%lld\n%lld\n", (long long)sum, t1 - t0);
    return 0;
}
