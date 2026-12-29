import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";

const deal = () => ({ id: "d1", source: "manual", title: "Deal", category: "deal", price: 20, coupon: 5, cashback: 2, resale: 30 });

const freePort = () => new Promise((resolve, reject) => {
  const probe = createServer().once("error", reject).listen(0, "127.0.0.1", () => {
    const { port } = probe.address();
    probe.close(() => resolve(port));
  });
});

const token = "t".repeat(40);

async function startServer(t, env = {}) {
  const port = await freePort();
  const child = spawn(process.execPath, [fileURLToPath(new URL("../money_os/backend/src/server.js", import.meta.url))], {
    env: { PATH: process.env.PATH, PORT: String(port), MONEY_OS_API_TOKEN: token, ...env }, stdio: ["ignore", "pipe", "inherit"]
  });
  t.after(() => child.kill("SIGKILL"));
  await new Promise((resolve, reject) => {
    child.stdout.once("data", resolve);
    child.once("exit", code => reject(new Error("server exited early: " + code)));
  });
  return `http://127.0.0.1:${port}`;
}

test("the ranking endpoint requires the API token and validates its body", async t => {
  const base = await startServer(t);
  const post = (body, authorization = "Bearer " + token) => fetch(`${base}/api/opportunities/rank`, {
    method: "POST", headers: { "content-type": "application/json", authorization }, body: JSON.stringify(body)
  });
  assert.equal((await post({ opportunities: [deal()] }, "Bearer wrong")).status, 401);
  for (const opportunities of [undefined, {}, [], Array(101).fill(deal())]) assert.equal((await post({ opportunities })).status, 400);
  const response = await post({ opportunities: [deal()] });
  assert.equal(response.status, 200);
  const body = await response.json();
  assert.equal(body.estimates_only, true);
  assert.equal(body.ranked[0].economics.netProfit, 17);
});

test("token guessing is rate limited without affecting health probes", async t => {
  const base = await startServer(t, { MONEY_OS_RATE_LIMIT_PER_MINUTE: "10" });
  const guess = () => fetch(`${base}/api/roles`, { headers: { authorization: "Bearer guess" } }).then(response => response.status);
  for (let attempt = 0; attempt < 10; attempt += 1) assert.equal(await guess(), 401);
  assert.equal(await guess(), 429);
  assert.notEqual((await fetch(`${base}/ready`)).status, 429);
  assert.equal((await fetch(`${base}/health`)).status, 200);
});
