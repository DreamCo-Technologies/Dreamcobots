import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import test from "node:test";
import express from "express";

import { registerMoneyOsProxyRoutes } from "../server/money-os-proxy";
import { verifiedClaimEmail } from "../server/oauth-login";
import { encodeSingleRouteParam } from "../server/route-param";

test("Money OS route parameters are encoded as one path segment", () => {
  assert.equal(encodeSingleRouteParam("offer/with spaces"), "offer%2Fwith%20spaces");
  assert.equal(encodeSingleRouteParam(["single-id"]), "single-id");
});

test("ambiguous multi-value route parameters are rejected", () => {
  assert.throws(
    () => encodeSingleRouteParam(["first", "second"]),
    /Route parameter must be singular/,
  );
  assert.throws(
    () => encodeSingleRouteParam([]),
    /Route parameter must be singular/,
  );
});

test("only provider-verified email addresses can enter a session", () => {
  const email = "owner@example.com";
  assert.equal(verifiedClaimEmail({ email, email_verified: true }), email);
  assert.equal(verifiedClaimEmail({ email, email_verified: "true" }), email);
  for (const email_verified of [undefined, false, "false"]) assert.equal(verifiedClaimEmail({ email, email_verified }), undefined);
});

test("only the allowlisted owner on the same origin reaches Money OS", async (t) => {
  const listen = async (server: Server) => {
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    t.after(() => server.close());
    return `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  };
  const forwarded: Array<{ url?: string; authorization?: string; body: string }> = [];
  const upstream = await listen(createServer(async (request, response) => {
    let body = "";
    for await (const chunk of request) body += chunk;
    forwarded.push({ url: request.url, authorization: request.headers.authorization, body });
    response.setHeader("content-type", "application/json").end('{"ranked":[]}');
  }));
  const settings: Record<string, string> = {
    AUTH_SESSION_SECRET: "s".repeat(48),
    MONEY_OS_OWNER_EMAILS: "owner@example.com",
    MONEY_OS_INTERNAL_BASE_URL: upstream,
    MONEY_OS_INTERNAL_API_TOKEN: "i".repeat(40),
  };
  const previous = Object.fromEntries(Object.keys(settings).map((key) => [key, process.env[key]]));
  Object.assign(process.env, settings);
  t.after(() => {
    for (const [key, value] of Object.entries(previous)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });
  const app = express().use(express.json());
  registerMoneyOsProxyRoutes(app);
  const base = await listen(createServer(app));
  const session = (email?: string) => {
    const payload = { provider: "google", sub: "subject", email, exp: Math.floor(Date.now() / 1000) + 600 };
    const body = Buffer.from(JSON.stringify(payload)).toString("base64url");
    return `buddy_auth_session=${body}.${createHmac("sha256", settings.AUTH_SESSION_SECRET).update(body).digest("base64url")}`;
  };
  const rank = (cookie: string, site = "same-origin") => fetch(`${base}/api/money-os/opportunities/rank`, {
    method: "POST",
    headers: { "content-type": "application/json", "sec-fetch-site": site, cookie },
    body: '{"opportunities":[]}',
  });

  assert.equal((await rank("")).status, 401);
  assert.equal((await rank(session("stranger@example.com"))).status, 403);
  assert.equal((await rank(session())).status, 403);
  assert.equal((await rank(session("owner@example.com"), "cross-site")).status, 403);
  assert.equal(forwarded.length, 0);

  assert.equal((await rank(session("owner@example.com"))).status, 200);
  assert.deepEqual(forwarded, [{ url: "/api/opportunities/rank", authorization: `Bearer ${"i".repeat(40)}`, body: '{"opportunities":[]}' }]);
});
