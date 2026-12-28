/* Public, synthetic, bounded Buddy compute. No remote execution or network calls. */
(() => {
  "use strict";

  const RECEIPT_SCHEMA = "dreamco.donated_compute.receipt.v1";
  const HASH_WORKLOAD = "public.synthetic.sha256-chain";
  const TOKEN_WORKLOAD = "public.synthetic.utf8-tokenizer-eval";
  const PREFIXES = Object.freeze({
    [HASH_WORKLOAD]: "dreamco.synthetic.sha256-chain.v1:",
    [TOKEN_WORKLOAD]: "dreamco.synthetic.utf8-tokenizer-eval.v1:",
  });
  const ITERATIONS = new Set([1024, 4096, 8192]);
  const SESSION_LIMITS = new Set([30000, 60000, 300000, 900000]);
  const CHUNK_LIMIT_MS = 30000;
  const MAX_RECEIPTS = 64;
  const MAX_BATCH = 64;
  const BATCH_BUDGET_MS = 8;
  const YIELD_MS = 35;
  const encoder = new TextEncoder();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let session = null;
  let scheduled = null;
  let deadlineTimer = null;

  const hex = (bytes) => Array.from(bytes, (n) => n.toString(16).padStart(2, "0")).join("");
  const digest = async (bytes) => new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const remaining = (s) => Math.min(s.deadlineWall - Date.now(), s.deadlineMono - performance.now());
  const chunkRemaining = (c) => Math.min(c.deadlineWall - Date.now(), c.deadlineMono - performance.now());
  const running = (s, epoch) => session === s && !s.paused && s.epoch === epoch;
  const runningWithinTime = (s, epoch, c) => running(s, epoch) && remaining(s) > 0 && chunkRemaining(c) > 0;
  const safeRemaining = (s) => Math.max(0, Math.floor(remaining(s)));

  function clearScheduled() {
    if (scheduled !== null) clearTimeout(scheduled);
    scheduled = null;
  }

  function finish(reason) {
    if (!session) return;
    const completed = session.completed;
    session.epoch += 1;
    session = null;
    clearScheduled();
    if (deadlineTimer !== null) clearTimeout(deadlineTimer);
    deadlineTimer = null;
    self.postMessage({ type: "finished", reason, completed });
  }

  function schedule(callback, wait = YIELD_MS) {
    clearScheduled();
    scheduled = setTimeout(() => {
      scheduled = null;
      callback();
    }, wait);
  }

  function postProgress(s) {
    self.postMessage({
      type: "progress",
      completed: s.completed,
      iterations_done: s.chunk?.done || 0,
      iterations: s.iterations,
      remaining_ms: safeRemaining(s),
    });
  }

  function checkTime(s, epoch, c) {
    if (!running(s, epoch)) return false;
    if (remaining(s) <= 0) {
      finish("session-ended");
      return false;
    }
    if (chunkRemaining(c) <= 0) {
      finish("chunk-timeout");
      return false;
    }
    return true;
  }

  async function beginChunk(s, epoch) {
    if (!running(s, epoch)) return;
    if (remaining(s) <= 0) return finish("session-ended");
    if (s.completed >= MAX_RECEIPTS) return finish("receipt-limit");

    const seed = hex(crypto.getRandomValues(new Uint8Array(16)));
    const c = {
      seed,
      done: 0,
      digest: null,
      startMono: performance.now(),
      deadlineMono: performance.now() + CHUNK_LIMIT_MS,
      deadlineWall: Date.now() + CHUNK_LIMIT_MS,
    };
    s.chunk = c;
    try {
      c.digest = await digest(encoder.encode(PREFIXES[s.workload] + seed));
      if (checkTime(s, epoch, c)) {
        postProgress(s);
        schedule(() => step(s, epoch));
      }
    } catch {
      if (running(s, epoch)) finish("compute-error");
    }
  }

  function tokenizerInput(seed, i) {
    return PREFIXES[TOKEN_WORKLOAD] + seed + ":" + i + ":Buddy | café | 你好 | 🚀\n";
  }

  async function nextDigest(s, c) {
    if (s.workload === HASH_WORKLOAD) return digest(c.digest);
    // Raw UTF-8 byte token IDs, against a deterministic multilingual fixture.
    // This is a round-trip contract benchmark, not BPE training or model weights.
    const text = tokenizerInput(c.seed, c.done);
    const tokens = encoder.encode(text);
    if (decoder.decode(tokens) !== text) throw new Error("Invalid UTF-8 round trip");
    const input = new Uint8Array(c.digest.length + tokens.length);
    input.set(c.digest);
    input.set(tokens, c.digest.length);
    return digest(input);
  }

  async function step(s, epoch) {
    const c = s.chunk;
    if (!c || !checkTime(s, epoch, c)) return;
    const batchStart = performance.now();
    try {
      for (let batch = 0; batch < MAX_BATCH && c.done < s.iterations; batch += 1) {
        if (!checkTime(s, epoch, c)) return;
        const output = await nextDigest(s, c);
        // Revocation, pause or timeout during the async digest must discard
        // its result; it must not complete a receipt after the user's deadline.
        if (!runningWithinTime(s, epoch, c)) {
          checkTime(s, epoch, c);
          return;
        }
        c.digest = output;
        c.done += 1;
        if (performance.now() - batchStart >= BATCH_BUDGET_MS) break;
      }
      postProgress(s);
      if (c.done < s.iterations) {
        schedule(() => step(s, epoch));
        return;
      }

      const elapsed = Math.max(1, Math.ceil(performance.now() - c.startMono));
      if (elapsed > CHUNK_LIMIT_MS || !checkTime(s, epoch, c)) {
        if (running(s, epoch)) finish("chunk-timeout");
        return;
      }
      const receipt = {
        schema: RECEIPT_SCHEMA,
        workload_id: s.workload,
        workload_version: 1,
        seed: c.seed,
        iterations: s.iterations,
        output_sha256: hex(c.digest),
        duration_ms: elapsed,
      };
      s.completed += 1;
      s.chunk = null;
      self.postMessage({ type: "receipt", receipt, completed: s.completed });
      if (s.completed >= MAX_RECEIPTS) return finish("receipt-limit");
      if (remaining(s) <= 0) return finish("session-ended");
      schedule(() => beginChunk(s, epoch));
    } catch {
      if (running(s, epoch)) finish("compute-error");
    }
  }

  function hasExactKeys(value, keys) {
    const actual = Object.keys(value);
    return actual.length === keys.length && keys.every((key) => Object.hasOwn(value, key));
  }

  self.onmessage = ({ data }) => {
    if (!data || typeof data !== "object" || Array.isArray(data)) return;
    if (data.type === "start") {
      if (session) return;
      if (
        !hasExactKeys(data, ["type", "workload_id", "iterations", "session_duration_ms"]) ||
        typeof data.workload_id !== "string" ||
        !Object.hasOwn(PREFIXES, data.workload_id) ||
        !ITERATIONS.has(data.iterations) ||
        !SESSION_LIMITS.has(data.session_duration_ms)
      ) {
        self.postMessage({ type: "finished", reason: "invalid-request", completed: 0 });
        return;
      }
      if (!crypto?.subtle || typeof crypto.getRandomValues !== "function") {
        self.postMessage({ type: "finished", reason: "unsupported", completed: 0 });
        return;
      }
      const s = {
        workload: data.workload_id,
        iterations: data.iterations,
        deadlineWall: Date.now() + data.session_duration_ms,
        deadlineMono: performance.now() + data.session_duration_ms,
        completed: 0,
        paused: false,
        epoch: 0,
        chunk: null,
      };
      session = s;
      deadlineTimer = setTimeout(() => finish("session-ended"), data.session_duration_ms);
      self.postMessage({ type: "started", remaining_ms: safeRemaining(s) });
      schedule(() => beginChunk(s, s.epoch), 0);
      return;
    }

    if (!session || !hasExactKeys(data, ["type"])) return;
    const s = session;
    if (data.type === "stop") {
      finish("stopped");
    } else if (data.type === "pause" && !s.paused) {
      s.paused = true;
      s.epoch += 1; // Invalidate in-flight digest results.
      s.chunk = null; // Unfinished chunks never become receipts.
      clearScheduled();
      self.postMessage({ type: "paused", completed: s.completed, remaining_ms: safeRemaining(s) });
    } else if (data.type === "resume" && s.paused) {
      if (remaining(s) <= 0) return finish("session-ended");
      s.paused = false;
      s.epoch += 1;
      self.postMessage({ type: "resumed", remaining_ms: safeRemaining(s) });
      schedule(() => beginChunk(s, s.epoch), 0);
    }
  };
})();
