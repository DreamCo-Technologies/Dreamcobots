import assert from "node:assert/strict";
import { once } from "node:events";
import type { AddressInfo } from "node:net";
import test from "node:test";
import express from "express";
import { trustedProxyHops } from "../server/trusted-proxy";

test("only Cloud Run or an explicit setting trusts forwarded addresses", () => {
  assert.equal(trustedProxyHops({}), 0);
  assert.equal(trustedProxyHops({ K_SERVICE: "buddy" }), 1);
  assert.equal(trustedProxyHops({ TRUST_PROXY_HOPS: "2" }), 2);
  assert.equal(trustedProxyHops({ K_SERVICE: "buddy", TRUST_PROXY_HOPS: "0" }), 0);
  assert.equal(trustedProxyHops({ TRUST_PROXY_HOPS: "true" }), 0);
});

async function seenAddress(hops: number, forwarded: string): Promise<string> {
  const app = express();
  app.set("trust proxy", hops);
  app.get("/", (req, res) => { res.send(req.ip); });
  const server = app.listen(0, "127.0.0.1");
  await once(server, "listening");
  try {
    const { port } = server.address() as AddressInfo;
    const response = await fetch(`http://127.0.0.1:${port}/`, { headers: { "x-forwarded-for": forwarded } });
    return await response.text();
  } finally {
    server.close();
  }
}

test("a visitor cannot pick their own address", async () => {
  assert.equal(await seenAddress(1, "1.1.1.1, 203.0.113.7"), "203.0.113.7");
  assert.match(await seenAddress(0, "1.1.1.1"), /127\.0\.0\.1/);
});
