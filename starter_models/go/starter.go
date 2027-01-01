// DreamCo native starter model: the Go package.
//
// Go's job in the race is distributed and backend work. The matrix kernels fan out over
// goroutines (each output value still added up by one goroutine, in order, so answers match
// the other languages exactly), and `serve` runs the model as a small HTTP service so other
// DreamCo services can call it: POST /generate {"prompt": "...", "tokens": 8}, GET /health.
// It listens on 127.0.0.1 only unless addr= says otherwise. Standard library only.
// See ../SPEC.md. Build: go build -o starter .
package main

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"net/http"
	"os"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

const format = "dreamco.starter.v1"

var parts = []string{"attn_norm", "wq", "wk", "wv", "wo", "mlp_norm", "wg", "wu", "wd"}

type Cfg struct{ Vocab, Dim, Layers, Heads, FFN, Seq, Batch int }

var presets = map[string]Cfg{
	"conf":  {300, 32, 2, 4, 48, 16, 2},
	"small": {512, 64, 2, 4, 176, 64, 8},
	"full":  {32000, 512, 12, 8, 1376, 64, 1},
}

type Tensor struct {
	Name  string
	Shape []int
	At, N int
	Norm  bool
}

func layout(c Cfg) []Tensor {
	var out []Tensor
	at := 0
	add := func(name string, shape []int, norm bool) {
		n := 1
		for _, s := range shape {
			n *= s
		}
		out = append(out, Tensor{name, shape, at, n, norm})
		at += n
	}
	d, f := c.Dim, c.FFN
	add("embed", []int{c.Vocab, d}, false)
	for l := 0; l < c.Layers; l++ {
		for _, p := range parts {
			shape := []int{d, d}
			switch p {
			case "attn_norm", "mlp_norm":
				shape = []int{d}
			case "wg", "wu":
				shape = []int{d, f}
			case "wd":
				shape = []int{f, d}
			}
			add(fmt.Sprintf("layers.%d.%s", l, p), shape, strings.HasSuffix(p, "norm"))
		}
	}
	add("final_norm", []int{d}, true)
	return out
}

// ---------------------------------------------------------------- kernels
var workers = runtime.NumCPU()

// split runs body(lo, hi) over [0, n) on goroutines when the work is big enough.
func split(n, work int, body func(lo, hi int)) {
	k := workers
	if work < 200000 || k < 2 {
		body(0, n)
		return
	}
	if k > n {
		k = n
	}
	step := (n + k - 1) / k
	var wg sync.WaitGroup
	for lo := 0; lo < n; lo += step {
		hi := lo + step
		if hi > n {
			hi = n
		}
		wg.Add(1)
		go func(lo, hi int) { defer wg.Done(); body(lo, hi) }(lo, hi)
	}
	wg.Wait()
}

func mm(x []float32, T, in int, w []float32, out int, y []float32) {
	split(T, T*in*out, func(lo, hi int) {
		for t := lo; t < hi; t++ {
			yr := y[t*out : (t+1)*out]
			for o := range yr {
				yr[o] = 0
			}
			for i := 0; i < in; i++ {
				xv := x[t*in+i]
				wr := w[i*out : (i+1)*out]
				for o, wv := range wr {
					yr[o] += xv * wv
				}
			}
		}
	})
}

func mmBT(dy []float32, T, out int, w []float32, in int, dx []float32, acc bool) {
	split(T, T*in*out, func(lo, hi int) {
		for t := lo; t < hi; t++ {
			dr := dy[t*out : (t+1)*out]
			for i := 0; i < in; i++ {
				wr := w[i*out : (i+1)*out]
				var s float32
				for o, v := range dr {
					s += v * wr[o]
				}
				if acc {
					dx[t*in+i] += s
				} else {
					dx[t*in+i] = s
				}
			}
		}
	})
}

func mmAT(x []float32, T, in int, dy []float32, out int, dw []float32) {
	split(in, T*in*out, func(lo, hi int) {
		for t := 0; t < T; t++ {
			dr := dy[t*out : (t+1)*out]
			for i := lo; i < hi; i++ {
				xv := x[t*in+i]
				wr := dw[i*out : (i+1)*out]
				for o, g := range dr {
					wr[o] += xv * g
				}
			}
		}
	})
}

func sqrt32(x float32) float32 { return float32(math.Sqrt(float64(x))) }
func exp32(x float32) float32  { return float32(math.Exp(float64(x))) }

func rmsnorm(x []float32, T, d int, g, y, r []float32) {
	for t := 0; t < T; t++ {
		var s float32
		for i := 0; i < d; i++ {
			s += x[t*d+i] * x[t*d+i]
		}
		r[t] = 1 / sqrt32(s/float32(d)+1e-5)
		for i := 0; i < d; i++ {
			y[t*d+i] = x[t*d+i] * r[t] * g[i]
		}
	}
}

