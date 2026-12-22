import type { Express, Request, Response } from "express";
import { rateLimit } from "express-rate-limit";
import { resolve } from "node:path";
import { getAuthenticatedOAuthIdentity, isSameOriginRequest } from "./oauth-login";

const moneyOsRateLimit = rateLimit({
  windowMs: 60_000,
  limit: 60,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: "Money OS request limit reached. Try again shortly." },
});
const moneyOsScanRateLimit = rateLimit({
  windowMs: 5 * 60_000,
  limit: 1,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: "A discovery scan was already requested recently. Wait five minutes." },
});
const moneyOsTravelRateLimit = rateLimit({
  windowMs: 60_000,
  limit: 10,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: "Travel search limit reached. Try again shortly." },
});

function allowedOwner(request: Request): boolean {
  const identity = getAuthenticatedOAuthIdentity(request);
  if (!identity?.email) return false;
  const allowed = (process.env.MONEY_OS_OWNER_EMAILS || "")
    .split(",")
    .map(value => value.trim().toLowerCase())
    .filter(Boolean);
  return allowed.length > 0 && allowed.includes(identity.email.toLowerCase());
}

function sameOriginBrowserRequest(request: Request): boolean {
  const fetchSite = request.get("sec-fetch-site");
  if (fetchSite) return fetchSite === "same-origin";
  if (isSameOriginRequest(request)) return true;
  const referer = request.get("referer");
  const host = request.get("host");
  if (!referer || !host) return false;
  try { return new URL(referer).host.toLowerCase() === host.toLowerCase(); }
  catch { return false; }
}

function requireMoneyOsOwner(request: Request, response: Response, requireSameOrigin = true): boolean {
  if (!getAuthenticatedOAuthIdentity(request)) {
    response.status(401).json({ error: "Sign in with your DreamCo account to access Money OS." });
    return false;
  }
  if (!allowedOwner(request)) {
    response.status(403).json({ error: "This account is not on the configured Money OS owner allowlist." });
    return false;
  }
  if (requireSameOrigin && !sameOriginBrowserRequest(request)) {
    response.status(403).json({ error: "Cross-origin Money OS requests are not permitted." });
    return false;
  }
  return true;
}

function moneyOsTarget(path: string): { url: URL; token: string } | null {
  const baseValue = process.env.MONEY_OS_INTERNAL_BASE_URL;
  const token = process.env.MONEY_OS_INTERNAL_API_TOKEN;
  if (!baseValue || !token || Buffer.byteLength(token, "utf8") < 32) return null;
  try {
    const base = new URL(baseValue);
    if (base.username || base.password || base.search || base.hash || base.pathname !== "/") return null;
    if (process.env.NODE_ENV === "production" && base.protocol !== "https:") return null;
    if (base.protocol !== "https:" && !(base.protocol === "http:" && ["localhost", "127.0.0.1"].includes(base.hostname))) return null;
    return { url: new URL(path, base.origin), token };
  } catch { return null; }
}

async function forwardMoneyOs(request: Request, response: Response, path: string, method: "GET" | "POST", timeoutMs = 35_000): Promise<void> {
  const target = moneyOsTarget(path);
  if (!target) {
    response.status(503).json({ error: "Money OS internal service connection is not configured." });
    return;
  }
  try {
    const upstream = await fetch(target.url, {
      method,
      redirect: "error",
      headers: {
        authorization: "Bearer " + target.token,
        accept: "application/json",
        ...(method === "POST" ? { "content-type": "application/json" } : {}),
      },
      body: method === "POST" ? JSON.stringify(request.body || {}) : undefined,
      signal: AbortSignal.timeout(timeoutMs),
    });
    const payload = await upstream.json().catch(() => ({ error: "Money OS returned an invalid response." })) as Record<string, any>;
    let status = upstream.status;
    if (path === "/ready") {
      const rootBlockers: string[] = [];
      if (!process.env.STRIPE_WEBHOOK_SECRET) rootBlockers.push("DreamPayments root Stripe webhook signing secret is not configured");
      const rootStripeSecret = process.env.STRIPE_SECRET_KEY || process.env.STRIPE_LIVE_SECRET_KEY;
      if (!rootStripeSecret || !rootStripeSecret.startsWith("sk_live_")) rootBlockers.push("DreamPayments root Stripe secret key must be a live-mode secret key");
      if (rootBlockers.length) {
        payload.blockers = [...new Set([...(Array.isArray(payload.blockers) ? payload.blockers : []), ...rootBlockers])];
        payload.ready = false;
        payload.status = "blocked";
        status = 503;
      }
    }
    response.set("Cache-Control", "no-store");
    response.status(status).json(payload);
  } catch {
    response.status(502).json({ error: "Money OS internal service could not be reached." });
  }
}

