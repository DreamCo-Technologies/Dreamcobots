import time

n = 160
a = [float(i % 7) for i in range(n * n)]
b = [float(i % 5) for i in range(n * n)]
c = [0.0] * (n * n)
t0 = time.perf_counter_ns()
for i in range(n):
    for k in range(n):
        x = a[i * n + k]
        for j in range(n):
            c[i * n + j] += x * b[k * n + j]
t1 = time.perf_counter_ns()
print(int(sum(c)))
print(t1 - t0)
