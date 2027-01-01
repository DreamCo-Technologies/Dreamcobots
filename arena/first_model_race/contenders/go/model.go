// Go contender: plain slices re-sliced to fixed lengths so the compiler drops bounds checks,
// one allocation up front, and a fast, simple build.
package main

import (
	"fmt"
	"math"
	"os"
	"time"
)

const (
	V      = 32
	C      = 4
	E      = 16
	H      = 128
	B      = 32
	EPOCHS = 2
	SPLIT  = 135000
	IN     = C * E
	LR     = 0.3
)

type model struct {
	emb, w1, b1, w2, b2 []float64
}

var seed uint64 = 12345

func fill(n int, scale float64) []float64 {
	w := make([]float64, n)
	for i := range w {
		seed = seed*6364136223846793005 + 1442695040888963407
		w[i] = (float64(seed>>11)/9007199254740992.0*2 - 1) * scale
	}
	return w
}

// axpy does y += a*x; equal lengths let the compiler remove bounds checks.
func axpy(y []float64, a float64, x []float64) {
	x = x[:len(y)]
	for i := range y {
		y[i] += a * x[i]
	}
}

func dot(a, b []float64) float64 {
	b = b[:len(a)]
	var s0, s1, s2, s3 float64
	for i := 0; i+3 < len(a); i += 4 {
		s0 += a[i] * b[i]
		s1 += a[i+1] * b[i+1]
		s2 += a[i+2] * b[i+2]
		s3 += a[i+3] * b[i+3]
	}
	return (s0 + s1) + (s2 + s3)
}

func forward(m *model, ids []byte, t0, n int, x, h, z []float64) {
	for b := 0; b < n; b++ {
		t := t0 + b
		xb := x[b*IN : (b+1)*IN]
		for j := 0; j < C; j++ {
			r := int(ids[t-C+j]) * E
			copy(xb[j*E:(j+1)*E], m.emb[r:r+E])
		}
		hb := h[b*H : (b+1)*H]
		copy(hb, m.b1)
		for i := 0; i < IN; i++ {
			axpy(hb, xb[i], m.w1[i*H:(i+1)*H])
		}
		for o := range hb {
			hb[o] = math.Tanh(hb[o])
		}
		zb := z[b*V : (b+1)*V]
		copy(zb, m.b2)
		for o := 0; o < H; o++ {
			axpy(zb, hb[o], m.w2[o*V:(o+1)*V])
		}
	}
}

func main() {
	ids, err := os.ReadFile(os.Args[1])
	if err != nil {
		os.Exit(2)
	}
	n := len(ids)
	m := &model{emb: fill(V*E, 1)}
	m.w1 = fill(IN*H, 1/math.Sqrt(IN))
	m.w2 = fill(H*V, 1/math.Sqrt(H))
	m.b1, m.b2 = make([]float64, H), make([]float64, V)

	x, h, z := make([]float64, B*IN), make([]float64, B*H), make([]float64, B*V)
	dh, dx := make([]float64, B*H), make([]float64, B*IN)
	gw1, gw2, gb1, gb2 := make([]float64, IN*H), make([]float64, H*V), make([]float64, H), make([]float64, V)

	start := time.Now()
	steps := (SPLIT - C) / B
	for ep := 0; ep < EPOCHS; ep++ {
		for k := 0; k < steps; k++ {
			tb := C + B*k
			forward(m, ids, tb, B, x, h, z)
			for b := 0; b < B; b++ {
				zb := z[b*V : (b+1)*V]
				mx := zb[0]
				for _, v := range zb[1:] {
					mx = math.Max(mx, v)
				}
				sum := 0.0
				for v := range zb {
					zb[v] = math.Exp(zb[v] - mx)
					sum += zb[v]
				}
				for v := range zb {
					zb[v] /= sum
				}
				zb[ids[tb+b]] -= 1
				for v := range zb {
					zb[v] /= B
				}
			}
			clear(gw1)
			clear(gw2)
			clear(gb1)
			clear(gb2)
			for b := 0; b < B; b++ {
				db, hb, dhb := z[b*V:(b+1)*V], h[b*H:(b+1)*H], dh[b*H:(b+1)*H]
				for o := 0; o < H; o++ {
					dhb[o] = dot(db, m.w2[o*V:(o+1)*V]) * (1 - hb[o]*hb[o])
					axpy(gw2[o*V:(o+1)*V], hb[o], db)
				}
				axpy(gb2, 1, db)
				xb := x[b*IN : (b+1)*IN]
				for i := 0; i < IN; i++ {
					dx[b*IN+i] = dot(dhb, m.w1[i*H:(i+1)*H])
					axpy(gw1[i*H:(i+1)*H], xb[i], dhb)
				}
				axpy(gb1, 1, dhb)
			}
			axpy(m.w2, -LR, gw2)
			axpy(m.b2, -LR, gb2)
			axpy(m.w1, -LR, gw1)
			axpy(m.b1, -LR, gb1)
			for b := 0; b < B; b++ {
				for j := 0; j < C; j++ {
					r := int(ids[tb+b-C+j]) * E
					axpy(m.emb[r:r+E], -LR, dx[b*IN+j*E:b*IN+(j+1)*E])
				}
			}
		}
	}
	total := 0.0
	for t := SPLIT; t < n; t += B {
		cnt := min(B, n-t)
		forward(m, ids, t, cnt, x, h, z)
		for b := 0; b < cnt; b++ {
			zb := z[b*V : (b+1)*V]
			mx := zb[0]
			for _, v := range zb[1:] {
				mx = math.Max(mx, v)
			}
			sum := 0.0
			for _, v := range zb {
				sum += math.Exp(v - mx)
			}
			total += mx + math.Log(sum) - zb[ids[t+b]]
		}
	}
	ms := float64(time.Since(start).Microseconds()) / 1000
	fmt.Printf("{\"holdout_loss\": %.9f, \"train_ms\": %.1f, \"steps\": %d}\n", total/float64(n-SPLIT), ms, steps*EPOCHS)
}
