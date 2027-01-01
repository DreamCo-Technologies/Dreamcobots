// DreamCo native starter model: the Swift package.
//
// Swift's job in the race is Apple devices and on-device intelligence. On Apple platforms
// the three matrix kernels run on Accelerate (cblas_sgemm), which uses the chip's matrix
// units; everywhere else they fall back to plain loops with the same math. The weights live
// in one manually managed buffer, the way Swift code for Core ML and Metal hands memory to
// the hardware, and the model never needs the network. Accelerate adds numbers in its own
// order, so on a Mac answers match the other languages to about 1e-6, not bit for bit; the
// judge allows 1e-3. See ../../../SPEC.md.
// Build: swiftc -Ounchecked -o starter Sources/Starter/main.swift   (or: swift build -c release)
import Foundation
#if canImport(Dispatch)
import Dispatch
#endif
#if canImport(Accelerate)
import Accelerate
#endif

let FORMAT = "dreamco.starter.v1"
let PARTS = ["attn_norm", "wq", "wk", "wv", "wo", "mlp_norm", "wg", "wu", "wd"]

struct Fail: Error, CustomStringConvertible { let description: String; init(_ s: String) { description = s } }

struct Cfg: Equatable { var vocab, dim, layers, heads, ffn, seq, batch: Int }
let PRESETS: [String: Cfg] = [
    "conf": Cfg(vocab: 300, dim: 32, layers: 2, heads: 4, ffn: 48, seq: 16, batch: 2),
    "small": Cfg(vocab: 512, dim: 64, layers: 2, heads: 4, ffn: 176, seq: 64, batch: 8),
    "full": Cfg(vocab: 32000, dim: 512, layers: 12, heads: 8, ffn: 1376, seq: 64, batch: 1),
]

struct Tensor { let name: String; let shape: [Int]; let at: Int; let n: Int; let norm: Bool }

func layout(_ c: Cfg) -> [Tensor] {
    var out: [Tensor] = []
    var at = 0
    func add(_ name: String, _ shape: [Int], _ norm: Bool) {
        let n = shape.reduce(1, *)
        out.append(Tensor(name: name, shape: shape, at: at, n: n, norm: norm))
        at += n
    }
    let d = c.dim, f = c.ffn
    add("embed", [c.vocab, d], false)
    for l in 0..<c.layers {
        for p in PARTS {
            let shape: [Int]
            switch p {
            case "attn_norm", "mlp_norm": shape = [d]
            case "wg", "wu": shape = [d, f]
            case "wd": shape = [f, d]
            default: shape = [d, d]
            }
            add("layers.\(l).\(p)", shape, p.hasSuffix("norm"))
        }
    }
    add("final_norm", [d], true)
    return out
}

typealias FP = UnsafeMutablePointer<Float>
typealias CFP = UnsafePointer<Float>

func buffer(_ n: Int) -> FP {
    let p = FP.allocate(capacity: max(n, 1))
    p.initialize(repeating: 0, count: max(n, 1))
    return p
}

// ------------------------------------------------------------------ kernels
/// Y = X·W   (X: t×i, W: i×o)
func mm(_ x: CFP, _ t: Int, _ i: Int, _ w: CFP, _ o: Int, _ y: FP) {
    #if canImport(Accelerate)
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans, Int32(t), Int32(o), Int32(i), 1, x, Int32(i), w, Int32(o), 0, y, Int32(o))
    #else
    for tt in 0..<t {
        let yr = y + tt * o
        yr.update(repeating: 0, count: o)
        for ii in 0..<i {
            let xv = x[tt * i + ii], wr = w + ii * o
            for oo in 0..<o { yr[oo] += xv * wr[oo] }
        }
    }
    #endif
}
/// dX (+)= dY·Wᵀ   (dY: t×o, W: i×o)
func mmBT(_ dy: CFP, _ t: Int, _ o: Int, _ w: CFP, _ i: Int, _ dx: FP, _ acc: Bool) {
    #if canImport(Accelerate)
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasTrans, Int32(t), Int32(i), Int32(o), 1, dy, Int32(o), w, Int32(o), acc ? 1 : 0, dx, Int32(i))
    #else
    for tt in 0..<t {
        for ii in 0..<i {
            var s: Float = 0
            let wr = w + ii * o, dr = dy + tt * o
            for oo in 0..<o { s += dr[oo] * wr[oo] }
            dx[tt * i + ii] = acc ? dx[tt * i + ii] + s : s
        }
    }
    #endif
}
/// dW += Xᵀ·dY   (X: t×i, dY: t×o)
func mmAT(_ x: CFP, _ t: Int, _ i: Int, _ dy: CFP, _ o: Int, _ dw: FP) {
    #if canImport(Accelerate)
    cblas_sgemm(CblasRowMajor, CblasTrans, CblasNoTrans, Int32(i), Int32(o), Int32(t), 1, x, Int32(i), dy, Int32(o), 1, dw, Int32(o))
    #else
    for tt in 0..<t {
        for ii in 0..<i {
            let xv = x[tt * i + ii], wr = dw + ii * o, dr = dy + tt * o
            for oo in 0..<o { wr[oo] += xv * dr[oo] }
        }
    }
    #endif
}

