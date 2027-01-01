// Swift contender: value-type arrays accessed through unsafe buffer pointers in the hot
// loop (no bounds or copy-on-write checks), built with -Ounchecked.
import Foundation

let V = 32, C = 4, E = 16, H = 128, B = 32, EPOCHS = 2, SPLIT = 135000
let IN = C * E
let LR = 0.3

var seed: UInt64 = 12345
func fill(_ n: Int, _ scale: Double) -> [Double] {
    (0..<n).map { _ in
        seed = seed &* 6364136223846793005 &+ 1442695040888963407
        return (Double(seed >> 11) / 9007199254740992.0 * 2 - 1) * scale
    }
}

func now() -> Double { Double(DispatchTime.now().uptimeNanoseconds) / 1e6 }

guard CommandLine.arguments.count > 1,
      let data = FileManager.default.contents(atPath: CommandLine.arguments[1]) else { exit(2) }
let ids = [UInt8](data)
let n = ids.count

var emb = fill(V * E, 1), w1 = fill(IN * H, 1 / Double(IN).squareRoot())
var w2 = fill(H * V, 1 / Double(H).squareRoot())
var b1 = [Double](repeating: 0, count: H), b2 = [Double](repeating: 0, count: V)
var x = [Double](repeating: 0, count: B * IN), h = [Double](repeating: 0, count: B * H)
var z = [Double](repeating: 0, count: B * V), dh = [Double](repeating: 0, count: B * H)
var dx = [Double](repeating: 0, count: B * IN)
var gw1 = [Double](repeating: 0, count: IN * H), gw2 = [Double](repeating: 0, count: H * V)
var gb1 = [Double](repeating: 0, count: H), gb2 = [Double](repeating: 0, count: V)

@inline(__always)
func forward(_ t0: Int, _ cnt: Int, _ emb: UnsafePointer<Double>, _ w1: UnsafePointer<Double>,
             _ b1: UnsafePointer<Double>, _ w2: UnsafePointer<Double>, _ b2: UnsafePointer<Double>,
             _ x: UnsafeMutablePointer<Double>, _ h: UnsafeMutablePointer<Double>,
             _ z: UnsafeMutablePointer<Double>) {
    for b in 0..<cnt {
        let t = t0 + b, xo = b * IN, ho = b * H, zo = b * V
        for j in 0..<C {
            let r = Int(ids[t - C + j]) * E
            for e in 0..<E { x[xo + j * E + e] = emb[r + e] }
        }
        for o in 0..<H { h[ho + o] = b1[o] }
        for i in 0..<IN {
            let xi = x[xo + i], wo = i * H
            for o in 0..<H { h[ho + o] += xi * w1[wo + o] }
        }
        for o in 0..<H { h[ho + o] = tanh(h[ho + o]) }
        for v in 0..<V { z[zo + v] = b2[v] }
        for o in 0..<H {
            let hv = h[ho + o], wo = o * V
            for v in 0..<V { z[zo + v] += hv * w2[wo + v] }
        }
    }
}

let start = now()
let steps = (SPLIT - C) / B
var total = 0.0
emb.withUnsafeMutableBufferPointer { embP in
w1.withUnsafeMutableBufferPointer { w1P in
w2.withUnsafeMutableBufferPointer { w2P in
b1.withUnsafeMutableBufferPointer { b1P in
b2.withUnsafeMutableBufferPointer { b2P in
x.withUnsafeMutableBufferPointer { xP in
h.withUnsafeMutableBufferPointer { hP in
z.withUnsafeMutableBufferPointer { zP in
dh.withUnsafeMutableBufferPointer { dhP in
dx.withUnsafeMutableBufferPointer { dxP in
gw1.withUnsafeMutableBufferPointer { g1 in
gw2.withUnsafeMutableBufferPointer { g2 in
gb1.withUnsafeMutableBufferPointer { gc1 in
gb2.withUnsafeMutableBufferPointer { gc2 in
    let em = embP.baseAddress!, a1 = w1P.baseAddress!, a2 = w2P.baseAddress!
    let c1 = b1P.baseAddress!, c2 = b2P.baseAddress!, xs = xP.baseAddress!, hs = hP.baseAddress!
    let zs = zP.baseAddress!, dhs = dhP.baseAddress!, dxs = dxP.baseAddress!
    for _ in 0..<EPOCHS {
        for k in 0..<steps {
            let tb = C + B * k
            forward(tb, B, em, a1, c1, a2, c2, xs, hs, zs)
            for b in 0..<B {
                let zo = b * V
                var mx = zs[zo], sum = 0.0
                for v in 1..<V where zs[zo + v] > mx { mx = zs[zo + v] }
                for v in 0..<V { zs[zo + v] = exp(zs[zo + v] - mx); sum += zs[zo + v] }
                for v in 0..<V { zs[zo + v] /= sum }
                zs[zo + Int(ids[tb + b])] -= 1
                for v in 0..<V { zs[zo + v] /= Double(B) }
            }
            for i in 0..<g1.count { g1[i] = 0 }
            for i in 0..<g2.count { g2[i] = 0 }
            for i in 0..<H { gc1[i] = 0 }
            for i in 0..<V { gc2[i] = 0 }
            for b in 0..<B {
                let zo = b * V, ho = b * H, xo = b * IN
                for o in 0..<H {
                    let wo = o * V, hv = hs[ho + o]
                    var acc = 0.0
                    for v in 0..<V { acc += zs[zo + v] * a2[wo + v]; g2[wo + v] += hv * zs[zo + v] }
                    dhs[ho + o] = acc * (1 - hv * hv)
                }
                for v in 0..<V { gc2[v] += zs[zo + v] }
                for i in 0..<IN {
                    let wo = i * H, xi = xs[xo + i]
                    var acc = 0.0
                    for o in 0..<H { acc += dhs[ho + o] * a1[wo + o]; g1[wo + o] += xi * dhs[ho + o] }
                    dxs[xo + i] = acc
                }
                for o in 0..<H { gc1[o] += dhs[ho + o] }
            }
            for i in 0..<(H * V) { a2[i] -= LR * g2[i] }
            for i in 0..<V { c2[i] -= LR * gc2[i] }
            for i in 0..<(IN * H) { a1[i] -= LR * g1[i] }
            for i in 0..<H { c1[i] -= LR * gc1[i] }
            for b in 0..<B {
                for j in 0..<C {
                    let r = Int(ids[tb + b - C + j]) * E, go = b * IN + j * E
                    for e in 0..<E { em[r + e] -= LR * dxs[go + e] }
                }
            }
        }
    }
    var t = SPLIT
    while t < n {
        let cnt = min(B, n - t)
        forward(t, cnt, em, a1, c1, a2, c2, xs, hs, zs)
        for b in 0..<cnt {
            let zo = b * V
            var mx = zs[zo], sum = 0.0
            for v in 1..<V where zs[zo + v] > mx { mx = zs[zo + v] }
            for v in 0..<V { sum += exp(zs[zo + v] - mx) }
            total += mx + log(sum) - zs[zo + Int(ids[t + b])]
        }
        t += B
    }
}}}}}}}}}}}}}}
let ms = now() - start
print(String(format: "{\"holdout_loss\": %.9f, \"train_ms\": %.1f, \"steps\": %d}",
             total / Double(n - SPLIT), ms, steps * EPOCHS))