func rmsnormBack(x, r []float32, T, d int, g, dy, dg, dx []float32, acc bool) {
	for t := 0; t < T; t++ {
		var dot float32
		rt := r[t]
		for i := 0; i < d; i++ {
			dg[i] += dy[t*d+i] * x[t*d+i] * rt
			dot += dy[t*d+i] * g[i] * x[t*d+i]
		}
		dot /= float32(d)
		for i := 0; i < d; i++ {
			v := rt*dy[t*d+i]*g[i] - rt*rt*rt*x[t*d+i]*dot
			if acc {
				dx[t*d+i] += v
			} else {
				dx[t*d+i] = v
			}
		}
	}
}

// ---------------------------------------------------------------- model
type Cache struct{ xin, r1, h, q, k, v, pr, att, xmid, r2, h2, a, b, sg, m []float32 }

type Model struct {
	C                     Cfg
	Lay                   []Tensor
	P, G, M1, V2          []float32
	cache                 []Cache
	cosb, sinb, logits    []float32
	xf, rf, hf, dlog, tmp []float32
	dx, dh, dq, dk, dv    []float32
	datt, dm, da, db, dp  []float32
	mu                    sync.Mutex // serve handles one request at a time per model
}

func newModel(c Cfg, train bool) *Model {
	lay := layout(c)
	last := lay[len(lay)-1]
	n := last.At + last.N
	T, d, f, H := c.Seq, c.Dim, c.FFN, c.Heads
	hs := d / H
	z := func(k int) []float32 { return make([]float32, k) }
	m := &Model{C: c, Lay: lay, P: z(n)}
	if train {
		m.G, m.M1, m.V2 = z(n), z(n), z(n)
	}
	for l := 0; l < c.Layers; l++ {
		m.cache = append(m.cache, Cache{z(T * d), z(T), z(T * d), z(T * d), z(T * d), z(T * d), z(H * T * T),
			z(T * d), z(T * d), z(T), z(T * d), z(T * f), z(T * f), z(T * f), z(T * f)})
	}
	m.cosb, m.sinb = z(T*hs/2), z(T*hs/2)
	for t := 0; t < T; t++ {
		for i := 0; i < hs/2; i++ {
			ang := float64(t) * math.Pow(10000, -2*float64(i)/float64(hs))
			m.cosb[t*(hs/2)+i] = float32(math.Cos(ang))
			m.sinb[t*(hs/2)+i] = float32(math.Sin(ang))
		}
	}
	mx := d
	if f > d {
		mx = f
	}
	m.logits, m.dlog = z(T*c.Vocab), z(T*c.Vocab)
	m.xf, m.rf, m.hf, m.tmp = z(T*d), z(T), z(T*d), z(T*mx)
	m.dx, m.dh, m.dq, m.dk, m.dv, m.datt = z(T*d), z(T*d), z(T*d), z(T*d), z(T*d), z(T*d)
	m.dm, m.da, m.db, m.dp = z(T*f), z(T*f), z(T*f), z(T)
	return m
}

func (m *Model) init(seed uint64) {
	s := seed
	for _, t := range m.Lay {
		w := m.P[t.At : t.At+t.N]
		if t.Norm {
			for i := range w {
				w[i] = 1
			}
			continue
		}
		scale := 1 / math.Sqrt(float64(m.C.Dim))
		if t.Name == "embed" {
			scale = 0.1
		} else if strings.HasSuffix(t.Name, "wd") {
			scale = 1 / math.Sqrt(float64(m.C.FFN))
		}
		for i := range w {
			s = s*6364136223846793005 + 1442695040888963407
			u := float64(s>>11) / 9007199254740992.0
			w[i] = float32((2*u - 1) * scale)
		}
	}
}

func (m *Model) at(l, part int) int { return m.Lay[1+l*9+part].At }
func (m *Model) finalAt() int       { return m.Lay[len(m.Lay)-1].At }

func (m *Model) rope(x []float32, T int, back bool) {
	d, hs := m.C.Dim, m.C.Dim/m.C.Heads
	half := hs / 2
	for t := 0; t < T; t++ {
		for h := 0; h < m.C.Heads; h++ {
			for i := 0; i < half; i++ {
				ia, ib := t*d+h*hs+i, t*d+h*hs+i+half
				co, si, a, b := m.cosb[t*half+i], m.sinb[t*half+i], x[ia], x[ib]
				if back {
					x[ia], x[ib] = a*co+b*si, -a*si+b*co
				} else {
					x[ia], x[ib] = a*co-b*si, a*si+b*co
				}
			}
		}
	}
}

