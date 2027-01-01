#!/usr/bin/env node
// DreamCo native starter model: Node command line around starter-core.mjs (files in, JSON out).
import { readFileSync, writeFileSync } from "node:fs";
import {
  Model, PRESETS, bpeEncode, bpeParse, bpeText, bpeTrain, ckptBytes, parseCkpt, parseTok, sha256Hex, tokBytes,
} from "./starter-core.mjs";

const [cmd, ...rest] = process.argv.slice(2);
const a = {};
for (const arg of rest) {
  const eq = arg.indexOf("=");
  if (eq < 0) fail(`expected key=value, got ${arg}`);
  a[arg.slice(0, eq)] = arg.slice(eq + 1);
}
function fail(msg) { process.stderr.write(`error: ${msg}\n`); process.exit(1); }
const need = (k) => (k in a ? a[k] : fail(`missing: ${k}`));
const opt = (k, d) => (k in a ? a[k] : d);
const read = (p) => new Uint8Array(readFileSync(p));
const loadCkpt = (p, train) => { const bytes = read(p); return { ...parseCkpt(bytes, train), sha: sha256Hex(bytes) }; };

function run() {
  switch (cmd) {
    case "train": {
      let m, parent = "none";
      if ("init" in a) { const l = loadCkpt(a.init, true); m = l.model; parent = l.sha; }
      else {
        const c = PRESETS[opt("preset", "small")];
        if (!c) fail("unknown preset");
        m = new Model(c, true);
        m.init(BigInt(opt("seed", "12345")));
      }
      const data = parseTok(read(need("data")), m.c.vocab), ev = parseTok(read(need("eval")), m.c.vocab);
      const steps = Number(need("steps"));
      if (!(steps >= 1)) fail("steps must be at least 1");
      const start = Float32Array.from(m.p), before = m.evaluate(ev);
      const t0 = performance.now();
      const [first, last] = m.train(data, steps, Number(opt("lr", "0.003")), Number(opt("warmup", "10")));
      const ms = performance.now() - t0, after = m.evaluate(ev);
      writeFileSync(need("out"), ckptBytes(m, steps, parent, opt("role", "base")));
      let delta = 0;
      for (let i = 0; i < m.n; i++) delta += (m.p[i] - start[i]) ** 2;
      return { params: m.n, steps, loss_first: first, loss_last: last, eval_before: before.loss, eval_after: after.loss,
        acc_before: before.accuracy, acc_after: after.accuracy, weight_delta_l2: Math.sqrt(delta), train_ms: ms,
        tokens_per_s: (steps * m.c.batch * m.c.seq) / (ms / 1000) };
    }
    case "eval": {
      const { model } = loadCkpt(need("ckpt"), false);
      return model.evaluate(parseTok(read(need("data")), model.c.vocab), Number(opt("windows", "64")));
    }
    case "generate": {
      const { model } = loadCkpt(need("ckpt"), false);
      return { text: model.generate(need("prompt"), bpeParse(readFileSync(need("bpe"), "utf8")), Number(opt("tokens", "16"))) };
    }
    case "continual": {
      const { model: m, meta, sha } = loadCkpt(need("ckpt"), true), tol = Number(opt("tol", "0.02"));
      const data = parseTok(read(need("data")), m.c.vocab);
      const guards = need("guards").split(",").filter(Boolean).map((g) => parseTok(read(g), m.c.vocab));
      const before = guards.map((g) => m.evaluate(g).loss), nb = m.evaluate(data).loss;
      const steps = Number(need("steps"));
      m.train(data, steps, Number(opt("lr", "0.003")), Number(opt("warmup", "10")));
      const na = m.evaluate(data).loss, after = guards.map((g) => m.evaluate(g).loss);
      const accepted = na < nb && after.every((v, i) => v <= before[i] + tol);
      if (accepted) writeFileSync(need("out"), ckptBytes(m, Number(meta.step || 0) + steps, sha, meta.role || "base"));
      return { accepted, guards_before: before, guards_after: after, new_before: nb, new_after: na };
    }
    case "bench": {
      const c = PRESETS[opt("preset", "full")];
      if (!c) fail("unknown preset");
      let t0 = performance.now();
      const m = new Model(c, true);
      m.init(12345n);
      const initMs = performance.now() - t0, T = c.seq, ids = new Uint16Array(T + 1);
      for (let i = 0; i <= T; i++) ids[i] = (i * 7919) % c.vocab;
      t0 = performance.now();
      m.sequence(ids, 0, T, Math.fround(1 / T));
      m.adamw(1, 0.003, 10);
      const ms = performance.now() - t0;
      return { params: m.n, param_bytes: m.n * 4, train_state_bytes: m.n * 16, init_ms: initMs, step_ms: ms, tokens_per_s: T / (ms / 1000) };
    }
    case "bpe-train": {
      const merges = bpeTrain(read(need("text")), Number(need("vocab"))), text = bpeText(merges);
      writeFileSync(need("out"), text);
      return { merges: merges.length, vocab: 256 + merges.length, sha256: sha256Hex(new TextEncoder().encode(text)) };
    }
    case "encode": {
      const ids = bpeEncode(read(need("text")), bpeParse(readFileSync(need("bpe"), "utf8")));
      writeFileSync(need("out"), tokBytes(ids));
      return { tokens: ids.length };
    }
    default:
      process.stderr.write("usage: starter.mjs {train,eval,generate,continual,bench,bpe-train,encode} key=value ...\n");
      process.exit(2);
  }
}

try {
  process.stdout.write(JSON.stringify(run()) + "\n");
} catch (e) {
  fail(e.message);
}
