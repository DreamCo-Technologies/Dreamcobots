import type { Express, Request, Response } from "express";
import { createCipheriv, createDecipheriv, createHash, createPublicKey, randomBytes, timingSafeEqual, verify } from "node:crypto";
import { pool } from "./db";
import { getAuthenticatedOAuthIdentity, isSameOriginRequest } from "./oauth-login";
import { rateLimit } from "express-rate-limit";

const GMAIL_READ_SCOPE = "https://www.googleapis.com/auth/gmail.readonly";

function scopesForConsent(consent: { draftConsent: boolean; labelsConsent: boolean }): string[] {
  if (consent.draftConsent || consent.labelsConsent) throw new Error("Gmail write scopes are disabled until the owner-approval workflow is verified");
  return [GMAIL_READ_SCOPE];
}
const GOOGLE_ISSUERS = new Set(["accounts.google.com", "https://accounts.google.com"]);
const MAX_PUSH_BYTES = 64 * 1024;
const MAX_JWKS_AGE_MS = 60 * 60 * 1000;
const stateLimit = rateLimit({ windowMs: 60_000, limit: 10, standardHeaders: true, legacyHeaders: false });
const callbackLimit = rateLimit({ windowMs: 60_000, limit: 30, standardHeaders: true, legacyHeaders: false });
const pushLimit = rateLimit({ windowMs: 60_000, limit: 600, standardHeaders: true, legacyHeaders: false });
const workerLimit = rateLimit({ windowMs: 60_000, limit: 1200, standardHeaders: true, legacyHeaders: false });

type GoogleJwk = { kid?: string; kty?: string; alg?: string; use?: string; n?: string; e?: string };
type GoogleClaims = { iss?: string; aud?: string | string[]; sub?: string; email?: string; email_verified?: boolean; exp?: number; iat?: number };
type TokenResponse = { access_token?: string; refresh_token?: string; expires_in?: number; scope?: string; token_type?: string; error?: string };

let jwksCache: { expiresAt: number; keys: GoogleJwk[] } | undefined;

function requiredEnv(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`${name} is not configured`);
  return value;
}

function encryptionKey(): Buffer {
  const encoded = requiredEnv("BUDDY_GMAIL_TOKEN_ENCRYPTION_KEY");
  if (!/^[A-Za-z0-9_-]{43}$/.test(encoded)) throw new Error("Gmail token encryption key must be 32-byte base64url");
  const key = Buffer.from(encoded, "base64url");
  if (key.length !== 32) throw new Error("Gmail token encryption key must decode to 32 bytes");
  return key;
}

function encryptRefreshToken(ownerId: string, refreshToken: string) {
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", encryptionKey(), iv);
  cipher.setAAD(Buffer.from(ownerId, "utf8"));
  const ciphertext = Buffer.concat([cipher.update(refreshToken, "utf8"), cipher.final()]);
  return { ciphertext: ciphertext.toString("base64url"), iv: iv.toString("base64url"), tag: cipher.getAuthTag().toString("base64url") };
}

function encryptOwnerPayload(ownerId: string, purpose: string, plaintext: string) {
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", encryptionKey(), iv);
  cipher.setAAD(Buffer.from(ownerId + ":" + purpose, "utf8"));
  const ciphertext = Buffer.concat([cipher.update(plaintext, "utf8"), cipher.final()]);
  return { ciphertext: ciphertext.toString("base64url"), iv: iv.toString("base64url"), tag: cipher.getAuthTag().toString("base64url") };
}

function decryptOwnerPayload(ownerId: string, purpose: string, row: { triage_ciphertext: string; triage_iv: string; triage_tag: string }): string {
  const decipher = createDecipheriv("aes-256-gcm", encryptionKey(), Buffer.from(row.triage_iv, "base64url"));
  decipher.setAAD(Buffer.from(ownerId + ":" + purpose, "utf8"));
  decipher.setAuthTag(Buffer.from(row.triage_tag, "base64url"));
  return Buffer.concat([
    decipher.update(Buffer.from(row.triage_ciphertext, "base64url")),
    decipher.final(),
  ]).toString("utf8");
}

function decryptRefreshToken(ownerId: string, row: { refresh_token_ciphertext: string; refresh_token_iv: string; refresh_token_tag: string }): string {
  const decipher = createDecipheriv("aes-256-gcm", encryptionKey(), Buffer.from(row.refresh_token_iv, "base64url"));
  decipher.setAAD(Buffer.from(ownerId, "utf8"));
  decipher.setAuthTag(Buffer.from(row.refresh_token_tag, "base64url"));
  return Buffer.concat([
    decipher.update(Buffer.from(row.refresh_token_ciphertext, "base64url")),
    decipher.final(),
  ]).toString("utf8");
}

function callbackUrl(): string {
  const configured = new URL(requiredEnv("BUDDY_GMAIL_REDIRECT_URI"));
  if (configured.protocol !== "https:" && process.env.NODE_ENV === "production") throw new Error("Gmail OAuth redirect URI must use HTTPS in production");
  if (configured.pathname !== "/api/integrations/gmail/oauth/callback" || configured.search || configured.hash) throw new Error("Gmail OAuth redirect URI must exactly match the registered callback route");
  return configured.toString();
}

function safeOwnerId(value: string): string {
  if (!/^oauth_[a-f0-9]{48}$/.test(value)) throw new Error("invalid authenticated owner identifier");
  return value;
}

