import type { NextFunction, Request, RequestHandler, Response } from "express";
import { rateLimit } from "express-rate-limit";
import { billingOwnerAuthorized } from "./billing-auth";
import { getLocalTestEntitlement } from "./local-test-entitlement";
import { readBuddyAuthSession } from "./oauth-login";
import { ownerActionAuthorized } from "./owner-action-auth";

/**
 * Default-deny authentication for `/api`.
 *
 * A request passes when it is on the public allowlist, or carries a credential the server
 * already issues: the sealed sign-in cookie, OWNER_ACTION_TOKEN, or OWNER_BILLING_TOKEN.
 * Routes keep their own owner, account, and same-origin checks; this guard only makes sure
 * that a route without one is never open by accident. With no secrets configured, every
 * request that is not public is rejected.
 */
export type PublicApiRoute = {
  methods: readonly string[];
  pattern: RegExp;
  reason: string;
};

const READ = ["GET", "HEAD"] as const;
const POST = ["POST"] as const;

/** Published catalogs: the same for every visitor, no account data, no provider call. */
const PUBLIC_CATALOGS = [
  "/api/buddy/ai-organizations",
  "/api/buddy/behavior/catalog",
  "/api/buddy/calculators",
  "/api/buddy/connected-life/catalog",
  "/api/buddy/creative-production-group",
  "/api/buddy/creator-showrunner",
  "/api/buddy/distribution",
  "/api/buddy/divisions/production-registry",
  "/api/buddy/expert-mode/catalog",
  "/api/buddy/features",
  "/api/buddy/government/resources",
  "/api/buddy/lead-system",
  "/api/buddy/media/engines",
  "/api/buddy/media/quality/catalog",
  "/api/buddy/model-benchmarks/catalog-audit",
  "/api/buddy/models/connections",
  "/api/buddy/models/demand-ontology",
  "/api/buddy/models/encyclopedia",
  "/api/buddy/models/progress",
  "/api/buddy/open-core/catalog",
  "/api/buddy/open-core/learning-strategies",
  "/api/buddy/open-model-lab/catalog",
  "/api/buddy/open-secure-ai-defense/catalog",
  "/api/buddy/platform-expansion",
  "/api/buddy/practice/catalog",
  "/api/buddy/repository-test-registry",
  "/api/buddy/resources/onboarding-catalog",
  "/api/buddy/self-improvement/catalog",
  "/api/buddy/workforce",
  "/api/data-packages",
  "/api/voice/voices",
] as const;

const exact = (path: string) => new RegExp(`^${path.replace(/[.*+?^${}()|[\]\\/-]/g, "\\$&")}$`);