// sequence runs one window; it adds scale*dloss to G when scale > 0.
func (m *Model) sequence(ids []uint16, T int, scale float32) (float64, int) {
	c := m.C
	d, f, H, V := c.Dim, c.FFN, c.Heads, c.Vocab
	hs := d / H
	sc := 1 / sqrt32(float32(hs))
	x, P := m.dx, m.P
	for t := 0; t < T; t++ {
		copy(x[t*d:(t+1)*d], P[int(ids[t])*d:int(ids[t]+1)*d])
	}
	for l := 0; l < c.Layers; l++ {
		ca := &m.cache[l]
		copy(ca.xin, x[:T*d])
		rmsnorm(x, T, d, P[m.at(l, 0):], ca.h, ca.r1)
		mm(ca.h, T, d, P[m.at(l, 1):], d, ca.q)
		mm(ca.h, T, d, P[m.at(l, 2):], d, ca.k)
		mm(ca.h, T, d, P[m.at(l, 3):], d, ca.v)
		m.rope(ca.q, T, false)
		m.rope(ca.k, T, false)
		for i := 0; i < T*d; i++ {
			ca.att[i] = 0
		}
		split(H, H*T*T*hs, func(lo, hi int) {
			for h := lo; h < hi; h++ {
				for t := 0; t < T; t++ {
					row := ca.pr[(h*T+t)*T : (h*T+t+1)*T]
					mx := float32(math.Inf(-1))
					for u := 0; u <= t; u++ {
						var s float32
						for i := 0; i < hs; i++ {
							s += ca.q[t*d+h*hs+i] * ca.k[u*d+h*hs+i]
						}
						row[u] = s * sc
						if row[u] > mx {
							mx = row[u]
						}
					}
					var sum float32
					for u := 0; u <= t; u++ {
						row[u] = exp32(row[u] - mx)
						sum += row[u]
					}
					for u := 0; u < T; u++ {
						if u <= t {
							row[u] /= sum
						} else {
							row[u] = 0
						}
					}
					for u := 0; u <= t; u++ {
						for i := 0; i < hs; i++ {
							ca.att[t*d+h*hs+i] += row[u] * ca.v[u*d+h*hs+i]
						}
					}
				}
			}
		})
		mm(ca.att, T, d, P[m.at(l, 4):], d, m.tmp)
		for i := 0; i < T*d; i++ {
			x[i] += m.tmp[i]
		}
		copy(ca.xmid, x[:T*d])
		rmsnorm(x, T, d, P[m.at(l, 5):], ca.h2, ca.r2)
		mm(ca.h2, T, d, P[m.at(l, 6):], f, ca.a)
		mm(ca.h2, T, d, P[m.at(l, 7):], f, ca.b)
		for i := 0; i < T*f; i++ {
			ca.sg[i] = 1 / (1 + exp32(-ca.a[i]))
			ca.m[i] = ca.a[i] * ca.sg[i] * ca.b[i]
		}
		mm(ca.m, T, f, P[m.at(l, 8):], d, m.tmp)
		for i := 0; i < T*d; i++ {
			x[i] += m.tmp[i]
		}
	}
	copy(m.xf, x[:T*d])
	rmsnorm(m.xf, T, d, P[m.finalAt():], m.hf, m.rf)
	mmBT(m.hf, T, d, P, V, m.logits, false)
	loss, hits := 0.0, 0
	for t := 0; t < T; t++ {
		z := m.logits[t*V : (t+1)*V]
		mx, best := z[0], 0
		for j := 1; j < V; j++ {
			if z[j] > mx {
				mx, best = z[j], j
			}
		}
		var sum float32
		for _, v := range z {
			sum += exp32(v - mx)
		}
		tg := int(ids[t+1])
		loss += float64(float32(math.Log(float64(sum))) - (z[tg] - mx))
		if best == tg {
			hits++
		}
		if scale > 0 {
			dl := m.dlog[t*V : (t+1)*V]
			for j := range dl {
				dl[j] = exp32(z[j]-mx) / sum
			}
			dl[tg] -= 1
			for j := range dl {
				dl[j] *= scale
			}
		}
	}
	if scale <= 0 {
		return loss, hits
	}

	G := m.G
	mmAT(m.dlog, T, V, m.hf, d, G)
	mm(m.dlog, T, V, P, d, m.dh)
	fa := m.finalAt()
	rmsnormBack(m.xf, m.rf, T, d, P[fa:], m.dh, G[fa:], m.dx, false)
	for l := c.Layers - 1; l >= 0; l-- {
		ca := &m.cache[l]
		mmAT(ca.m, T, f, m.dx, d, G[m.at(l, 8):])
		mmBT(m.dx, T, d, P[m.at(l, 8):], f, m.dm, false)
		for i := 0; i < T*f; i++ {
			m.da[i] = m.dm[i] * ca.b[i] * (ca.sg[i] * (1 + ca.a[i]*(1-ca.sg[i])))
			m.db[i] = m.dm[i] * ca.a[i] * ca.sg[i]
		}
		mmAT(ca.h2, T, d, m.da, f, G[m.at(l, 6):])
		mmAT(ca.h2, T, d, m.db, f, G[m.at(l, 7):])
		mmBT(m.da, T, f, P[m.at(l, 6):], d, m.dh, false)
		mmBT(m.db, T, f, P[m.at(l, 7):], d, m.dh, true)
		rmsnormBack(ca.xmid, ca.r2, T, d, P[m.at(l, 5):], m.dh, G[m.at(l, 5):], m.dx, true)
		mmAT(ca.att, T, d, m.dx, d, G[m.at(l, 4):])
		mmBT(m.dx, T, d, P[m.at(l, 4):], d, m.datt, false)
		for i := 0; i < T*d; i++ {
			m.dq[i], m.dk[i], m.dv[i] = 0, 0, 0
		}
		for h := 0; h < H; h++ {
			o := h * hs
			for t := 0; t < T; t++ {
				row := ca.pr[(h*T+t)*T : (h*T+t+1)*T]
				var dot float32
				for u := 0; u <= t; u++ {
					var s float32
					for i := 0; i < hs; i++ {
						s += m.datt[t*d+o+i] * ca.v[u*d+o+i]
					}
					m.dp[u] = s
					dot += row[u] * s
					for i := 0; i < hs; i++ {
						m.dv[u*d+o+i] += row[u] * m.datt[t*d+o+i]
					}
				}
				for u := 0; u <= t; u++ {
					ds := row[u] * (m.dp[u] - dot) * sc
					for i := 0; i < hs; i++ {
						m.dq[t*d+o+i] += ds * ca.k[u*d+o+i]
						m.dk[u*d+o+i] += ds * ca.q[t*d+o+i]
					}
				}
			}
		}
		m.rope(m.dq, T, true)
		m.rope(m.dk, T, true)
		mmAT(ca.h, T, d, m.dq, d, G[m.at(l, 1):])
		mmAT(ca.h, T, d, m.dk, d, G[m.at(l, 2):])
		mmAT(ca.h, T, d, m.dv, d, G[m.at(l, 3):])
		mmBT(m.dq, T, d, P[m.at(l, 1):], d, m.dh, false)
		mmBT(m.dk, T, d, P[m.at(l, 2):], d, m.dh, true)
		mmBT(m.dv, T, d, P[m.at(l, 3):], d, m.dh, true)
		rmsnormBack(ca.xin, ca.r1, T, d, P[m.at(l, 0):], m.dh, G[m.at(l, 0):], m.dx, true)
	}
	for t := 0; t < T; t++ {
		e := int(ids[t]) * d
		for i := 0; i < d; i++ {
			G[e+i] += m.dx[t*d+i]
		}
	}
	return loss, hits
}