async function withService<T>(service: "gmail_pubsub_ingress" | "gmail_worker", fn: (client: import("pg").PoolClient) => Promise<T>): Promise<T> {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    await client.query("SELECT set_config('app.gmail_service_role', $1, true)", [service]);
    const result = await fn(client);
    await client.query("COMMIT");
    return result;
  } catch (error) {
    await client.query("ROLLBACK").catch(() => undefined);
    throw error;
  } finally {
    client.release();
  }
}

async function withOwner<T>(ownerId: string, fn: (client: import("pg").PoolClient) => Promise<T>): Promise<T> {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    await client.query("SELECT set_config('app.owner_id', $1, true)", [safeOwnerId(ownerId)]);
    const result = await fn(client);
    await client.query("COMMIT");
    return result;
  } catch (error) {
    await client.query("ROLLBACK").catch(() => undefined);
    throw error;
  } finally {
    client.release();
  }
}

async function exchangeCode(code: string): Promise<TokenResponse> {
  const body = new URLSearchParams({
    code, client_id: requiredEnv("BUDDY_GMAIL_CLIENT_ID"),
    client_secret: requiredEnv("BUDDY_GMAIL_CLIENT_SECRET"),
    redirect_uri: callbackUrl(), grant_type: "authorization_code",
  });
  const response = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body,
    signal: AbortSignal.timeout(15_000),
  });
  const data = await response.json().catch(() => ({})) as TokenResponse;
  if (!response.ok || data.token_type?.toLowerCase() !== "bearer" || !data.access_token) {
    throw new Error("Google did not complete the Gmail OAuth token exchange");
  }
  return data;
}

async function fetchGmailProfile(accessToken: string): Promise<{ emailAddress: string; historyId?: string }> {
  const response = await fetch("https://gmail.googleapis.com/gmail/v1/users/me/profile", {
    headers: { Authorization: `Bearer ${accessToken}`, Accept: "application/json" },
    signal: AbortSignal.timeout(10_000),
  });
  if (!response.ok) throw new Error("Unable to verify the connected Gmail mailbox");
  const value = await response.json() as { emailAddress?: string; historyId?: string };
  if (!value.emailAddress || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.emailAddress)) throw new Error("Google returned an invalid Gmail address");
  return { emailAddress: value.emailAddress, historyId: value.historyId };
}

async function loadGoogleJwks(): Promise<GoogleJwk[]> {
  if (jwksCache && jwksCache.expiresAt > Date.now()) return jwksCache.keys;
  const response = await fetch("https://www.googleapis.com/oauth2/v3/certs", {
    headers: { Accept: "application/json" }, signal: AbortSignal.timeout(10_000),
  });
  if (!response.ok) throw new Error("Google signing-key service unavailable");
  const payload = await response.json() as { keys?: GoogleJwk[] };
  if (!Array.isArray(payload.keys) || payload.keys.length === 0) throw new Error("Google signing keys are invalid");
  jwksCache = { keys: payload.keys, expiresAt: Date.now() + MAX_JWKS_AGE_MS };
  return payload.keys;
}

function decodeJwtPart(part: string): Record<string, unknown> {
  const parsed: unknown = JSON.parse(Buffer.from(part, "base64url").toString("utf8"));
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("Malformed JWT");
  return parsed as Record<string, unknown>;
}

async function verifyGooglePushJwt(token: string): Promise<GoogleClaims> {
  if (token.length > 12_000) throw new Error("Push token too large");
  const pieces = token.split(".");
  if (pieces.length !== 3) throw new Error("Malformed Google push token");
  const header = decodeJwtPart(pieces[0]);
  const claims = decodeJwtPart(pieces[1]) as GoogleClaims;
  if (header.alg !== "RS256" || typeof header.kid !== "string" || (header.typ !== undefined && header.typ !== "JWT")) throw new Error("Unsupported push-token signature");
  let jwk = (await loadGoogleJwks()).find((key) => key.kid === header.kid && key.kty === "RSA" && (!key.alg || key.alg === "RS256") && (!key.use || key.use === "sig"));
  if (!jwk) {
    jwksCache = undefined;
    jwk = (await loadGoogleJwks()).find((key) => key.kid === header.kid && key.kty === "RSA" && (!key.alg || key.alg === "RS256"));
  }
  if (!jwk) throw new Error("Unknown Google signing key");
  const signature = Buffer.from(pieces[2], "base64url");
  const signed = Buffer.from(`${pieces[0]}.${pieces[1]}`);
  if (!verify("RSA-SHA256", signed, createPublicKey({ key: jwk as JsonWebKey, format: "jwk" }), signature)) throw new Error("Google push-token signature is invalid");
  const audience = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
  const now = Math.floor(Date.now() / 1000);
  const expectedEmail = requiredEnv("BUDDY_GMAIL_PUBSUB_SERVICE_ACCOUNT_EMAIL").toLowerCase();
  if (!claims.iss || !GOOGLE_ISSUERS.has(claims.iss) || typeof claims.sub !== "string" || !claims.sub ||
      !audience.includes(requiredEnv("BUDDY_GMAIL_PUBSUB_AUDIENCE")) ||
      claims.email?.toLowerCase() !== expectedEmail || claims.email_verified !== true ||
      !Number.isInteger(claims.exp) || !Number.isInteger(claims.iat) ||
      (claims.exp as number) <= now || (claims.iat as number) > now + 30 ||
      now - (claims.iat as number) > 3600) {
    throw new Error("Google push-token claims failed audience, identity, or time validation");
  }
  return claims;
}

function workerAuthorized(request: Request): boolean {
  const provided = bearerToken(request);
  const expected = process.env.BUDDY_GMAIL_WORKER_SHARED_SECRET ?? "";
  if (!provided || !/^[A-Za-z0-9_-]{43,128}$/.test(expected)) return false;
  const left = Buffer.from(provided, "utf8");
  const right = Buffer.from(expected, "utf8");
  return left.length === right.length && timingSafeEqual(left, right);
}