/** Matching is exact and case-sensitive, so look-alike paths need a credential. */
export const API_PUBLIC_ALLOWLIST: readonly PublicApiRoute[] = [
  { methods: READ, pattern: /^\/api\/health$/, reason: "Liveness probe; returns no secrets." },
  { methods: READ, pattern: /^\/api\/ready$/, reason: "Readiness probe; reports configured or not configured only." },
  { methods: READ, pattern: /^\/api\/bots$/, reason: "Public bot catalog; visitors do not receive bot instructions." },
  { methods: READ, pattern: /^\/api\/bots\/division\/[^/]+$/, reason: "Public bot catalog by division; same limits." },
  { methods: READ, pattern: /^\/api\/empire\/(?:overview|divisions)$/, reason: "Public counts of bots and tasks by division." },
  { methods: READ, pattern: /^\/api\/fleet\/runtime\/health$/, reason: "Public fleet status summary." },
  { methods: READ, pattern: /^\/api\/local-test\/status$/, reason: "Registered only in local test mode." },
  { methods: POST, pattern: /^\/api\/stripe\/webhook$/, reason: "Called by Stripe and verified by its signature." },
  {
    methods: POST,
    pattern: /^\/api\/buddy\/mobile-bridge\/[^/]+\/[^/]+\/webhook$/,
    reason: "Called by a registered phone and verified by that device's signature.",
  },
  { methods: READ, pattern: /^\/api\/gmail\/connect\/callback$/, reason: "Google redirect target; checks the session and signed state itself." },
  { methods: READ, pattern: /^\/api\/auth\/providers$/, reason: "The sign-in page lists providers before a session exists." },
  { methods: READ, pattern: /^\/api\/auth\/[a-z]+\/start$/, reason: "Starts sign-in; rate limited." },
  { methods: READ, pattern: /^\/api\/auth\/[a-z]+\/callback$/, reason: "Creates the session after verifying the signed state." },
  { methods: READ, pattern: /^\/api\/auth\/session$/, reason: "Tells the page whether the visitor is signed in." },
  { methods: POST, pattern: /^\/api\/auth\/sign-out$/, reason: "Only clears the caller's own cookie." },
  { methods: READ, pattern: /^\/api\/stripe\/products$/, reason: "Public pricing page: active products and prices only." },
  { methods: READ, pattern: /^\/api\/stripe\/publishable-key$/, reason: "The key that Stripe intends for browsers." },
  { methods: READ, pattern: /^\/api\/stripe\/checkout-availability$/, reason: "Tells the pricing page whether checkout is on; cached." },
  { methods: POST, pattern: /^\/api\/signup-handoffs$/, reason: "New visitors have no account yet; limited to five an hour." },
  { methods: POST, pattern: /^\/api\/buddy\/route-capability$/, reason: "The public chat page picks a tool with it; computes locally and runs nothing." },
  { methods: READ, pattern: /^\/api\/superbots\/?$/, reason: "Public planning catalog; rate limited." },
  { methods: POST, pattern: /^\/api\/superbots\/plan$/, reason: "Public planner; computes locally and is rate limited." },
  ...PUBLIC_CATALOGS.map((path) => ({ methods: READ, pattern: exact(path), reason: "Published catalog without account data." })),
];

const fullPath = (req: Request) => `${req.baseUrl || ""}${req.path || ""}`;

export function isPublicApiRequest(req: Request): boolean {
  const path = fullPath(req);
  const method = req.method.toUpperCase();
  return API_PUBLIC_ALLOWLIST.some((route) => route.methods.includes(method) && route.pattern.test(path));
}

const LOOPBACK_ADDRESSES = new Set(["127.0.0.1", "::1", "::ffff:127.0.0.1"]);
const LOOPBACK_HOST = /^(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i;

/**
 * The laptop app has no sign-in provider. Its local test mode is never available in production,
 * and it only counts for a page served by, and opened on, the same computer.
 */
export function isLocalTestRequest(req: Request): boolean {
  if (!getLocalTestEntitlement()) return false;
  if (!LOOPBACK_ADDRESSES.has(req.socket.remoteAddress ?? "")) return false;
  if (req.headers["x-forwarded-for"] || req.headers.forwarded) return false;
  const host = req.headers.host ?? "";
  if (!LOOPBACK_HOST.test(host)) return false;
  const site = req.headers["sec-fetch-site"];
  if (site && site !== "same-origin" && site !== "none") return false;
  return !req.headers.origin || req.headers.origin === `http://${host}`;
}

export function apiRequestAuthenticated(req: Request): boolean {
  return (
    Boolean(readBuddyAuthSession(req)) || ownerActionAuthorized(req) || billingOwnerAuthorized(req) || isLocalTestRequest(req)
  );
}

/** Counts only requests that are about to be rejected, so signed-in callers are never slowed. */
export const apiAuthFailureRateLimit = rateLimit({
  windowMs: 15 * 60 * 1000,
  limit: 300,
  standardHeaders: "draft-8",
  legacyHeaders: false,
  skip: (req) => isPublicApiRequest(req) || apiRequestAuthenticated(req),
  message: { error: "Too many requests without sign-in. Wait before trying again." },
});

/** Mount with `app.use("/api", ...)` before any `/api` route that is not public. */
export function requireApiAuth(): RequestHandler {
  return (req: Request, res: Response, next: NextFunction) => {
    if (isPublicApiRequest(req) || apiRequestAuthenticated(req)) return next();
    res.setHeader("WWW-Authenticate", 'Bearer realm="dreamco-api"');
    return res.status(401).json({ error: "Sign in to use this.", message: "Sign in to use this.", code: "sign_in_required" });
  };
}