func (m *Model) argmaxAt(t int) int {
	z := m.logits[t*m.C.Vocab : (t+1)*m.C.Vocab]
	best := 0
	for j := 1; j < len(z); j++ {
		if z[j] > z[best] {
			best = j
		}
	}
	return best
}

// ---------------------------------------------------------------- training
func (m *Model) adamw(t int, lr float64, warmup int) {
	ss := 0.0
	for _, g := range m.G {
		ss += float64(g) * float64(g)
	}
	coef := float32(math.Min(1, 1/(math.Sqrt(ss)+1e-6)))
	bc1, bc2 := float32(1-math.Pow(0.9, float64(t))), float32(1-math.Pow(0.95, float64(t)))
	lrt := float32(lr * math.Min(1, float64(t)/float64(warmup)))
	for _, ten := range m.Lay {
		var wd float32 = 0.1
		if ten.Norm {
			wd = 0
		}
		for i := ten.At; i < ten.At+ten.N; i++ {
			g := m.G[i] * coef
			m.M1[i] = 0.9*m.M1[i] + 0.1*g
			m.V2[i] = 0.95*m.V2[i] + 0.05*g*g
			mh, vh := m.M1[i]/bc1, m.V2[i]/bc2
			m.P[i] -= lrt * (mh/(sqrt32(vh)+1e-8) + wd*m.P[i])
		}
	}
}