function bearerToken(request: Request): string | undefined {
  const header = request.header("authorization") ?? "";
  const match = /^Bearer ([A-Za-z0-9._~-]+)$/.exec(header);
  return match?.[1];
}

export function registerGmailOAuthRoutes(app: Express): void {
  app.post("/api/integrations/gmail/oauth/start", stateLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store, private");
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required" });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    try {
      if (!req.body || typeof req.body !== "object" || Array.isArray(req.body) ||
          req.body.contentConsent !== true ||
          (req.body.draftConsent !== undefined && typeof req.body.draftConsent !== "boolean") ||
          (req.body.labelsConsent !== undefined && typeof req.body.labelsConsent !== "boolean")) {
        return res.status(400).json({ error: "Explicit content-access consent is required; draft and label permissions are optional." });
      }
      const draftConsent = req.body.draftConsent === true;
      const labelsConsent = req.body.labelsConsent === true;
      if (draftConsent || labelsConsent) {
        return res.status(409).json({ error: "Gmail write scopes are disabled until the separate owner-approval workflow is implemented and verified." });
      }
      const state = randomBytes(32).toString("base64url");
      const stateHash = createHash("sha256").update(state).digest("hex");
      const expiresAt = new Date(Date.now() + 10 * 60 * 1000);
      await pool.query("DELETE FROM gmail_oauth_states WHERE expires_at <= NOW()");
      await pool.query(
        "INSERT INTO gmail_oauth_states (state_sha256, owner_id, content_consent, draft_consent, labels_consent, expires_at) VALUES ($1, $2, true, $3, $4, $5)",
        [stateHash, safeOwnerId(identity.ownerId), draftConsent, labelsConsent, expiresAt],
      );
      const params = new URLSearchParams({
        client_id: requiredEnv("BUDDY_GMAIL_CLIENT_ID"),
        redirect_uri: callbackUrl(),
        response_type: "code",
        scope: scopesForConsent({ draftConsent, labelsConsent }).join(" "),
        access_type: "offline",
        prompt: "consent",
        include_granted_scopes: "false",
        state,
      });
      return res.json({ authorizationUrl: `https://accounts.google.com/o/oauth2/v2/auth?${params.toString()}`, expiresInSeconds: 600, scopes: scopesForConsent({ draftConsent, labelsConsent }), sendScopeRequested: false, providerScopeCanSend: false, buddySendActionImplemented: false });
    } catch {
      return res.status(503).json({ error: "Gmail OAuth is not configured or temporarily unavailable." });
    }
  });

  app.get("/api/integrations/gmail/oauth/callback", callbackLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store, private");
    const state = typeof req.query.state === "string" ? req.query.state : "";
    const code = typeof req.query.code === "string" ? req.query.code : "";
    if (!state || state.length > 256 || !code || code.length > 4096 || req.query.error) return res.status(400).send("Gmail connection was not completed. Return to Buddy and try again.");
    try {
      const stateHash = createHash("sha256").update(state).digest("hex");
      const consumed = await pool.query<{ owner_id: string; content_consent: boolean; draft_consent: boolean; labels_consent: boolean; expires_at: Date }>(
        "DELETE FROM gmail_oauth_states WHERE state_sha256 = $1 AND expires_at > NOW() RETURNING owner_id, content_consent, draft_consent, labels_consent, expires_at",
        [stateHash],
      );
      const stateRow = consumed.rows[0];
      const ownerId = stateRow?.owner_id;
      if (!ownerId || stateRow?.content_consent !== true || stateRow.draft_consent || stateRow.labels_consent) return res.status(400).send("Gmail connection state expired or was already used.");
      safeOwnerId(ownerId);
      const tokens = await exchangeCode(code);
      if (!tokens.refresh_token) throw new Error("Google did not issue an offline refresh token");
      const granted = new Set((tokens.scope ?? "").split(/\s+/).filter(Boolean));
      const expectedScopes = scopesForConsent({ draftConsent: stateRow.draft_consent, labelsConsent: stateRow.labels_consent });
      if (granted.size !== expectedScopes.length || !expectedScopes.every((scope) => granted.has(scope)) || granted.has("https://www.googleapis.com/auth/gmail.send")) throw new Error("Google did not grant the exact least-privilege Gmail scope set");
      const profile = await fetchGmailProfile(tokens.access_token!);
      const encrypted = encryptRefreshToken(ownerId, tokens.refresh_token);
      await withOwner(ownerId, async (client) => {
        await client.query(
          `INSERT INTO gmail_connections
            (owner_id, gmail_email, refresh_token_ciphertext, refresh_token_iv, refresh_token_tag, granted_scopes, history_id, content_consent, draft_consent, labels_consent, status, connected_at, updated_at)
           VALUES ($1,$2,$3,$4,$5,$6,$7,true,$8,$9,'connected',NOW(),NOW())
           ON CONFLICT (owner_id) DO UPDATE SET
             gmail_email=EXCLUDED.gmail_email,
             refresh_token_ciphertext=EXCLUDED.refresh_token_ciphertext,
             refresh_token_iv=EXCLUDED.refresh_token_iv,
             refresh_token_tag=EXCLUDED.refresh_token_tag,
             granted_scopes=EXCLUDED.granted_scopes,
             history_id=EXCLUDED.history_id,
             content_consent=EXCLUDED.content_consent,
             draft_consent=EXCLUDED.draft_consent,
             labels_consent=EXCLUDED.labels_consent,
             status='connected', connected_at=NOW(), updated_at=NOW()`,
          [ownerId, profile.emailAddress.toLowerCase(), encrypted.ciphertext, encrypted.iv, encrypted.tag, [...granted], profile.historyId ?? null, stateRow.draft_consent, stateRow.labels_consent],
        );
      });
      return res.redirect("/buddy-command-center.html?gmail=connected");
    } catch {
      return res.redirect("/buddy-command-center.html?gmail=connection_failed");
    }
  });

  app.get("/api/integrations/gmail/connection", async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store, private");
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    try {
      const result = await withOwner(identity.ownerId, (client) => client.query(
        "SELECT gmail_email, granted_scopes, content_consent, draft_consent, labels_consent, status, connected_at, history_id, watch_expiration FROM gmail_connections WHERE owner_id=$1",
        [identity.ownerId],
      ));
      const row = result.rows[0];
      return res.json({ connected: Boolean(row && row.status === "connected"), connection: row ? { email: row.gmail_email, scopes: row.granted_scopes, contentConsent: row.content_consent, draftConsent: row.draft_consent, labelsConsent: row.labels_consent, status: row.status, connectedAt: row.connected_at, historyCursorPresent: Boolean(row.history_id), watchExpiration: row.watch_expiration } : null, sendScopeRequested: false, providerScopeCanSend: false, buddySendActionImplemented: false });
    } catch {
      return res.status(503).json({ error: "Gmail connection status is unavailable." });
    }
  });

  app.get("/api/integrations/gmail/triage", async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store, private");
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    try {
      const result = await withOwner(identity.ownerId, (client) => client.query(
        "SELECT thread_id, latest_message_id, intent, triage_ciphertext, triage_iv, triage_tag, confidence, created_at FROM gmail_triage_results WHERE owner_id=$1 ORDER BY created_at DESC LIMIT 100",
        [identity.ownerId],
      ));
      const rows = result.rows.map((row) => {
        const payload = JSON.parse(decryptOwnerPayload(identity.ownerId, "gmail-triage-v1", row));
        return {
          thread_id: row.thread_id,
          latest_message_id: row.latest_message_id,
          intent: row.intent,
          executive_summary: typeof payload.executiveSummary === "string" ? payload.executiveSummary : "Summary unavailable.",
          action_items: Array.isArray(payload.actionItems) ? payload.actionItems : [],
          confidence: row.confidence,
          created_at: row.created_at,
        };
      });
      return res.json({ results: rows });
    } catch {
      return res.status(503).json({ error: "Gmail triage results are unavailable" });
    }
  });

  app.delete("/api/integrations/gmail/connection", async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store, private");
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required" });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    try {
      // Best-effort Google revocation; local credential deletion is authoritative even if Google is unreachable.
      try {
        const stored = await withOwner(identity.ownerId, async (client) => {
          const result = await client.query(
            "SELECT refresh_token_ciphertext, refresh_token_iv, refresh_token_tag FROM gmail_connections WHERE owner_id=$1",
            [identity.ownerId],
          );
          return result.rows[0] ?? null;
        });
        if (stored) {
          const refreshToken = decryptRefreshToken(identity.ownerId, stored);
          await fetch("https://oauth2.googleapis.com/revoke", {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: new URLSearchParams({ token: refreshToken }),
            signal: AbortSignal.timeout(5_000),
          }).catch(() => undefined);
        }
      } catch {
        // Continue with local deletion even if revocation cannot be completed.
      }
      await withOwner(identity.ownerId, async (client) => {
        await client.query("DELETE FROM gmail_connections WHERE owner_id=$1", [identity.ownerId]);
      });
      return res.status(204).end();
    } catch {
      return res.status(503).json({ error: "Gmail disconnection could not be completed." });
    }
  });

  app.post("/api/integrations/gmail/pubsub", pushLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    const rawLength = Number(req.header("content-length") ?? 0);
    const parsedLength = Buffer.isBuffer(req.rawBody) ? req.rawBody.length : 0;
    if (rawLength > MAX_PUSH_BYTES || parsedLength > MAX_PUSH_BYTES) return res.status(413).json({ error: "Payload too large" });
    const token = bearerToken(req);
    if (!token) return res.status(401).json({ error: "Google Pub/Sub bearer token required" });
    try {
      await verifyGooglePushJwt(token);
    } catch {
      return res.status(401).json({ error: "Google Pub/Sub identity could not be verified" });
    }
    const body = req.body as { subscription?: unknown; message?: { messageId?: unknown; data?: unknown; publishTime?: unknown } };
    if (!body || typeof body !== "object" || Array.isArray(body)) return res.status(400).json({ error: "Invalid Pub/Sub envelope" });
    try {
      const expectedSubscription = requiredEnv("BUDDY_GMAIL_PUBSUB_SUBSCRIPTION");
      if (body.subscription !== expectedSubscription) return res.status(403).json({ error: "Unexpected Pub/Sub subscription" });
      const message = body.message;
      if (!message || typeof message.messageId !== "string" || !/^[A-Za-z0-9_-]{1,256}$/.test(message.messageId) ||
          typeof message.data !== "string" || message.data.length > 12_000) return res.status(400).json({ error: "Invalid Pub/Sub message" });
      let decoded: { emailAddress?: unknown; historyId?: unknown };
      try {
        decoded = JSON.parse(Buffer.from(message.data, "base64").toString("utf8")) as { emailAddress?: unknown; historyId?: unknown };
      } catch {
        return res.status(400).json({ error: "Invalid Gmail notification payload" });
      }
      if (typeof decoded.emailAddress !== "string" || decoded.emailAddress.length > 320 ||
          !/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(decoded.emailAddress) ||
          typeof decoded.historyId !== "string" || !/^\\d{1,30}$/.test(decoded.historyId)) return res.status(400).json({ error: "Invalid Gmail notification" });
      const publishTime = typeof message.publishTime === "string" && Number.isFinite(Date.parse(message.publishTime))
        ? new Date(message.publishTime).toISOString() : null;
      const accepted = await withService("gmail_pubsub_ingress", async (client) => {
        const result = await client.query(
          `INSERT INTO gmail_pubsub_events (owner_id, message_id, gmail_email, history_id, publish_time, status)
           SELECT owner_id, $1, gmail_email, $3, $4::timestamptz, 'pending'
           FROM gmail_connections WHERE gmail_email=$2 AND status='connected'
           ON CONFLICT (message_id) DO NOTHING RETURNING message_id`,
          [message.messageId, decoded.emailAddress.toLowerCase(), decoded.historyId, publishTime],
        );
        if (result.rowCount) return true;
        const exists = await client.query("SELECT 1 FROM gmail_pubsub_events WHERE message_id=$1", [message.messageId]);
        return (exists.rowCount ?? 0) > 0;
      });
      if (!accepted) return res.status(202).json({ accepted: false, reason: "No active owner connection for mailbox" });
      return res.status(204).end();
    } catch {
      return res.status(503).json({ error: "Pub/Sub notification could not be durably queued" });
    }
  });

  app.post("/api/internal/gmail/worker/connection", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const connection = await getGmailWorkerConnection(safeOwnerId(String(req.body?.ownerId ?? "")));
      return connection ? res.json({ connection }) : res.status(404).json({ error: "Gmail connection not found" });
    } catch {
      return res.status(403).json({ error: "Gmail worker access is not authorized for this owner" });
    }
  });

  app.post("/api/internal/gmail/worker/profile", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      return res.json(await getGmailProfileForWorker(safeOwnerId(String(req.body?.ownerId ?? ""))));
    } catch {
      return res.status(502).json({ error: "Gmail profile refresh failed" });
    }
  });

  app.post("/api/internal/gmail/worker/triage-result", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const ownerId = safeOwnerId(String(req.body?.ownerId ?? ""));
      const threadId = String(req.body?.threadId ?? "");
      const latestMessageId = String(req.body?.latestMessageId ?? "");
      const intent = String(req.body?.intent ?? "");
      const summary = String(req.body?.executiveSummary ?? "").trim();
      const auditHash = String(req.body?.auditSha256 ?? "");
      const confidence = Number(req.body?.confidence ?? 0);
      const items = req.body?.actionItems;
      const allowedIntents = new Set(["Action-Required","Scheduling","Invoices-Receipts","Leads","Waiting-On","Newsletter","Personal","Spam-Risk","Needs-Review"]);
      if (!/^[A-Za-z0-9_-]{1,200}$/.test(threadId) || !/^[A-Za-z0-9_-]{1,200}$/.test(latestMessageId) ||
          !allowedIntents.has(intent) || !summary || summary.length > 2000 ||
          !/^[a-f0-9]{64}$/.test(auditHash) || !Number.isFinite(confidence) || confidence < 0 || confidence > 1 ||
          !Array.isArray(items) || items.length > 50 ||
          items.some((item: any) => !item || typeof item.summary !== "string" || !item.summary.trim() || item.summary.length > 500)) {
        return res.status(400).json({ error: "Invalid minimized Gmail triage result" });
      }
      const safeItems = items.map((item: any) => ({
        summary: item.summary.trim(),
        due_date: typeof item.due_date === "string" ? item.due_date.slice(0, 40) : null,
        amount: typeof item.amount === "string" ? item.amount.slice(0, 40) : null,
        currency: typeof item.currency === "string" ? item.currency.slice(0, 8) : null,
      }));
      const encryptedTriage = encryptOwnerPayload(ownerId, "gmail-triage-v1", JSON.stringify({
        executiveSummary: summary,
        actionItems: safeItems,
      }));
      const saved = await withService("gmail_worker", async (client) => client.query(
        `INSERT INTO gmail_triage_results
          (owner_id, thread_id, latest_message_id, intent, triage_ciphertext, triage_iv, triage_tag, confidence, audit_sha256)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
         ON CONFLICT (owner_id, thread_id, latest_message_id) DO NOTHING
         RETURNING id`,
        [ownerId, threadId, latestMessageId, intent, encryptedTriage.ciphertext, encryptedTriage.iv, encryptedTriage.tag, confidence, auditHash],
      ));
      return res.json({ stored: true, inserted: (saved.rowCount ?? 0) === 1 });
    } catch {
      return res.status(503).json({ error: "Gmail triage result could not be stored" });
    }
  });

  app.post("/api/internal/gmail/worker/claim", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const limit = Number(req.body?.limit ?? 20);
      const leaseSeconds = Number(req.body?.leaseSeconds ?? 90);
      return res.json({ events: await claimGmailPubSubEvents(limit, leaseSeconds) });
    } catch {
      return res.status(400).json({ error: "Unable to claim Gmail notifications" });
    }
  });

  app.post("/api/internal/gmail/worker/watch-claim", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const limit = Number(req.body?.limit ?? 20);
      const leaseSeconds = Number(req.body?.leaseSeconds ?? 120);
      return res.json({ connections: await claimGmailWatchRenewals(limit, leaseSeconds) });
    } catch {
      return res.status(400).json({ error: "Unable to claim Gmail watch renewals" });
    }
  });

  app.post("/api/internal/gmail/worker/access-token", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const ownerId = safeOwnerId(String(req.body?.ownerId ?? ""));
      return res.json({ accessToken: await getGmailAccessTokenForWorker(ownerId) });
    } catch {
      return res.status(403).json({ error: "Gmail worker access is not authorized for this owner" });
    }
  });

  app.post("/api/internal/gmail/worker/history-page", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const ownerId = safeOwnerId(String(req.body?.ownerId ?? ""));
      const startHistoryId = String(req.body?.startHistoryId ?? "");
      const pageToken = typeof req.body?.pageToken === "string" ? req.body.pageToken : undefined;
      return res.json(await fetchGmailHistoryPageForWorker(ownerId, startHistoryId, pageToken));
    } catch (error) {
      if (error instanceof Error && error.message === "GMAIL_HISTORY_CURSOR_EXPIRED") return res.status(409).json({ error: "GMAIL_HISTORY_CURSOR_EXPIRED" });
      return res.status(502).json({ error: "Gmail history fetch failed" });
    }
  });

  app.post("/api/internal/gmail/worker/advance-cursor", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      await advanceGmailHistoryCursorForWorker(safeOwnerId(String(req.body?.ownerId ?? "")), String(req.body?.historyId ?? ""));
      return res.status(204).end();
    } catch {
      return res.status(400).json({ error: "Gmail cursor could not be advanced" });
    }
  });

  app.post("/api/internal/gmail/worker/heartbeat", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const renewed = await renewGmailPubSubLease(String(req.body?.eventId ?? ""), Number(req.body?.leaseSeconds ?? 180));
      return res.json({ renewed });
    } catch {
      return res.status(400).json({ error: "Gmail event lease could not be renewed" });
    }
  });

  app.post("/api/internal/gmail/worker/complete", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const completed = await completeGmailPubSubEvent(String(req.body?.eventId ?? ""));
      return res.json({ completed });
    } catch {
      return res.status(400).json({ error: "Gmail event completion failed" });
    }
  });

  app.post("/api/internal/gmail/worker/fail", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const failed = await failGmailPubSubEvent(
        String(req.body?.eventId ?? ""),
        String(req.body?.errorCode ?? "worker_error"),
        req.body?.retryable !== false,
      );
      return res.json({ updated: failed });
    } catch {
      return res.status(400).json({ error: "Gmail event retry update failed" });
    }
  });

  app.post("/api/internal/gmail/worker/watch-renew", workerLimit, async (req: Request, res: Response) => {
    res.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(req)) return res.status(401).json({ error: "Worker authentication failed" });
    try {
      const ownerId = safeOwnerId(String(req.body?.ownerId ?? ""));
      return res.json(await renewGmailWatchForWorker(ownerId));
    } catch {
      return res.status(502).json({ error: "Gmail watch renewal failed" });
    }
  });
}

