import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:net";

async function freePort(): Promise<number> {
  const server = createServer();
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("could not allocate a test port");
  const port = address.port;
  await new Promise<void>((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  return port;
}

test("GET /api/ready fails closed in CI when Stripe credentials are absent", async () => {
  const port = await freePort();
  const env = { ...process.env, NODE_ENV: "production", HOST: "127.0.0.1", PORT: String(port), DREAMCO_DISABLE_AUTO_SYNC: "1", DREAMCO_DISABLE_STATIC: "1" };
  for (const key of ["DATABASE_URL", "STRIPE_SECRET_KEY", "STRIPE_LIVE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"]) {
    delete env[key];
  }
  const child = spawn(process.execPath, ["--import", "tsx", "server/index.ts"], {
    cwd: process.cwd(),
    env,
    stdio: "ignore",
  });
  const url = `http://127.0.0.1:${port}/api/ready`;
  try {
    let response: Response | undefined;
    const deadline = Date.now() + 35_000;
    while (Date.now() < deadline) {
      if (child.exitCode !== null) throw new Error(`server exited before readiness probe (code ${child.exitCode})`);
      try {
        response = await fetch(url, { signal: AbortSignal.timeout(1_000) });
        break;
      } catch {
        await new Promise((resolve) => setTimeout(resolve, 250));
      }
    }
    assert.ok(response, "server did not expose /api/ready within 35 seconds");
    assert.equal(response.status, 503);
    const body = await response.json() as { ready: boolean; checks: Record<string, unknown> };
    assert.equal(body.ready, false);
    assert.equal(body.checks.stripeConfigured, false);
    assert.equal(body.checks.stripeWebhookConfigured, false);
    assert.equal(body.checks.databaseConfigured, false);
  } finally {
    child.kill("SIGTERM");
  }
});