func (m *Model) train(data []uint16, steps int, lr float64, warmup int) (float64, float64, error) {
	T, B, n := m.C.Seq, m.C.Batch, len(data)
	if n < T+2 {
		return 0, 0, errors.New("training data is shorter than one window")
	}
	for i := range m.M1 {
		m.M1[i], m.V2[i] = 0, 0
	}
	first, last := 0.0, 0.0
	for s := 0; s < steps; s++ {
		for i := range m.G {
			m.G[i] = 0
		}
		total := 0.0
		for b := 0; b < B; b++ {
			st := ((s*B + b) * T) % (n - T - 1)
			l, _ := m.sequence(data[st:st+T+1], T, 1/float32(B*T))
			total += l
		}
		m.adamw(s+1, lr, warmup)
		last = total / float64(B*T)
		if s == 0 {
			first = last
		}
	}
	return first, last, nil
}

func (m *Model) evaluate(data []uint16, windows int) (float64, float64, int, error) {
	T := m.C.Seq
	loss, correct, used := 0.0, 0, 0
	for st := 0; st+T+1 <= len(data) && used < windows; st += T {
		l, c := m.sequence(data[st:st+T+1], T, 0)
		loss += l
		correct += c
		used++
	}
	if used == 0 {
		return 0, 0, 0, errors.New("evaluation data is shorter than one window")
	}
	return loss / float64(used*T), float64(correct) / float64(used*T), used, nil
}

// ---------------------------------------------------------------- files
func readTok(path string, vocab int) ([]uint16, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if len(raw)%2 != 0 {
		return nil, fmt.Errorf("%s has an odd number of bytes; not a .tok file", path)
	}
	ids := make([]uint16, len(raw)/2)
	for i := range ids {
		ids[i] = binary.LittleEndian.Uint16(raw[2*i:])
		if int(ids[i]) >= vocab {
			return nil, fmt.Errorf("%s has a token outside the vocabulary", path)
		}
	}
	return ids, nil
}

func saveCkpt(m *Model, path string, step int, parent, role string) error {
	c := m.C
	var h strings.Builder
	fmt.Fprintf(&h, `{"__metadata__":{"format":"%s","vocab":"%d","dim":"%d","layers":"%d","heads":"%d","ffn":"%d","seq":"%d","step":"%d","language":"go","parent":"%s","role":"%s"}`,
		format, c.Vocab, c.Dim, c.Layers, c.Heads, c.FFN, c.Seq, step, parent, role)
	for _, t := range m.Lay {
		sh := make([]string, len(t.Shape))
		for i, s := range t.Shape {
			sh[i] = strconv.Itoa(s)
		}
		fmt.Fprintf(&h, `,"%s":{"dtype":"F32","shape":[%s],"data_offsets":[%d,%d]}`, t.Name, strings.Join(sh, ","), t.At*4, (t.At+t.N)*4)
	}
	h.WriteString("}")
	hdr := h.String()
	for len(hdr)%8 != 0 {
		hdr += " "
	}
	out := make([]byte, 8, 8+len(hdr)+len(m.P)*4)
	binary.LittleEndian.PutUint64(out, uint64(len(hdr)))
	out = append(out, hdr...)
	var b [4]byte
	for _, x := range m.P {
		binary.LittleEndian.PutUint32(b[:], math.Float32bits(x))
		out = append(out, b[:]...)
	}
	return os.WriteFile(path, out, 0o644)
}

type Loaded struct {
	M    *Model
	Meta map[string]string
	Sha  string
}

func loadCkpt(path string, train bool) (*Loaded, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if len(raw) < 8 {
		return nil, fmt.Errorf("%s is too short to be a checkpoint", path)
	}
	hl := binary.LittleEndian.Uint64(raw)
	if hl > uint64(len(raw)-8) || hl > 1<<24 {
		return nil, fmt.Errorf("%s: header length is wrong", path)
	}
	var hdr map[string]json.RawMessage
	if err := json.Unmarshal(raw[8:8+hl], &hdr); err != nil {
		return nil, fmt.Errorf("%s: bad header: %v", path, err)
	}
	var meta map[string]string
	if err := json.Unmarshal(hdr["__metadata__"], &meta); err != nil || meta["format"] != format {
		return nil, fmt.Errorf("%s is not a %s checkpoint", path, format)
	}
	num := func(k string) int { v, _ := strconv.Atoi(meta[k]); return v }
	c := Cfg{num("vocab"), num("dim"), num("layers"), num("heads"), num("ffn"), num("seq"), 1}
	if c.Vocab < 2 || c.Vocab > 65536 || c.Dim < 2 || c.Layers < 1 || c.Heads < 1 || c.Dim%c.Heads != 0 ||
		(c.Dim/c.Heads)%2 != 0 || c.FFN < 1 || c.Seq < 1 {
		return nil, fmt.Errorf("%s: checkpoint sizes are not valid", path)
	}
	for _, p := range presets {
		q := p
		q.Batch = 1
		if q == c {
			c.Batch = p.Batch
		}
	}
	m := newModel(c, train)
	for _, t := range m.Lay {
		var e struct {
			Dtype   string  `json:"dtype"`
			Shape   []int   `json:"shape"`
			Offsets []int64 `json:"data_offsets"`
		}
		if err := json.Unmarshal(hdr[t.Name], &e); err != nil || e.Dtype != "F32" || len(e.Offsets) != 2 ||
			e.Offsets[0] != int64(t.At*4) || e.Offsets[1] != int64((t.At+t.N)*4) || len(e.Shape) != len(t.Shape) {
			return nil, fmt.Errorf("%s: tensor %s is missing or has the wrong type, size or place", path, t.Name)
		}
		for i := range e.Shape {
			if e.Shape[i] != t.Shape[i] {
				return nil, fmt.Errorf("%s: tensor %s has the wrong shape", path, t.Name)
			}
		}
	}
	data := raw[8+hl:]
	if len(data) != len(m.P)*4 {
		return nil, fmt.Errorf("%s: weight data has the wrong length", path)
	}
	for i := range m.P {
		m.P[i] = math.Float32frombits(binary.LittleEndian.Uint32(data[4*i:]))
		if math.IsNaN(float64(m.P[i])) || math.IsInf(float64(m.P[i]), 0) {
			return nil, fmt.Errorf("%s: weights contain NaN or infinity", path)
		}
	}
	sum := sha256.Sum256(raw)
	return &Loaded{m, meta, hex.EncodeToString(sum[:])}, nil
}