func rmsnorm(_ x: CFP, _ t: Int, _ d: Int, _ g: CFP, _ y: FP, _ r: FP) {
    for tt in 0..<t {
        var s: Float = 0
        for k in 0..<d { s += x[tt * d + k] * x[tt * d + k] }
        r[tt] = 1 / (s / Float(d) + 1e-5).squareRoot()
        for k in 0..<d { y[tt * d + k] = x[tt * d + k] * r[tt] * g[k] }
    }
}
func rmsnormBack(_ x: CFP, _ r: CFP, _ t: Int, _ d: Int, _ g: CFP, _ dy: CFP, _ dg: FP, _ dx: FP, _ acc: Bool) {
    for tt in 0..<t {
        var dot: Float = 0
        let rt = r[tt]
        for k in 0..<d {
            dg[k] += dy[tt * d + k] * x[tt * d + k] * rt
            dot += dy[tt * d + k] * g[k] * x[tt * d + k]
        }
        dot /= Float(d)
        for k in 0..<d {
            let v = rt * dy[tt * d + k] * g[k] - rt * rt * rt * x[tt * d + k] * dot
            dx[tt * d + k] = acc ? dx[tt * d + k] + v : v
        }
    }
}

// ------------------------------------------------------------------ model
final class Model {
    let c: Cfg
    let lay: [Tensor]
    let n: Int
    let p: FP
    var g: FP? = nil, m: FP? = nil, v: FP? = nil
    // per-layer caches, each `layers` blocks long
    let xin, r1, h, q, k, vv, pr, att, xmid, r2, h2, a, b, sg, mmv: FP
    let xf, rf, hf, logits, dlog, tmp, dx, dh, dq, dk, dv, datt, dm, da, db, dp, cosb, sinb: FP

    init(_ c: Cfg, train: Bool) {
        self.c = c
        lay = layout(c)
        n = lay.last!.at + lay.last!.n
        p = buffer(n)
        if train { g = buffer(n); m = buffer(n); v = buffer(n) }
        let T = c.seq, d = c.dim, f = c.ffn, H = c.heads, L = c.layers, hs = d / H
        xin = buffer(L * T * d); r1 = buffer(L * T); h = buffer(L * T * d); q = buffer(L * T * d)
        k = buffer(L * T * d); vv = buffer(L * T * d); pr = buffer(L * H * T * T); att = buffer(L * T * d)
        xmid = buffer(L * T * d); r2 = buffer(L * T); h2 = buffer(L * T * d)
        a = buffer(L * T * f); b = buffer(L * T * f); sg = buffer(L * T * f); mmv = buffer(L * T * f)
        xf = buffer(T * d); rf = buffer(T); hf = buffer(T * d); logits = buffer(T * c.vocab); dlog = buffer(T * c.vocab)
        tmp = buffer(T * max(d, f)); dx = buffer(T * d); dh = buffer(T * d); dq = buffer(T * d); dk = buffer(T * d)
        dv = buffer(T * d); datt = buffer(T * d); dm = buffer(T * f); da = buffer(T * f); db = buffer(T * f)
        dp = buffer(T); cosb = buffer(T * hs / 2); sinb = buffer(T * hs / 2)
        for t in 0..<T {
            for i in 0..<(hs / 2) {
                let ang = Double(t) * pow(10000.0, -2.0 * Double(i) / Double(hs))
                cosb[t * (hs / 2) + i] = Float(cos(ang))
                sinb[t * (hs / 2) + i] = Float(sin(ang))
            }
        }
    }

    deinit {
        for buf in [p, xin, r1, h, q, k, vv, pr, att, xmid, r2, h2, a, b, sg, mmv, xf, rf, hf, logits, dlog, tmp,
                    dx, dh, dq, dk, dv, datt, dm, da, db, dp, cosb, sinb] { buf.deallocate() }
        g?.deallocate(); m?.deallocate(); v?.deallocate()
    }

    func initWeights(seed: UInt64) {
        var s = seed
        for t in lay {
            if t.norm { (p + t.at).update(repeating: 1, count: t.n); continue }
            let scale = t.name == "embed" ? 0.1 : 1.0 / Double(t.name.hasSuffix("wd") ? c.ffn : c.dim).squareRoot()
            for i in 0..<t.n {
                s = s &* 6364136223846793005 &+ 1442695040888963407
                let u = Double(s >> 11) / 9007199254740992.0
                p[t.at + i] = Float((2 * u - 1) * scale)
            }
        }
    }