export async function getGmailWorkerConnection(ownerId: string) {
  return withOwner(ownerId, async (client) => {
    const result = await client.query(
      "SELECT owner_id, gmail_email, granted_scopes, content_consent, draft_consent, labels_consent, history_id, watch_expiration, status FROM gmail_connections WHERE owner_id=$1 AND status='connected'",
      [safeOwnerId(ownerId)],
    );
    return result.rows[0] ?? null;
  });
}

export async function getGmailProfileForWorker(ownerId: string): Promise<{ emailAddress: string; historyId: string }> {
  const accessToken = await getGmailAccessTokenForWorker(ownerId);
  const profile = await fetchGmailProfile(accessToken);
  if (!profile.historyId) throw new Error("Gmail profile did not include a history cursor");
  return { emailAddress: profile.emailAddress, historyId: profile.historyId };
}

/** Worker-only credential access. Never expose refresh tokens to browser routes or logs. */
export async function getGmailAccessTokenForWorker(ownerId: string): Promise<string> {
  const row = await withOwner(ownerId, async (client) => {
    const result = await client.query(
      "SELECT refresh_token_ciphertext, refresh_token_iv, refresh_token_tag, granted_scopes, content_consent, draft_consent, labels_consent FROM gmail_connections WHERE owner_id=$1 AND status='connected' FOR UPDATE",
      [safeOwnerId(ownerId)],
    );
    const connection = result.rows[0];
    if (!connection || connection.content_consent !== true) throw new Error("Gmail connection is not active or content consent is not granted");
    return connection;
  });
  const granted = new Set(row.granted_scopes as string[]);
  const expectedScopes = scopesForConsent({ draftConsent: row.draft_consent === true, labelsConsent: row.labels_consent === true });
  if (granted.size !== expectedScopes.length || !expectedScopes.every((scope) => granted.has(scope)) || granted.has("https://www.googleapis.com/auth/gmail.send")) throw new Error("Required Gmail scopes do not match owner consent");
  const refreshToken = decryptRefreshToken(ownerId, row);
  const body = new URLSearchParams({
    client_id: requiredEnv("BUDDY_GMAIL_CLIENT_ID"),
    client_secret: requiredEnv("BUDDY_GMAIL_CLIENT_SECRET"),
    refresh_token: refreshToken,
    grant_type: "refresh_token",
  });
  const response = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body,
    signal: AbortSignal.timeout(15_000),
  });
  const tokens = await response.json().catch(() => ({})) as TokenResponse;
  if (!response.ok || !tokens.access_token || tokens.token_type?.toLowerCase() !== "bearer") {
    if (tokens.error === "invalid_grant" || tokens.error === "unauthorized_client") {
      await withOwner(ownerId, async (client) => {
        await client.query("UPDATE gmail_connections SET status='reauth_required', updated_at=NOW() WHERE owner_id=$1", [safeOwnerId(ownerId)]);
      });
    }
    throw new Error("Gmail access-token refresh failed");
  }
  return tokens.access_token;
}