// ---------------------------------------------------------------- tokenizer
type Pair struct{ A, B int }

func applyMerge(ids []int, p Pair, id int) []int {
	w := 0
	for i := 0; i < len(ids); i++ {
		if i+1 < len(ids) && ids[i] == p.A && ids[i+1] == p.B {
			ids[w] = id
			i++
		} else {
			ids[w] = ids[i]
		}
		w++
	}
	return ids[:w]
}

func bpeLoad(path string) ([]Pair, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	lines := strings.Split(string(raw), "\n")
	if lines[0] != "dcbpe 1" {
		return nil, fmt.Errorf("%s is not a dcbpe 1 tokenizer", path)
	}
	var m []Pair
	for _, line := range lines[1:] {
		if line == "" {
			continue
		}
		var a, b int
		if _, err := fmt.Sscanf(line, "%d %d", &a, &b); err != nil || a < 0 || b < 0 || a >= 256+len(m) || b >= 256+len(m) {
			return nil, fmt.Errorf("%s: bad merge line", path)
		}
		m = append(m, Pair{a, b})
	}
	return m, nil
}

func bpeEncode(text []byte, m []Pair) []int {
	ids := make([]int, len(text))
	for i, b := range text {
		ids[i] = int(b)
	}
	for n, p := range m {
		ids = applyMerge(ids, p, 256+n)
	}
	return ids
}

func bpeDecode(ids []int, m []Pair) []byte {
	tab := make([][]byte, 256, 256+len(m))
	for i := range tab {
		tab[i] = []byte{byte(i)}
	}
	for _, p := range m {
		tab = append(tab, append(append([]byte{}, tab[p.A]...), tab[p.B]...))
	}
	var out []byte
	for _, id := range ids {
		out = append(out, tab[id]...)
	}
	return out
}

func (m *Model) generate(prompt string, merges []Pair, want int) string {
	m.mu.Lock()
	defer m.mu.Unlock()
	ids := bpeEncode([]byte(prompt), merges)
	first := len(ids)
	for s := 0; s < want; s++ {
		T := len(ids)
		if T > m.C.Seq {
			T = m.C.Seq
		}
		if T == 0 {
			break
		}
		win := make([]uint16, T+1)
		for i := 0; i < T; i++ {
			win[i] = uint16(ids[len(ids)-T+i])
		}
		m.sequence(win, T, 0)
		ids = append(ids, m.argmaxAt(T-1))
	}
	return string(bpeDecode(ids[first:], merges))
}

// ---------------------------------------------------------------- commands
type Args map[string]string

func (a Args) get(k string) (string, error) {
	v, ok := a[k]
	if !ok {
		return "", fmt.Errorf("missing: %s", k)
	}
	return v, nil
}
func (a Args) opt(k, def string) string {
	if v, ok := a[k]; ok {
		return v
	}
	return def
}

func emit(v any) string { b, _ := json.Marshal(v); return string(b) }