    func at(_ l: Int, _ part: Int) -> Int { lay[1 + l * 9 + part].at }
    var finalAt: Int { lay.last!.at }

    func rope(_ x: FP, _ t: Int, back: Bool) {
        let d = c.dim, hs = d / c.heads, half = hs / 2
        for tt in 0..<t {
            for hh in 0..<c.heads {
                for i in 0..<half {
                    let ia = tt * d + hh * hs + i, ib = ia + half
                    let co = cosb[tt * half + i], si = sinb[tt * half + i], x0 = x[ia], x1 = x[ib]
                    if back { x[ia] = x0 * co + x1 * si; x[ib] = -x0 * si + x1 * co }
                    else { x[ia] = x0 * co - x1 * si; x[ib] = x0 * si + x1 * co }
                }
            }
        }
    }

    /// One window: ids[o..<o+t] inputs, ids[o+1...o+t] targets. Adds scale·dloss to g when scale > 0.
    func sequence(_ ids: [UInt16], _ o: Int, _ t: Int, _ scale: Float) -> (Double, Int) {
        let d = c.dim, f = c.ffn, H = c.heads, V = c.vocab, hs = d / H
        let sc = 1 / Float(hs).squareRoot()
        let x = dx
        for tt in 0..<t { (x + tt * d).update(from: p + Int(ids[o + tt]) * d, count: d) }
        for l in 0..<c.layers {
            let L1 = l * t * d, Lf = l * t * f, Lp = l * H * t * t
            let Xin = xin + L1, Hn = h + L1, Q = q + L1, K = k + L1, Vv = vv + L1, Att = att + L1, Pr = pr + Lp
            Xin.update(from: x, count: t * d)
            rmsnorm(x, t, d, p + at(l, 0), Hn, r1 + l * t)
            mm(Hn, t, d, p + at(l, 1), d, Q)
            mm(Hn, t, d, p + at(l, 2), d, K)
            mm(Hn, t, d, p + at(l, 3), d, Vv)
            rope(Q, t, back: false)
            rope(K, t, back: false)
            Att.update(repeating: 0, count: t * d)
            for hh in 0..<H {
                for tt in 0..<t {
                    let row = Pr + (hh * t + tt) * t
                    var mx = -Float.infinity, sum: Float = 0
                    for u in 0...tt {
                        var s: Float = 0
                        for i in 0..<hs { s += Q[tt * d + hh * hs + i] * K[u * d + hh * hs + i] }
                        row[u] = s * sc
                        mx = max(mx, row[u])
                    }
                    for u in 0...tt { row[u] = exp(row[u] - mx); sum += row[u] }
                    for u in 0..<t { row[u] = u <= tt ? row[u] / sum : 0 }
                    for u in 0...tt {
                        for i in 0..<hs { Att[tt * d + hh * hs + i] += row[u] * Vv[u * d + hh * hs + i] }
                    }
                }
            }
            mm(Att, t, d, p + at(l, 4), d, tmp)
            for i in 0..<(t * d) { x[i] += tmp[i] }
            (xmid + L1).update(from: x, count: t * d)
            let H2 = h2 + L1, A = a + Lf, B = b + Lf, S = sg + Lf, M = mmv + Lf
            rmsnorm(x, t, d, p + at(l, 5), H2, r2 + l * t)
            mm(H2, t, d, p + at(l, 6), f, A)
            mm(H2, t, d, p + at(l, 7), f, B)
            for i in 0..<(t * f) { S[i] = 1 / (1 + exp(-A[i])); M[i] = A[i] * S[i] * B[i] }
            mm(M, t, f, p + at(l, 8), d, tmp)
            for i in 0..<(t * d) { x[i] += tmp[i] }
        }
        xf.update(from: x, count: t * d)
        rmsnorm(xf, t, d, p + finalAt, hf, rf)
        mmBT(hf, t, d, p, V, logits, false)
        var loss = 0.0, hits = 0
        for tt in 0..<t {
            let z = logits + tt * V
            var mx = z[0], best = 0
            for j in 1..<V where z[j] > mx { mx = z[j]; best = j }
            var sum: Float = 0
            for j in 0..<V { sum += exp(z[j] - mx) }
            let tg = Int(ids[o + tt + 1])
            loss += Double(log(sum) - (z[tg] - mx))
            if best == tg { hits += 1 }
            if scale > 0 {
                let dl = dlog + tt * V
                for j in 0..<V { dl[j] = exp(z[j] - mx) / sum }
                dl[tg] -= 1
                for j in 0..<V { dl[j] *= scale }
            }
        }
        if scale <= 0 { return (loss, hits) }

        let G = g!
        mmAT(dlog, t, V, hf, d, G)
        mm(dlog, t, V, p, d, dh)
        rmsnormBack(xf, rf, t, d, p + finalAt, dh, G + finalAt, dx, false)
        for l in stride(from: c.layers - 1, through: 0, by: -1) {
            let L1 = l * t * d, Lf = l * t * f, Lp = l * H * t * t
            let H2 = h2 + L1, A = a + Lf, B = b + Lf, S = sg + Lf, M = mmv + Lf
            mmAT(M, t, f, dx, d, G + at(l, 8))
            mmBT(dx, t, d, p + at(l, 8), f, dm, false)
            for i in 0..<(t * f) {
                da[i] = dm[i] * B[i] * (S[i] * (1 + A[i] * (1 - S[i])))
                db[i] = dm[i] * A[i] * S[i]
            }
            mmAT(H2, t, d, da, f, G + at(l, 6))
            mmAT(H2, t, d, db, f, G + at(l, 7))
            mmBT(da, t, f, p + at(l, 6), d, dh, false)
            mmBT(db, t, f, p + at(l, 7), d, dh, true)
            rmsnormBack(xmid + L1, r2 + l * t, t, d, p + at(l, 5), dh, G + at(l, 5), dx, true)
            let Hn = h + L1, Q = q + L1, K = k + L1, Vv = vv + L1, Pr = pr + Lp
            mmAT(att + L1, t, d, dx, d, G + at(l, 4))
            mmBT(dx, t, d, p + at(l, 4), d, datt, false)
            dq.update(repeating: 0, count: t * d)
            dk.update(repeating: 0, count: t * d)
            dv.update(repeating: 0, count: t * d)
            for hh in 0..<H {
                let ho = hh * hs
                for tt in 0..<t {
                    let row = Pr + (hh * t + tt) * t
                    var dot: Float = 0
                    for u in 0...tt {
                        var s: Float = 0
                        for i in 0..<hs { s += datt[tt * d + ho + i] * Vv[u * d + ho + i] }
                        dp[u] = s
                        dot += row[u] * s
                        for i in 0..<hs { dv[u * d + ho + i] += row[u] * datt[tt * d + ho + i] }
                    }
                    for u in 0...tt {
                        let ds = row[u] * (dp[u] - dot) * sc
                        for i in 0..<hs {
                            dq[tt * d + ho + i] += ds * K[u * d + ho + i]
                            dk[u * d + ho + i] += ds * Q[tt * d + ho + i]
                        }
                    }
                }
            }
            rope(dq, t, back: true)
            rope(dk, t, back: true)
            mmAT(Hn, t, d, dq, d, G + at(l, 1))
            mmAT(Hn, t, d, dk, d, G + at(l, 2))
            mmAT(Hn, t, d, dv, d, G + at(l, 3))
            mmBT(dq, t, d, p + at(l, 1), d, dh, false)
            mmBT(dk, t, d, p + at(l, 2), d, dh, true)
            mmBT(dv, t, d, p + at(l, 3), d, dh, true)
            rmsnormBack(xin + L1, r1 + l * t, t, d, p + at(l, 0), dh, G + at(l, 0), dx, true)
        }
        for tt in 0..<t {
            let e = G + Int(ids[o + tt]) * d
            for i in 0..<d { e[i] += dx[tt * d + i] }
        }
        return (loss, hits)
    }