export type GmailPubSubLease = {
  id: string;
  owner_id: string;
  gmail_email: string;
  history_id: string;
  attempts: number;
};

/** Atomically lease notifications; expired leases are reclaimable after worker crashes. */
export type GmailWatchLease = {
  owner_id: string;
  gmail_email: string;
  history_id: string | null;
  watch_expiration: Date | null;
};

/** A database lease prevents multiple worker replicas renewing the same Gmail watch simultaneously. */
export async function claimGmailWatchRenewals(limit = 20, leaseSeconds = 120): Promise<GmailWatchLease[]> {
  if (!Number.isInteger(limit) || limit < 1 || limit > 100 || !Number.isInteger(leaseSeconds) || leaseSeconds < 30 || leaseSeconds > 900) {
    throw new Error("invalid Gmail watch lease bounds");
  }
  return withService("gmail_worker", async (client) => {
    const result = await client.query<GmailWatchLease>(
      "WITH candidates AS (\n" +
      " SELECT owner_id FROM gmail_connections\n" +
      " WHERE status='connected' AND content_consent=true\n" +
      " AND (watch_expiration IS NULL OR watch_expiration < NOW() + INTERVAL '24 hours')\n" +
      " AND (watch_lease_expires_at IS NULL OR watch_lease_expires_at < NOW())\n" +
      " ORDER BY watch_expiration NULLS FIRST LIMIT $1 FOR UPDATE SKIP LOCKED\n" +
      ") UPDATE gmail_connections AS connection\n" +
      "SET watch_lease_expires_at=NOW() + ($2::text || ' seconds')::interval\n" +
      "FROM candidates WHERE connection.owner_id=candidates.owner_id\n" +
      "RETURNING connection.owner_id, connection.gmail_email, connection.history_id, connection.watch_expiration",
      [limit, leaseSeconds],
    );
    return result.rows;
  });
}