func run(cmd string, a Args) (string, error) {
	must := func(k string) string {
		v, err := a.get(k)
		if err != nil {
			panic(err)
		}
		return v
	}
	atoi := func(s string) int {
		v, err := strconv.Atoi(s)
		if err != nil {
			panic(fmt.Errorf("not a whole number: %s", s))
		}
		return v
	}
	atof := func(s string) float64 {
		v, err := strconv.ParseFloat(s, 64)
		if err != nil {
			panic(fmt.Errorf("not a number: %s", s))
		}
		return v
	}
	check := func(err error) {
		if err != nil {
			panic(err)
		}
	}
	switch cmd {
	case "train":
		var m *Model
		parent := "none"
		if p, ok := a["init"]; ok {
			l, err := loadCkpt(p, true)
			check(err)
			m, parent = l.M, l.Sha
		} else {
			c, ok := presets[a.opt("preset", "small")]
			if !ok {
				return "", fmt.Errorf("unknown preset %s", a.opt("preset", "small"))
			}
			m = newModel(c, true)
			seed, err := strconv.ParseUint(a.opt("seed", "12345"), 10, 64)
			check(err)
			m.init(seed)
		}
		data, err := readTok(must("data"), m.C.Vocab)
		check(err)
		ev, err := readTok(must("eval"), m.C.Vocab)
		check(err)
		steps := atoi(must("steps"))
		if steps < 1 {
			return "", errors.New("steps must be at least 1")
		}
		start := append([]float32{}, m.P...)
		eb, ab, _, err := m.evaluate(ev, 64)
		check(err)
		t0 := time.Now()
		first, last, err := m.train(data, steps, atof(a.opt("lr", "0.003")), atoi(a.opt("warmup", "10")))
		check(err)
		ms := float64(time.Since(t0).Microseconds()) / 1000
		ea, aa, _, _ := m.evaluate(ev, 64)
		check(saveCkpt(m, must("out"), steps, parent, a.opt("role", "base")))
		delta := 0.0
		for i := range m.P {
			d := float64(m.P[i]) - float64(start[i])
			delta += d * d
		}
		return emit(map[string]any{"params": len(m.P), "steps": steps, "loss_first": first, "loss_last": last,
			"eval_before": eb, "eval_after": ea, "acc_before": ab, "acc_after": aa, "weight_delta_l2": math.Sqrt(delta),
			"train_ms": ms, "tokens_per_s": float64(steps*m.C.Batch*m.C.Seq) / (ms / 1000), "workers": workers}), nil
	case "eval":
		l, err := loadCkpt(must("ckpt"), false)
		check(err)
		data, err := readTok(must("data"), l.M.C.Vocab)
		check(err)
		loss, acc, used, err := l.M.evaluate(data, atoi(a.opt("windows", "64")))
		check(err)
		return emit(map[string]any{"loss": loss, "accuracy": acc, "windows": used}), nil
	case "generate":
		l, err := loadCkpt(must("ckpt"), false)
		check(err)
		mg, err := bpeLoad(must("bpe"))
		check(err)
		return emit(map[string]any{"text": l.M.generate(must("prompt"), mg, atoi(a.opt("tokens", "16")))}), nil
	case "serve":
		l, err := loadCkpt(must("ckpt"), false)
		check(err)
		mg, err := bpeLoad(must("bpe"))
		check(err)
		addr := a.opt("addr", "127.0.0.1:8765")
		mux := http.NewServeMux()
		mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
			fmt.Fprint(w, emit(map[string]any{"ok": true, "params": len(l.M.P), "role": l.Meta["role"]}))
		})
		mux.HandleFunc("/generate", func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodPost {
				http.Error(w, "use POST", http.StatusMethodNotAllowed)
				return
			}
			var req struct {
				Prompt string `json:"prompt"`
				Tokens int    `json:"tokens"`
			}
			r.Body = http.MaxBytesReader(w, r.Body, 1<<16)
			if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.Tokens < 0 || req.Tokens > 256 {
				http.Error(w, "send {\"prompt\": \"...\", \"tokens\": 0-256}", http.StatusBadRequest)
				return
			}
			if req.Tokens == 0 {
				req.Tokens = 16
			}
			fmt.Fprint(w, emit(map[string]any{"text": l.M.generate(req.Prompt, mg, req.Tokens)}))
		})
		srv := &http.Server{Addr: addr, Handler: mux, ReadHeaderTimeout: 5 * time.Second}
		fmt.Fprintln(os.Stderr, "serving on http://"+addr)
		return "", srv.ListenAndServe()
	case "continual":
		ck := must("ckpt")
		l, err := loadCkpt(ck, true)
		check(err)
		m := l.M
		tol := atof(a.opt("tol", "0.02"))
		data, err := readTok(must("data"), m.C.Vocab)
		check(err)
		var guards [][]uint16
		for _, g := range strings.Split(must("guards"), ",") {
			if g == "" {
				continue
			}
			ids, err := readTok(g, m.C.Vocab)
			check(err)
			guards = append(guards, ids)
		}
		var before, after []float64
		for _, g := range guards {
			v, _, _, err := m.evaluate(g, 64)
			check(err)
			before = append(before, v)
		}
		nb, _, _, err := m.evaluate(data, 64)
		check(err)
		steps := atoi(must("steps"))
		_, _, err = m.train(data, steps, atof(a.opt("lr", "0.003")), atoi(a.opt("warmup", "10")))
		check(err)
		na, _, _, _ := m.evaluate(data, 64)
		ok := na < nb
		for i, g := range guards {
			v, _, _, _ := m.evaluate(g, 64)
			after = append(after, v)
			if v > before[i]+tol {
				ok = false
			}
		}
		if ok {
			step, _ := strconv.Atoi(l.Meta["step"])
			role := l.Meta["role"]
			if role == "" {
				role = "base"
			}
			check(saveCkpt(m, must("out"), step+steps, l.Sha, role))
		}
		return emit(map[string]any{"accepted": ok, "guards_before": before, "guards_after": after,
			"new_before": nb, "new_after": na}), nil
	case "bench":
		c, ok := presets[a.opt("preset", "full")]
		if !ok {
			return "", errors.New("unknown preset")
		}
		t0 := time.Now()
		m := newModel(c, true)
		m.init(12345)
		initMs := float64(time.Since(t0).Microseconds()) / 1000
		T := c.Seq
		ids := make([]uint16, T+1)
		for i := range ids {
			ids[i] = uint16((i * 7919) % c.Vocab)
		}
		t0 = time.Now()
		m.sequence(ids, T, 1/float32(T))
		m.adamw(1, 0.003, 10)
		ms := float64(time.Since(t0).Microseconds()) / 1000
		n := len(m.P)
		return emit(map[string]any{"params": n, "param_bytes": n * 4, "train_state_bytes": n * 16,
			"init_ms": initMs, "step_ms": ms, "tokens_per_s": float64(T) / (ms / 1000), "workers": workers}), nil
	case "bpe-train":
		text, err := os.ReadFile(must("text"))
		check(err)
		vocab := atoi(must("vocab"))
		ids := make([]int, len(text))
		for i, b := range text {
			ids[i] = int(b)
		}
		var mg []Pair
		for 256+len(mg) < vocab {
			cnt := map[Pair]int{}
			for i := 0; i+1 < len(ids); i++ {
				cnt[Pair{ids[i], ids[i+1]}]++
			}
			keys := make([]Pair, 0, len(cnt))
			for k := range cnt {
				keys = append(keys, k)
			}
			sort.Slice(keys, func(i, j int) bool {
				if cnt[keys[i]] != cnt[keys[j]] {
					return cnt[keys[i]] > cnt[keys[j]]
				}
				if keys[i].A != keys[j].A {
					return keys[i].A < keys[j].A
				}
				return keys[i].B < keys[j].B
			})
			if len(keys) == 0 || cnt[keys[0]] < 2 {
				break
			}
			ids = applyMerge(ids, keys[0], 256+len(mg))
			mg = append(mg, keys[0])
		}
		var out strings.Builder
		out.WriteString("dcbpe 1\n")
		for _, p := range mg {
			fmt.Fprintf(&out, "%d %d\n", p.A, p.B)
		}
		check(os.WriteFile(must("out"), []byte(out.String()), 0o644))
		sum := sha256.Sum256([]byte(out.String()))
		return emit(map[string]any{"merges": len(mg), "vocab": 256 + len(mg), "sha256": hex.EncodeToString(sum[:])}), nil
	case "encode":
		mg, err := bpeLoad(must("bpe"))
		check(err)
		text, err := os.ReadFile(must("text"))
		check(err)
		ids := bpeEncode(text, mg)
		out := make([]byte, 2*len(ids))
		for i, v := range ids {
			binary.LittleEndian.PutUint16(out[2*i:], uint16(v))
		}
		check(os.WriteFile(must("out"), out, 0o644))
		return emit(map[string]any{"tokens": len(ids)}), nil
	}
	return "", fmt.Errorf("unknown command %s", cmd)
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: starter {train,eval,generate,continual,bench,bpe-train,encode,serve} key=value ...")
		os.Exit(2)
	}
	a := Args{}
	for _, arg := range os.Args[2:] {
		k, v, ok := strings.Cut(arg, "=")
		if !ok {
			fmt.Fprintln(os.Stderr, "error: expected key=value, got "+arg)
			os.Exit(1)
		}
		a[k] = v
	}
	defer func() {
		if r := recover(); r != nil {
			fmt.Fprintln(os.Stderr, "error:", r)
			os.Exit(1)
		}
	}()
	out, err := run(os.Args[1], a)
	if err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
	fmt.Println(out)
}