    func argmax(at t: Int) -> Int {
        let z = logits + t * c.vocab
        var best = 0
        for j in 1..<c.vocab where z[j] > z[best] { best = j }
        return best
    }

    func adamw(step t: Int, lr: Double, warmup: Int) {
        let G = g!, M = m!, Vv = v!
        var ss = 0.0
        for i in 0..<n { ss += Double(G[i]) * Double(G[i]) }
        let coef = Float(min(1.0, 1.0 / (ss.squareRoot() + 1e-6)))
        let bc1 = Float(1 - pow(0.9, Double(t))), bc2 = Float(1 - pow(0.95, Double(t)))
        let lrt = Float(lr * min(1.0, Double(t) / Double(warmup)))
        for ten in lay {
            let wd: Float = ten.norm ? 0 : 0.1
            for i in ten.at..<(ten.at + ten.n) {
                let gr = G[i] * coef
                M[i] = 0.9 * M[i] + 0.1 * gr
                Vv[i] = 0.95 * Vv[i] + 0.05 * gr * gr
                let mh = M[i] / bc1, vh = Vv[i] / bc2
                p[i] -= lrt * (mh / (vh.squareRoot() + 1e-8) + wd * p[i])
            }
        }
    }

    func train(_ data: [UInt16], steps: Int, lr: Double, warmup: Int) throws -> (Double, Double) {
        let T = c.seq, B = c.batch, count = data.count
        guard count >= T + 2 else { throw Fail("training data is shorter than one window") }
        m!.update(repeating: 0, count: n)
        v!.update(repeating: 0, count: n)
        var first = 0.0, last = 0.0
        for s in 0..<steps {
            g!.update(repeating: 0, count: n)
            var total = 0.0
            for bi in 0..<B {
                let st = ((s * B + bi) * T) % (count - T - 1)
                total += sequence(data, st, T, 1 / Float(B * T)).0
            }
            adamw(step: s + 1, lr: lr, warmup: warmup)
            last = total / Double(B * T)
            if s == 0 { first = last }
        }
        return (first, last)
    }