export async function claimGmailPubSubEvents(limit = 20, leaseSeconds = 90): Promise<GmailPubSubLease[]> {
  if (!Number.isInteger(limit) || limit < 1 || limit > 100 || !Number.isInteger(leaseSeconds) || leaseSeconds < 15 || leaseSeconds > 900) {
    throw new Error("invalid Gmail event lease bounds");
  }
  return withService("gmail_worker", async (client) => {
    await client.query("UPDATE gmail_pubsub_events SET status='failed', lease_expires_at=NULL, last_error_code='lease_attempts_exhausted' WHERE status='leased' AND lease_expires_at < NOW() AND attempts >= 12");
    await client.query("DELETE FROM gmail_pubsub_events WHERE status='processed' AND processed_at < NOW() - INTERVAL '30 days'");
    await client.query("DELETE FROM gmail_pubsub_events WHERE status='failed' AND created_at < NOW() - INTERVAL '90 days'");
    await client.query("DELETE FROM gmail_triage_results WHERE created_at < NOW() - INTERVAL '90 days'");
    const result = await client.query<GmailPubSubLease>(
      "WITH eligible_owners AS (\n" +
      " SELECT connection.owner_id FROM gmail_connections AS connection\n" +
      " WHERE connection.status='connected'\n" +
      " AND (connection.sync_lease_expires_at IS NULL OR connection.sync_lease_expires_at < NOW())\n" +
      " AND EXISTS (SELECT 1 FROM gmail_pubsub_events AS pending WHERE pending.owner_id=connection.owner_id AND pending.attempts < 12 AND (pending.status='pending' OR (pending.status='leased' AND pending.lease_expires_at < NOW())))\n" +
      " ORDER BY connection.updated_at LIMIT $1 FOR UPDATE SKIP LOCKED\n" +
      "), leased_owners AS (\n" +
      " UPDATE gmail_connections AS connection SET sync_lease_expires_at=NOW() + ($2::text || ' seconds')::interval\n" +
      " FROM eligible_owners WHERE connection.owner_id=eligible_owners.owner_id RETURNING connection.owner_id\n" +
      "), candidates AS (\n" +
      " SELECT (SELECT event.id FROM gmail_pubsub_events AS event WHERE event.owner_id=leased_owners.owner_id AND event.attempts < 12 AND (event.status='pending' OR (event.status='leased' AND event.lease_expires_at < NOW())) ORDER BY event.created_at LIMIT 1) AS id\n" +
      " FROM leased_owners\n" +
      "), event_leases AS (\n" +
      " UPDATE gmail_pubsub_events AS event SET status='leased', attempts=event.attempts+1, lease_expires_at=NOW() + ($2::text || ' seconds')::interval\n" +
      " FROM candidates WHERE event.id=candidates.id RETURNING event.id::text, event.owner_id, event.gmail_email, event.history_id, event.attempts\n" +
      ") SELECT * FROM event_leases",
      [limit, leaseSeconds],
    );
    return result.rows;
  });
}