export function encodeMoneyOsRouteParam(value: string | string[]): string {
  if (Array.isArray(value)) {
    if (value.length !== 1) {
      throw new Error("Money OS route parameter must be singular");
    }
    return encodeURIComponent(value[0]);
  }
  return encodeURIComponent(value);
}

export function registerMoneyOsProxyRoutes(app: Express): void {
  app.get("/money-os", (request, response) => {
    if (!getAuthenticatedOAuthIdentity(request)) {
      response.redirect("/api/auth/google/start");
      return;
    }
    if (!allowedOwner(request)) {
      response.status(403).send("This account is not on the configured Money OS owner allowlist.");
      return;
    }
    response.set("Cache-Control", "no-store");
    response.sendFile(resolve(process.cwd(), "money_os/dashboard.html"));
  });

  const get = (route: string, upstream: (request: Request) => string, limiter = moneyOsRateLimit) => {
    app.get(route, limiter, async (request, response) => {
      if (!requireMoneyOsOwner(request, response)) return;
      await forwardMoneyOs(request, response, upstream(request), "GET");
    });
  };
  const post = (route: string, upstream: string | ((request: Request) => string), limiter = moneyOsRateLimit, timeoutMs = 35_000) => {
    app.post(route, limiter, async (request, response) => {
      if (!requireMoneyOsOwner(request, response)) return;
      await forwardMoneyOs(request, response, typeof upstream === "function" ? upstream(request) : upstream, "POST", timeoutMs);
    });
  };

  get("/api/money-os/health", () => "/health");
  get("/api/money-os/ready", () => "/ready");
  get("/api/money-os/opportunities", request => {
    const limit = Math.max(1, Math.min(200, Number(request.query.limit) || 100));
    return "/api/opportunities?limit=" + limit;
  });
  get("/api/money-os/opportunities/evaluated", () => "/api/opportunities/evaluated");
  get("/api/money-os/opportunities/:ideaId/revenue", request => "/api/opportunities/" + encodeMoneyOsRouteParam(request.params.ideaId) + "/revenue");
  get("/api/money-os/resources", () => "/api/resources");
  get("/api/money-os/roles", () => "/api/roles");
  get("/api/money-os/travel/flights/offers/:offerId/refresh", request => "/api/travel/flights/offers/" + encodeMoneyOsRouteParam(request.params.offerId) + "/refresh", moneyOsTravelRateLimit);

  post("/api/money-os/run", "/api/run", moneyOsScanRateLimit, 90_000);
  post("/api/money-os/opportunities/evaluate", "/api/opportunities/evaluate");
  post("/api/money-os/opportunities/:ideaId/sales-preview", request => "/api/opportunities/" + encodeMoneyOsRouteParam(request.params.ideaId) + "/sales-preview");
  post("/api/money-os/roles/match", "/api/roles/match");
  post("/api/money-os/travel/flights/search", "/api/travel/flights/search", moneyOsTravelRateLimit);
  post("/api/money-os/travel/compare", "/api/travel/compare");
  post("/api/money-os/travel/proposals", "/api/travel/proposals");
}