    func evaluate(_ data: [UInt16], windows: Int = 64) throws -> (Double, Double, Int) {
        let T = c.seq
        var loss = 0.0, correct = 0, used = 0, st = 0
        while st + T + 1 <= data.count && used < windows {
            let (l, hh) = sequence(data, st, T, 0)
            loss += l; correct += hh; used += 1; st += T
        }
        guard used > 0 else { throw Fail("evaluation data is shorter than one window") }
        return (loss / Double(used * T), Double(correct) / Double(used * T), used)
    }
}

// ------------------------------------------------------------------ files
func readFile(_ path: String) throws -> [UInt8] {
    guard let data = FileManager.default.contents(atPath: path) else { throw Fail("can't read \(path)") }
    return [UInt8](data)
}
func writeFile(_ path: String, _ bytes: [UInt8]) throws {
    guard FileManager.default.createFile(atPath: path, contents: Data(bytes)) else { throw Fail("can't write \(path)") }
}

func readTok(_ path: String, vocab: Int) throws -> [UInt16] {
    let raw = try readFile(path)
    guard raw.count % 2 == 0 else { throw Fail("\(path) has an odd number of bytes; not a .tok file") }
    var ids = [UInt16](repeating: 0, count: raw.count / 2)
    for i in 0..<ids.count {
        ids[i] = UInt16(raw[2 * i]) | (UInt16(raw[2 * i + 1]) << 8)
        guard Int(ids[i]) < vocab else { throw Fail("\(path) has a token outside the vocabulary") }
    }
    return ids
}

func sha256Hex(_ msg: [UInt8]) -> String {
    let K: [UInt32] = [
        0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
        0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
        0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
        0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
        0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
        0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
        0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
        0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]
    var m = msg
    let bits = UInt64(msg.count) &* 8
    m.append(0x80)
    while m.count % 64 != 56 { m.append(0) }
    for i in stride(from: 56, through: 0, by: -8) { m.append(UInt8(truncatingIfNeeded: bits >> UInt64(i))) }
    var hv: [UInt32] = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]
    func ror(_ x: UInt32, _ n: UInt32) -> UInt32 { (x >> n) | (x << (32 - n)) }
    var w = [UInt32](repeating: 0, count: 64)
    for blk in stride(from: 0, to: m.count, by: 64) {
        for i in 0..<16 {
            w[i] = UInt32(m[blk + 4 * i]) << 24 | UInt32(m[blk + 4 * i + 1]) << 16 | UInt32(m[blk + 4 * i + 2]) << 8 | UInt32(m[blk + 4 * i + 3])
        }
        for i in 16..<64 {
            let s0 = ror(w[i - 15], 7) ^ ror(w[i - 15], 18) ^ (w[i - 15] >> 3)
            let s1 = ror(w[i - 2], 17) ^ ror(w[i - 2], 19) ^ (w[i - 2] >> 10)
            w[i] = w[i - 16] &+ s0 &+ w[i - 7] &+ s1
        }
        var s = hv
        for i in 0..<64 {
            let t1 = s[7] &+ (ror(s[4], 6) ^ ror(s[4], 11) ^ ror(s[4], 25)) &+ ((s[4] & s[5]) ^ (~s[4] & s[6])) &+ K[i] &+ w[i]
            let t2 = (ror(s[0], 2) ^ ror(s[0], 13) ^ ror(s[0], 22)) &+ ((s[0] & s[1]) ^ (s[0] & s[2]) ^ (s[1] & s[2]))
            s = [t1 &+ t2, s[0], s[1], s[2], s[3] &+ t1, s[4], s[5], s[6]]
        }
        for i in 0..<8 { hv[i] = hv[i] &+ s[i] }
    }
    return hv.map { String(format: "%08x", $0) }.joined()
}