export async function renewGmailPubSubLease(eventId: string, leaseSeconds = 180): Promise<boolean> {
  if (!/^\\d{1,20}$/.test(eventId) || !Number.isInteger(leaseSeconds) || leaseSeconds < 30 || leaseSeconds > 900) {
    throw new Error("invalid Gmail event heartbeat");
  }
  return withService("gmail_worker", async (client) => {
    const result = await client.query(
      "UPDATE gmail_pubsub_events SET lease_expires_at=NOW() + ($2::text || ' seconds')::interval WHERE id=$1::bigint AND status='leased' RETURNING owner_id",
      [eventId, leaseSeconds],
    );
    if (result.rows[0]?.owner_id) await client.query(
      "UPDATE gmail_connections SET sync_lease_expires_at=NOW() + ($2::text || ' seconds')::interval WHERE owner_id=$1",
      [result.rows[0].owner_id, leaseSeconds],
    );
    return (result.rowCount ?? 0) === 1;
  });
}

export async function completeGmailPubSubEvent(eventId: string): Promise<boolean> {
  if (!/^\\d{1,20}$/.test(eventId)) throw new Error("invalid Gmail event id");
  return withService("gmail_worker", async (client) => {
    const result = await client.query(
      "UPDATE gmail_pubsub_events SET status='processed', processed_at=NOW(), lease_expires_at=NULL, last_error_code=NULL WHERE id=$1::bigint AND status='leased' RETURNING owner_id",
      [eventId],
    );
    if (result.rows[0]?.owner_id) await client.query("UPDATE gmail_connections SET sync_lease_expires_at=NULL WHERE owner_id=$1", [result.rows[0].owner_id]);
    return (result.rowCount ?? 0) === 1;
  });
}

export async function failGmailPubSubEvent(eventId: string, errorCode: string, retryable = true): Promise<boolean> {
  if (!/^\\d{1,20}$/.test(eventId)) throw new Error("invalid Gmail event id");
  const safeCode = /^[a-z0-9_.-]{1,64}$/i.test(errorCode) ? errorCode : "worker_error";
  return withService("gmail_worker", async (client) => {
    const result = await client.query(
      "UPDATE gmail_pubsub_events SET status=CASE WHEN $2::boolean AND attempts < 12 THEN 'pending' ELSE 'failed' END, lease_expires_at=NULL, last_error_code=$3 WHERE id=$1::bigint AND status='leased' RETURNING owner_id",
      [eventId, retryable, safeCode],
    );
    if (result.rows[0]?.owner_id) await client.query("UPDATE gmail_connections SET sync_lease_expires_at=NULL WHERE owner_id=$1", [result.rows[0].owner_id]);
    return (result.rowCount ?? 0) === 1;
  });
}

/** Renew Gmail's expiring watch and persist its server-issued history cursor/expiry. */
export async function renewGmailWatchForWorker(ownerId: string): Promise<{ historyId: string; expiration: string }> {
  const accessToken = await getGmailAccessTokenForWorker(ownerId);
  const topicName = requiredEnv("BUDDY_GMAIL_PUBSUB_TOPIC");
  if (!/^projects\\/[A-Za-z0-9._:-]+\\/topics\\/[A-Za-z0-9._:-]+$/.test(topicName)) throw new Error("invalid configured Pub/Sub topic");
  const response = await fetch("https://gmail.googleapis.com/gmail/v1/users/me/watch", {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}`, "Content-Type": "application/json" },
    body: JSON.stringify({ topicName, labelIds: ["INBOX"], labelFilterBehavior: "include" }),
    signal: AbortSignal.timeout(15_000),
  });
  const value = await response.json().catch(() => ({})) as { historyId?: string; expiration?: string };
  if (!response.ok || !value.historyId || !/^\\d{1,30}$/.test(value.historyId) || !value.expiration || !/^\\d{10,16}$/.test(value.expiration)) {
    throw new Error("Gmail watch registration failed");
  }
  const expiration = new Date(Number(value.expiration));
  if (!Number.isFinite(expiration.getTime()) || expiration.getTime() <= Date.now()) throw new Error("Gmail returned an invalid watch expiration");
  await withOwner(ownerId, async (client) => {
    await client.query(
      "UPDATE gmail_connections SET history_id=COALESCE(history_id,$2), watch_expiration=$3, watch_lease_expires_at=NULL, updated_at=NOW() WHERE owner_id=$1 AND status='connected'",
      [safeOwnerId(ownerId), value.historyId, expiration],
    );
  });
  return { historyId: value.historyId, expiration: expiration.toISOString() };
}

/** Fetch a bounded Gmail history page; the caller advances the cursor only after processing every page. */
export async function fetchGmailHistoryPageForWorker(ownerId: string, startHistoryId: string, pageToken?: string): Promise<Record<string, unknown>> {
  if (!/^\\d{1,30}$/.test(startHistoryId) || (pageToken && pageToken.length > 2048)) throw new Error("invalid Gmail history cursor");
  const accessToken = await getGmailAccessTokenForWorker(ownerId);
  const params = new URLSearchParams({ startHistoryId, historyTypes: "messageAdded", maxResults: "100" });
  if (pageToken) params.set("pageToken", pageToken);
  const response = await fetch(`https://gmail.googleapis.com/gmail/v1/users/me/history?${params.toString()}`, {
    headers: { Authorization: `Bearer ${accessToken}`, Accept: "application/json" },
    signal: AbortSignal.timeout(15_000),
  });
  const payload = await response.json().catch(() => ({})) as Record<string, unknown>;
  if (response.status === 404) throw new Error("GMAIL_HISTORY_CURSOR_EXPIRED");
  if (!response.ok) throw new Error("Gmail history reconciliation failed");
  return payload;
}

export async function advanceGmailHistoryCursorForWorker(ownerId: string, historyId: string): Promise<void> {
  if (!/^\\d{1,30}$/.test(historyId)) throw new Error("invalid Gmail history cursor");
  await withOwner(ownerId, async (client) => {
    await client.query(
      `UPDATE gmail_connections SET history_id=$2, updated_at=NOW()
       WHERE owner_id=$1 AND status='connected'
         AND (history_id IS NULL OR history_id::numeric <= $2::numeric)`,
      [safeOwnerId(ownerId), historyId],
    );
  });
}