func saveCkpt(_ m: Model, _ path: String, step: Int, parent: String, role: String) throws {
    let c = m.c
    var h = "{\"__metadata__\":{\"format\":\"\(FORMAT)\",\"vocab\":\"\(c.vocab)\",\"dim\":\"\(c.dim)\",\"layers\":\"\(c.layers)\",\"heads\":\"\(c.heads)\",\"ffn\":\"\(c.ffn)\",\"seq\":\"\(c.seq)\",\"step\":\"\(step)\",\"language\":\"swift\",\"parent\":\"\(parent)\",\"role\":\"\(role)\"}"
    for t in m.lay {
        let shape = t.shape.map(String.init).joined(separator: ",")
        h += ",\"\(t.name)\":{\"dtype\":\"F32\",\"shape\":[\(shape)],\"data_offsets\":[\(t.at * 4),\((t.at + t.n) * 4)]}"
    }
    h += "}"
    while h.utf8.count % 8 != 0 { h += " " }
    var out = [UInt8]()
    out.reserveCapacity(8 + h.utf8.count + m.n * 4)
    let hl = UInt64(h.utf8.count)
    for i in 0..<8 { out.append(UInt8(truncatingIfNeeded: hl >> UInt64(8 * i))) }
    out.append(contentsOf: Array(h.utf8))
    for i in 0..<m.n {
        let u = m.p[i].bitPattern
        for j in 0..<4 { out.append(UInt8(truncatingIfNeeded: u >> UInt32(8 * j))) }
    }
    try writeFile(path, out)
}

func loadCkpt(_ path: String, train: Bool) throws -> (Model, [String: String], String) {
    let raw = try readFile(path)
    guard raw.count >= 8 else { throw Fail("\(path) is too short to be a checkpoint") }
    var hl: UInt64 = 0
    for i in stride(from: 7, through: 0, by: -1) { hl = (hl << 8) | UInt64(raw[i]) }
    guard hl <= UInt64(raw.count - 8), hl <= 1 << 24 else { throw Fail("\(path): header length is wrong") }
    let hb = Data(raw[8..<(8 + Int(hl))])
    guard let hdr = try? JSONSerialization.jsonObject(with: hb) as? [String: Any],
          let meta = hdr["__metadata__"] as? [String: String], meta["format"] == FORMAT
    else { throw Fail("\(path) is not a \(FORMAT) checkpoint") }
    func num(_ k: String) throws -> Int {
        guard let s = meta[k], let v = Int(s) else { throw Fail("\(path): bad \(k)") }
        return v
    }
    var c = Cfg(vocab: try num("vocab"), dim: try num("dim"), layers: try num("layers"), heads: try num("heads"),
                ffn: try num("ffn"), seq: try num("seq"), batch: 1)
    guard c.vocab >= 2, c.vocab <= 65536, c.dim >= 2, c.layers >= 1, c.heads >= 1, c.dim % c.heads == 0,
          (c.dim / c.heads) % 2 == 0, c.ffn >= 1, c.seq >= 1 else { throw Fail("\(path): checkpoint sizes are not valid") }
    for (_, pre) in PRESETS {
        var q = pre
        q.batch = 1
        if q == c { c.batch = pre.batch }
    }
    let m = Model(c, train: train)
    for t in m.lay {
        guard let e = hdr[t.name] as? [String: Any], e["dtype"] as? String == "F32",
              let sh = e["shape"] as? [Int], sh == t.shape,
              let of = e["data_offsets"] as? [Int], of == [t.at * 4, (t.at + t.n) * 4]
        else { throw Fail("\(path): tensor \(t.name) is missing or has the wrong type, size or place") }
    }
    let base = 8 + Int(hl)
    guard raw.count - base == m.n * 4 else { throw Fail("\(path): weight data has the wrong length") }
    for i in 0..<m.n {
        let o = base + 4 * i
        let u = UInt32(raw[o]) | UInt32(raw[o + 1]) << 8 | UInt32(raw[o + 2]) << 16 | UInt32(raw[o + 3]) << 24
        m.p[i] = Float(bitPattern: u)
        guard m.p[i].isFinite else { throw Fail("\(path): weights contain NaN or infinity") }
    }
    return (m, meta, sha256Hex(raw))
}

// ------------------------------------------------------------------ tokenizer
func applyMerge(_ ids: inout [Int], _ a: Int, _ b: Int, _ id: Int) {
    var w = 0, i = 0
    while i < ids.count {
        if i + 1 < ids.count && ids[i] == a && ids[i + 1] == b { ids[w] = id; i += 2 }
        else { ids[w] = ids[i]; i += 1 }
        w += 1
    }
    ids.removeSubrange(w..<ids.count)
}
func bpeLoad(_ path: String) throws -> [(Int, Int)] {
    guard let text = String(bytes: try readFile(path), encoding: .utf8) else { throw Fail("\(path) is not text") }
    let lines = text.split(separator: "\n", omittingEmptySubsequences: false)
    guard lines.first == "dcbpe 1" else { throw Fail("\(path) is not a dcbpe 1 tokenizer") }
    var m: [(Int, Int)] = []
    for line in lines.dropFirst() where !line.isEmpty {
        let parts = line.split(separator: " ").compactMap { Int($0) }
        guard parts.count == 2, parts[0] >= 0, parts[1] >= 0, parts[0] < 256 + m.count, parts[1] < 256 + m.count
        else { throw Fail("\(path): bad merge line") }
        m.append((parts[0], parts[1]))
    }
    return m
}
func bpeEncode(_ bytes: [UInt8], _ m: [(Int, Int)]) -> [Int] {
    var ids = bytes.map { Int($0) }
    for (n, pr) in m.enumerated() { applyMerge(&ids, pr.0, pr.1, 256 + n) }
    return ids
}

// ------------------------------------------------------------------ commands
func fmt9(_ x: Double) -> String { String(format: "%.9f", x) }

func run(_ cmd: String, _ a: [String: String]) throws -> String {
    func need(_ k: String) throws -> String { guard let v = a[k] else { throw Fail("missing: \(k)") }; return v }
    func opt(_ k: String, _ d: String) -> String { a[k] ?? d }
    func int(_ s: String) throws -> Int { guard let v = Int(s) else { throw Fail("not a whole number: \(s)") }; return v }
    func dbl(_ s: String) throws -> Double { guard let v = Double(s) else { throw Fail("not a number: \(s)") }; return v }
    switch cmd {
    case "train":
        let m: Model
        var parent = "none"
        if let ip = a["init"] {
            let l = try loadCkpt(ip, train: true)
            m = l.0; parent = l.2
        } else {
            guard let c = PRESETS[opt("preset", "small")] else { throw Fail("unknown preset") }
            m = Model(c, train: true)
            guard let seed = UInt64(opt("seed", "12345")) else { throw Fail("bad seed") }
            m.initWeights(seed: seed)
        }
        let data = try readTok(try need("data"), vocab: m.c.vocab), ev = try readTok(try need("eval"), vocab: m.c.vocab)
        let steps = try int(try need("steps"))
        guard steps >= 1 else { throw Fail("steps must be at least 1") }
        let start = Array(UnsafeBufferPointer(start: m.p, count: m.n))
        let before = try m.evaluate(ev)
        let t0 = DispatchTime.now().uptimeNanoseconds
        let (first, last) = try m.train(data, steps: steps, lr: try dbl(opt("lr", "0.003")), warmup: try int(opt("warmup", "10")))
        let ms = Double(DispatchTime.now().uptimeNanoseconds - t0) / 1e6
        let after = try m.evaluate(ev)
        try saveCkpt(m, try need("out"), step: steps, parent: parent, role: opt("role", "base"))
        var delta = 0.0
        for i in 0..<m.n { let df = Double(m.p[i]) - Double(start[i]); delta += df * df }
        #if canImport(Accelerate)
        let kernels = "accelerate"
        #else
        let kernels = "loops"
        #endif
        return "{\"params\":\(m.n),\"steps\":\(steps),\"loss_first\":\(fmt9(first)),\"loss_last\":\(fmt9(last)),\"eval_before\":\(fmt9(before.0)),\"eval_after\":\(fmt9(after.0)),\"acc_before\":\(fmt9(before.1)),\"acc_after\":\(fmt9(after.1)),\"weight_delta_l2\":\(fmt9(delta.squareRoot())),\"train_ms\":\(String(format: "%.3f", ms)),\"tokens_per_s\":\(String(format: "%.3f", Double(steps * m.c.batch * m.c.seq) / (ms / 1000))),\"kernels\":\"\(kernels)\"}"
    case "eval":
        let (m, _, _) = try loadCkpt(try need("ckpt"), train: false)
        let r = try m.evaluate(try readTok(try need("data"), vocab: m.c.vocab), windows: try int(opt("windows", "64")))
        return "{\"loss\":\(fmt9(r.0)),\"accuracy\":\(fmt9(r.1)),\"windows\":\(r.2)}"
    case "generate":
        let (m, _, _) = try loadCkpt(try need("ckpt"), train: false)
        let mg = try bpeLoad(try need("bpe"))
        var ids = bpeEncode(Array(try need("prompt").utf8), mg)
        let first = ids.count
        for _ in 0..<(try int(opt("tokens", "16"))) where !ids.isEmpty {
            let t = min(ids.count, m.c.seq)
            var win = ids[(ids.count - t)...].map { UInt16($0) }
            win.append(0)
            _ = m.sequence(win, 0, t, 0)
            ids.append(m.argmax(at: t - 1))
        }
        var tab: [[UInt8]] = (0..<256).map { [UInt8($0)] }
        for pr in mg { tab.append(tab[pr.0] + tab[pr.1]) }
        var esc = ""
        for byte in ids[first...].flatMap({ tab[$0] }) {
            switch byte {
            case 34, 92: esc += "\\" + String(UnicodeScalar(byte))
            case 0..<32: esc += String(format: "\\u%04x", byte)
            default: esc += String(UnicodeScalar(byte))
            }
        }
        return "{\"text\":\"\(esc)\"}"
    case "continual":
        let (m, meta, sha) = try loadCkpt(try need("ckpt"), train: true)
        let tol = try dbl(opt("tol", "0.02"))
        let data = try readTok(try need("data"), vocab: m.c.vocab)
        let guards = try (try need("guards")).split(separator: ",").map { try readTok(String($0), vocab: m.c.vocab) }
        let before = try guards.map { try m.evaluate($0).0 }
        let nb = try m.evaluate(data).0
        let steps = try int(try need("steps"))
        _ = try m.train(data, steps: steps, lr: try dbl(opt("lr", "0.003")), warmup: try int(opt("warmup", "10")))
        let na = try m.evaluate(data).0
        let after = try guards.map { try m.evaluate($0).0 }
        let ok = na < nb && zip(after, before).allSatisfy { $0 <= $1 + tol }
        if ok { try saveCkpt(m, try need("out"), step: (Int(meta["step"] ?? "0") ?? 0) + steps, parent: sha, role: meta["role"] ?? "base") }
        let list = { (v: [Double]) in "[" + v.map(fmt9).joined(separator: ",") + "]" }
        return "{\"accepted\":\(ok),\"guards_before\":\(list(before)),\"guards_after\":\(list(after)),\"new_before\":\(fmt9(nb)),\"new_after\":\(fmt9(na))}"
    case "bench":
        guard let c = PRESETS[opt("preset", "full")] else { throw Fail("unknown preset") }
        var t0 = DispatchTime.now().uptimeNanoseconds
        let m = Model(c, train: true)
        m.initWeights(seed: 12345)
        let initMs = Double(DispatchTime.now().uptimeNanoseconds - t0) / 1e6
        let T = c.seq
        let ids = (0...T).map { UInt16(($0 * 7919) % c.vocab) }
        t0 = DispatchTime.now().uptimeNanoseconds
        _ = m.sequence(ids, 0, T, 1 / Float(T))
        m.adamw(step: 1, lr: 0.003, warmup: 10)
        let ms = Double(DispatchTime.now().uptimeNanoseconds - t0) / 1e6
        return "{\"params\":\(m.n),\"param_bytes\":\(m.n * 4),\"train_state_bytes\":\(m.n * 16),\"init_ms\":\(String(format: "%.3f", initMs)),\"step_ms\":\(String(format: "%.3f", ms)),\"tokens_per_s\":\(String(format: "%.3f", Double(T) / (ms / 1000)))}"
    case "bpe-train":
        var ids = try readFile(try need("text")).map { Int($0) }
        let vocab = try int(try need("vocab"))
        var mg: [(Int, Int)] = []
        while 256 + mg.count < vocab {
            var cnt: [Int: Int] = [:]
            for i in 0..<max(0, ids.count - 1) { cnt[ids[i] * 65536 + ids[i + 1], default: 0] += 1 }
            var best = 0, bk = Int.max
            for (key, n) in cnt where n > best || (n == best && key < bk) { best = n; bk = key }
            if best < 2 { break }
            applyMerge(&ids, bk / 65536, bk % 65536, 256 + mg.count)
            mg.append((bk / 65536, bk % 65536))
        }
        let text = "dcbpe 1\n" + mg.map { "\($0.0) \($0.1)\n" }.joined()
        try writeFile(try need("out"), Array(text.utf8))
        return "{\"merges\":\(mg.count),\"vocab\":\(256 + mg.count),\"sha256\":\"\(sha256Hex(Array(text.utf8)))\"}"
    case "encode":
        let ids = bpeEncode(try readFile(try need("text")), try bpeLoad(try need("bpe")))
        var out = [UInt8]()
        out.reserveCapacity(ids.count * 2)
        for v in ids { out.append(UInt8(v & 0xff)); out.append(UInt8(v >> 8)) }
        try writeFile(try need("out"), out)
        return "{\"tokens\":\(ids.count)}"
    default:
        throw Fail("unknown command \(cmd)")
    }
}

let argv = CommandLine.arguments
if argv.count < 2 {
    FileHandle.standardError.write("usage: starter {train,eval,generate,continual,bench,bpe-train,encode} key=value ...\n".data(using: .utf8)!)
    exit(2)
}
var kv: [String: String] = [:]
for arg in argv.dropFirst(2) {
    guard let eq = arg.firstIndex(of: "=") else {
        FileHandle.standardError.write("error: expected key=value, got \(arg)\n".data(using: .utf8)!)
        exit(1)
    }
    kv[String(arg[..<eq])] = String(arg[arg.index(after: eq)...])
}
do {
    print(try run(argv[1], kv))
} catch {
    FileHandle.standardError.write("error: \(error)\n".data(using: .utf8)!)
    exit(1)
}
