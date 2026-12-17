import type { Express, Request, Response } from "express";
import { rateLimit } from "express-rate-limit";
import { createCipheriv, createDecipheriv, createHash, createHmac, createPublicKey, randomBytes, timingSafeEqual, verify } from "node:crypto";
import { sql } from "drizzle-orm";
import { db } from "./db";
import { getAuthenticatedOAuthIdentity, isSameOriginRequest } from "./oauth-login";

const STATE_COOKIE = "buddy_gmail_connect_state";
const GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly";
const GMAIL_WRITE_SCOPES = new Set(["https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.compose", "https://www.googleapis.com/auth/gmail.send"]);
const OWNER_ID = /^oauth_[a-f0-9]{48}$/;
const connectLimit = rateLimit({ windowMs: 15 * 60 * 1000, limit: 10, standardHeaders: "draft-8", legacyHeaders: false });
const callbackLimit = rateLimit({ windowMs: 15 * 60 * 1000, limit: 30, standardHeaders: "draft-8", legacyHeaders: false });
const apiLimit = rateLimit({ windowMs: 15 * 60 * 1000, limit: 60, standardHeaders: "draft-8", legacyHeaders: false });
const pushLimit = rateLimit({ windowMs: 60 * 1000, limit: 600, standardHeaders: "draft-8", legacyHeaders: false });
const workerLimit = rateLimit({ windowMs: 60 * 1000, limit: 1200, standardHeaders: "draft-8", legacyHeaders: false });
const MAX_PUSH_BYTES = 64 * 1024;

type ConnectState = { ownerId: string; state: string; verifier: string; expiresAt: number };
type GoogleTokenResponse = { access_token?: string; refresh_token?: string; expires_in?: number; scope?: string; token_type?: string; error?: string };
type QueryResult<T> = { rows?: T[] } | T[];
type OwnerTx = Parameters<Parameters<typeof db.transaction>[0]>[0];

function config() {
  const clientId = process.env.BUDDY_GMAIL_OAUTH_CLIENT_ID || "";
  const clientSecret = process.env.BUDDY_GMAIL_OAUTH_CLIENT_SECRET || "";
  const redirectUri = process.env.BUDDY_GMAIL_OAUTH_REDIRECT_URI || "";
  const sessionSecret = process.env.AUTH_SESSION_SECRET || "";
  return { clientId, clientSecret, redirectUri, sessionSecret };
}

function stateMac(body: string): string {
  const secret = config().sessionSecret;
  if (Buffer.byteLength(secret, "utf8") < 32) throw new Error("AUTH_SESSION_SECRET must contain at least 32 bytes.");
  return createHmac("sha256", secret).update(body).digest("base64url");
}

function sealState(payload: ConnectState): string {
  const body = Buffer.from(JSON.stringify(payload)).toString("base64url");
  return body + "." + stateMac(body);
}

function unsealState(value: string | undefined): ConnectState | undefined {
  if (!value) return undefined;
  const [body, signature, extra] = value.split(".");
  if (!body || !signature || extra) return undefined;
  try {
    const expected = stateMac(body);
    const left = Buffer.from(signature), right = Buffer.from(expected);
    if (left.length !== right.length || !timingSafeEqual(left, right)) return undefined;
    const parsed = JSON.parse(Buffer.from(body, "base64url").toString("utf8")) as ConnectState;
    if (!OWNER_ID.test(parsed.ownerId) || typeof parsed.state !== "string" ||
        typeof parsed.verifier !== "string" || !Number.isInteger(parsed.expiresAt) ||
        parsed.expiresAt <= Date.now()) return undefined;
    return parsed;
  } catch {
    return undefined;
  }
}

function readCookies(request: Request): Record<string, string> {
  return Object.fromEntries((request.headers.cookie || "").split(";")
    .map((part) => part.trim().split(/=(.*)/s))
    .filter(([name]) => Boolean(name)));
}

function setStateCookie(response: Response, value: string, maxAge: number) {
  const secure = process.env.NODE_ENV === "production" ? "; Secure" : "";
  response.append("Set-Cookie", `${STATE_COOKIE}=${value}; HttpOnly; SameSite=Lax; Path=/api/gmail/connect; Max-Age=${maxAge}${secure}`);
}

function clearStateCookie(response: Response) {
  setStateCookie(response, "", 0);
}

function tokenEncryptionKey(): Buffer {
  const encoded = process.env.BUDDY_GMAIL_TOKEN_ENCRYPTION_KEY || "";
  if (!/^[A-Za-z0-9_-]{43}$/.test(encoded)) {
    throw new Error("BUDDY_GMAIL_TOKEN_ENCRYPTION_KEY must be a 32-byte base64url secret.");
  }
  const key = Buffer.from(encoded, "base64url");
  if (key.length !== 32) throw new Error("BUDDY_GMAIL_TOKEN_ENCRYPTION_KEY must decode to 32 bytes.");
  return createHmac("sha256", key).update("buddy-gmail-refresh-token-v1").digest();
}

function encryptRefreshToken(value: string) {
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", tokenEncryptionKey(), iv);
  const ciphertext = Buffer.concat([cipher.update(value, "utf8"), cipher.final()]);
  return { ciphertext: ciphertext.toString("base64url"), iv: iv.toString("base64url"), tag: cipher.getAuthTag().toString("base64url") };
}

function decryptRefreshToken(ciphertext: string, iv: string, tag: string): string {
  const decipher = createDecipheriv("aes-256-gcm", tokenEncryptionKey(), Buffer.from(iv, "base64url"));
  decipher.setAuthTag(Buffer.from(tag, "base64url"));
  return Buffer.concat([decipher.update(Buffer.from(ciphertext, "base64url")), decipher.final()]).toString("utf8");
}

function mailboxKey(email: string): string {
  const normalized = email.trim().toLowerCase();
  if (!normalized || normalized.length > 320 || !/^[^\s@]+@[^\s@]+$/.test(normalized)) {
    throw new Error("Google did not return a valid Gmail mailbox identity.");
  }
  return createHash("sha256").update(normalized).digest("hex");
}

function resultRows<T>(result: QueryResult<T>): T[] {
  return Array.isArray(result) ? result : (result.rows || []);
}

type GmailServiceRole = "gmail_worker" | "gmail_pubsub_ingress";

async function withGmailService<T>(role: GmailServiceRole, operation: (tx: OwnerTx) => Promise<T>): Promise<T> {
  return db.transaction(async (tx) => {
    await tx.execute(sql`select set_config('app.gmail_service_role', ${role}, true)`);
    return operation(tx);
  });
}

function encryptTriagePayload(ownerId: string, mailboxKeyValue: string, payload: unknown) {
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", tokenEncryptionKey(), iv);
  cipher.setAAD(Buffer.from(ownerId + ":" + mailboxKeyValue + ":gmail-triage-v1", "utf8"));
  const ciphertext = Buffer.concat([cipher.update(JSON.stringify(payload), "utf8"), cipher.final()]);
  return { ciphertext: ciphertext.toString("base64url"), iv: iv.toString("base64url"), tag: cipher.getAuthTag().toString("base64url") };
}

function decryptTriagePayload(ownerId: string, mailboxKeyValue: string, row: { payload_ciphertext: string; payload_iv: string; payload_tag: string }): unknown {
  const decipher = createDecipheriv("aes-256-gcm", tokenEncryptionKey(), Buffer.from(row.payload_iv, "base64url"));
  decipher.setAAD(Buffer.from(ownerId + ":" + mailboxKeyValue + ":gmail-triage-v1", "utf8"));
  decipher.setAuthTag(Buffer.from(row.payload_tag, "base64url"));
  const clear = Buffer.concat([decipher.update(Buffer.from(row.payload_ciphertext, "base64url")), decipher.final()]).toString("utf8");
  return JSON.parse(clear);
}

let googleJwksCache: { expiresAt: number; keys: Map<string, JsonWebKey> } | undefined;

async function googleJwks(forceRefresh = false): Promise<Map<string, JsonWebKey>> {
  if (!forceRefresh && googleJwksCache && googleJwksCache.expiresAt > Date.now()) return googleJwksCache.keys;
  const response = await fetch("https://www.googleapis.com/oauth2/v3/certs", { signal: AbortSignal.timeout(8_000) });
  if (!response.ok) throw new Error("google_jwks_unavailable");
  const payload = await response.json() as { keys?: JsonWebKey[] };
  if (!Array.isArray(payload.keys) || payload.keys.length > 100) throw new Error("google_jwks_invalid");
  const keys = new Map<string, JsonWebKey>();
  for (const key of payload.keys) {
    const typedKey = key as JsonWebKey & { kid?: string; use?: string };
    const kid = typedKey.kid;
    if (kid && typedKey.kty === "RSA" && typedKey.use === "sig") keys.set(kid, typedKey);
  }
  if (!keys.size) throw new Error("google_jwks_empty");
  const cacheControl = response.headers.get("cache-control") || "";
  const maxAge = Number(cacheControl.match(/max-age=(\d+)/i)?.[1] || 3600);
  googleJwksCache = { keys, expiresAt: Date.now() + Math.min(Math.max(maxAge, 60), 3600) * 1000 };
  return keys;
}

async function verifyGooglePushJwt(token: string): Promise<Record<string, unknown>> {
  if (!token || token.length > 8192) throw new Error("google_push_jwt_invalid");
  const parts = token.split(".");
  if (parts.length !== 3) throw new Error("google_push_jwt_invalid");
  const header = JSON.parse(Buffer.from(parts[0], "base64url").toString("utf8")) as { alg?: string; kid?: string };
  if (header.alg !== "RS256" || typeof header.kid !== "string") throw new Error("google_push_jwt_algorithm_invalid");
  let keys = await googleJwks();
  let jwk = keys.get(header.kid);
  if (!jwk) {
    keys = await googleJwks(true);
    jwk = keys.get(header.kid);
  }
  if (!jwk) throw new Error("google_push_jwt_key_unknown");
  const signature = Buffer.from(parts[2], "base64url");
  const valid = verify("RSA-SHA256", Buffer.from(parts[0] + "." + parts[1]), createPublicKey({ key: jwk, format: "jwk" }), signature);
  if (!valid) throw new Error("google_push_jwt_signature_invalid");
  const claims = JSON.parse(Buffer.from(parts[1], "base64url").toString("utf8")) as Record<string, unknown>;
  const audience = claims.aud;
  const audiences = Array.isArray(audience) ? audience : [audience];
  const expectedAudience = process.env.BUDDY_GMAIL_PUBSUB_AUDIENCE || "";
  const expectedEmail = (process.env.BUDDY_GMAIL_PUBSUB_SERVICE_ACCOUNT_EMAIL || "").toLowerCase();
  const now = Math.floor(Date.now() / 1000);
  const issuer = claims.iss;
  if (!expectedAudience || !expectedEmail || !audiences.includes(expectedAudience) ||
      !["accounts.google.com", "https://accounts.google.com"].includes(String(issuer)) ||
      typeof claims.sub !== "string" || !claims.sub ||
      String(claims.email || "").toLowerCase() !== expectedEmail || claims.email_verified !== true ||
      !Number.isInteger(claims.iat) || !Number.isInteger(claims.exp) ||
      Number(claims.iat) > now + 60 || Number(claims.iat) < now - 3600 ||
      Number(claims.exp) <= now || Number(claims.exp) <= Number(claims.iat) ||
      (claims.nbf !== undefined && Number(claims.nbf) > now + 60)) {
    throw new Error("google_push_jwt_claims_invalid");
  }
  return claims;
}

function workerAuthorized(request: Request): boolean {
  const expected = process.env.BUDDY_GMAIL_WORKER_SHARED_SECRET || "";
  const authorization = request.headers.authorization || "";
  const supplied = authorization.startsWith("Bearer ") ? authorization.slice(7) : "";
  if (!/^[A-Za-z0-9_-]{43,128}$/.test(expected) || supplied.length !== expected.length) return false;
  return timingSafeEqual(Buffer.from(supplied), Buffer.from(expected));
}

async function withOwner<T>(ownerId: string, operation: (tx: OwnerTx) => Promise<T>): Promise<T> {
  if (!OWNER_ID.test(ownerId)) throw new Error("invalid_gmail_owner");
  return db.transaction(async (tx) => {
    await tx.execute(sql`select set_config('app.owner_id', ${ownerId}, true)`);
    return operation(tx);
  });
}

function requireGoogleConfig() {
  const value = config();
  if (!value.clientId || !value.clientSecret || !value.redirectUri) {
    throw new Error("Gmail OAuth is not configured on the Buddy backend.");
  }
  const redirect = new URL(value.redirectUri);
  if (process.env.NODE_ENV === "production" && redirect.protocol !== "https:") {
    throw new Error("Production Gmail OAuth redirect URI must use HTTPS.");
  }
  return value;
}

export async function getGmailAccessToken(ownerId: string): Promise<string> {
  const row = await withOwner(ownerId, async (tx) => {
    const result = await tx.execute(sql`SELECT refresh_token_ciphertext, refresh_token_iv, refresh_token_tag, scopes, reauth_required_at
      FROM buddy_gmail_connections WHERE owner_id = ${ownerId} AND revoked_at IS NULL LIMIT 1`);
    return resultRows(result as QueryResult<{ refresh_token_ciphertext: string; refresh_token_iv: string; refresh_token_tag: string; scopes: string[]; reauth_required_at: Date | null }>)[0];
  });
  if (!row) throw new Error("gmail_connection_missing");
  const granted = new Set(row.scopes || []);
  if (row.reauth_required_at || !granted.has(GMAIL_READONLY_SCOPE) || [...granted].some((scope) => GMAIL_WRITE_SCOPES.has(scope))) {
    await withOwner(ownerId, async (tx) => {
      await tx.execute(sql`UPDATE buddy_gmail_connections SET reauth_required_at=COALESCE(reauth_required_at, NOW()), updated_at=NOW() WHERE owner_id=${ownerId} AND revoked_at IS NULL`);
    });
    throw new Error("gmail_readonly_reauthorization_required");
  }
  const refreshToken = decryptRefreshToken(row.refresh_token_ciphertext, row.refresh_token_iv, row.refresh_token_tag);
  const { clientId, clientSecret } = requireGoogleConfig();
  const response = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_id: clientId, client_secret: clientSecret, refresh_token: refreshToken, grant_type: "refresh_token" }),
  });
  const token = await response.json().catch(() => ({})) as GoogleTokenResponse;
  if (!response.ok) {
    if (token.error === "invalid_grant" || token.error === "unauthorized_client") {
      await withOwner(ownerId, async (tx) => {
        await tx.execute(sql`UPDATE buddy_gmail_connections SET reauth_required_at=NOW(), updated_at=NOW() WHERE owner_id=${ownerId} AND revoked_at IS NULL`);
      });
    }
    throw new Error("gmail_access_token_refresh_failed");
  }
  if (!token.access_token || token.token_type?.toLowerCase() !== "bearer") throw new Error("gmail_access_token_response_invalid");
  if (token.refresh_token) {
    const encrypted = encryptRefreshToken(token.refresh_token);
    await withOwner(ownerId, async (tx) => {
      await tx.execute(sql`UPDATE buddy_gmail_connections SET
        refresh_token_ciphertext = ${encrypted.ciphertext},
        refresh_token_iv = ${encrypted.iv},
        refresh_token_tag = ${encrypted.tag},
        updated_at = NOW()
        WHERE owner_id = ${ownerId} AND revoked_at IS NULL`);
    });
  }
  return token.access_token;
}

export async function setupGmailWatch(ownerId: string): Promise<{ historyId: string; expiration: number }> {
  const topicName = process.env.BUDDY_GMAIL_PUBSUB_TOPIC || "";
  if (!/^projects\/[A-Za-z0-9._:-]+\/topics\/[A-Za-z0-9._:-]+$/.test(topicName)) {
    throw new Error("BUDDY_GMAIL_PUBSUB_TOPIC must be a fully qualified Pub/Sub topic.");
  }
  const accessToken = await getGmailAccessToken(ownerId);
  const watchResponse = await fetch("https://gmail.googleapis.com/gmail/v1/users/me/watch", {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}`, "Content-Type": "application/json" },
    body: JSON.stringify({ topicName, labelIds: ["INBOX"], labelFilterBehavior: "include" }),
  });
  if (!watchResponse.ok) throw new Error("gmail_watch_setup_failed");
  const watch = await watchResponse.json() as { historyId?: string; expiration?: string };
  const historyId = String(watch.historyId || "");
  const expiration = Number(watch.expiration || 0);
  if (!/^\d{1,32}$/.test(historyId) || !Number.isSafeInteger(expiration) || expiration <= Date.now()) {
    throw new Error("gmail_watch_response_invalid");
  }
  const connection = await withOwner(ownerId, async (tx) => {
    const result = await tx.execute(sql`SELECT mailbox_key FROM buddy_gmail_connections
      WHERE owner_id = ${ownerId} AND revoked_at IS NULL LIMIT 1`);
    return resultRows(result as QueryResult<{ mailbox_key: string }>)[0];
  });
  if (!connection) throw new Error("gmail_connection_missing");
  await withOwner(ownerId, async (tx) => {
    await tx.execute(sql`INSERT INTO buddy_gmail_sync_state
      (owner_id, mailbox_key, history_id, watch_expiration_ms, updated_at)
      VALUES (${ownerId}, ${connection.mailbox_key}, ${historyId}, ${expiration}, NOW())
      ON CONFLICT (owner_id, mailbox_key) DO UPDATE SET
        history_id = COALESCE(buddy_gmail_sync_state.history_id, EXCLUDED.history_id),
        watch_expiration_ms = EXCLUDED.watch_expiration_ms, watch_lease_token = NULL, watch_lease_expires_at = NULL, updated_at = NOW()`);
  });
  return { historyId, expiration };
}

export function registerGmailOAuthRoutes(app: Express) {
  app.post("/api/gmail/pubsub", pushLimit, async (request: Request, response: Response) => {
    response.setHeader("Cache-Control", "no-store");
    const contentLength = Number(request.headers["content-length"] || 0);
    if (contentLength > MAX_PUSH_BYTES) return response.status(413).json({ error: "Pub/Sub payload too large." });
    if (!process.env.BUDDY_GMAIL_PUBSUB_SUBSCRIPTION ||
        !process.env.BUDDY_GMAIL_PUBSUB_AUDIENCE ||
        !process.env.BUDDY_GMAIL_PUBSUB_SERVICE_ACCOUNT_EMAIL) {
      return response.status(503).json({ error: "Gmail Pub/Sub authentication is not configured." });
    }
    const authorization = request.headers.authorization || "";
    const token = authorization.startsWith("Bearer ") ? authorization.slice(7) : "";
    if (!token) return response.status(401).json({ error: "Google Pub/Sub bearer identity is required." });
    try {
      await verifyGooglePushJwt(token);
    } catch {
      return response.status(401).json({ error: "Google Pub/Sub identity could not be verified." });
    }
    const envelope = request.body as { subscription?: unknown; message?: { messageId?: unknown; data?: unknown } };
    if (!envelope || typeof envelope !== "object" || Array.isArray(envelope)) {
      return response.status(400).json({ error: "Invalid Pub/Sub envelope." });
    }
    if (envelope.subscription !== process.env.BUDDY_GMAIL_PUBSUB_SUBSCRIPTION) {
      return response.status(403).json({ error: "Unexpected Pub/Sub subscription." });
    }
    const message = envelope.message;
    if (!message || typeof message.messageId !== "string" ||
        !/^[A-Za-z0-9_-]{1,256}$/.test(message.messageId) ||
        typeof message.data !== "string" || message.data.length > 12_000 ||
        !/^[A-Za-z0-9+/]+={0,2}$/.test(message.data)) {
      return response.status(400).json({ error: "Invalid Pub/Sub message." });
    }
    let notification: { emailAddress?: unknown; historyId?: unknown };
    try {
      notification = JSON.parse(Buffer.from(message.data, "base64").toString("utf8")) as { emailAddress?: unknown; historyId?: unknown };
    } catch {
      return response.status(400).json({ error: "Invalid Gmail notification payload." });
    }
    if (typeof notification.emailAddress !== "string" ||
        typeof notification.historyId !== "string" ||
        !/^[0-9]{1,32}$/.test(notification.historyId)) {
      return response.status(400).json({ error: "Invalid Gmail notification identity or history cursor." });
    }
    let key: string;
    try {
      key = mailboxKey(notification.emailAddress);
    } catch {
      return response.status(400).json({ error: "Invalid Gmail mailbox identity." });
    }
    try {
      const accepted = await withGmailService("gmail_pubsub_ingress", async (tx) => {
        const state = await tx.execute(sql`SELECT owner_id FROM buddy_gmail_sync_state
          WHERE mailbox_key = ${key} LIMIT 1`);
        const owner = resultRows(state as QueryResult<{ owner_id: string }>)[0];
        if (!owner) return false;
        await tx.execute(sql`INSERT INTO buddy_gmail_sync_notifications
          (owner_id, mailbox_key, notification_id, lease_expires_at)
          VALUES (${owner.owner_id}, ${key}, ${message.messageId}, NOW())
          ON CONFLICT (owner_id, mailbox_key, notification_id) DO NOTHING`);
        return true;
      });
      if (!accepted) return response.status(202).json({ accepted: false, reason: "No active Gmail sync state for mailbox." });
      return response.status(204).end();
    } catch {
      return response.status(503).json({ error: "Gmail notification could not be durably queued." });
    }
  });

  app.get("/api/gmail/connection", apiLimit, async (request, response) => {
    const identity = getAuthenticatedOAuthIdentity(request);
    if (!identity) return response.status(401).json({ error: "Authentication required." });
    response.setHeader("Cache-Control", "no-store, private");
    try {
      const row = await withOwner(identity.ownerId, async (tx) => {
        const result = await tx.execute(sql`SELECT mailbox_key, scopes, connected_at, updated_at, reauth_required_at
          FROM buddy_gmail_connections WHERE owner_id = ${identity.ownerId} AND revoked_at IS NULL LIMIT 1`);
        return resultRows(result as QueryResult<{ mailbox_key: string; scopes: string[]; connected_at: Date; updated_at: Date; reauth_required_at: Date | null }>)[0];
      });
      return response.json({ connected: Boolean(row),
        scopes: row?.scopes ?? [], connectedAt: row?.connected_at ?? null, updatedAt: row?.updated_at ?? null,
        reauthRequired: Boolean(row?.reauth_required_at), sendEnabled: false, rawMessageRetention: false });
    } catch {
      return response.status(503).json({ error: "Gmail connection status is unavailable." });
    }
  });

  app.post("/api/gmail/connect/start", connectLimit, (request, response) => {
    const identity = getAuthenticatedOAuthIdentity(request);
    if (!identity) return response.status(401).json({ error: "Sign in before connecting Gmail." });
    if (!isSameOriginRequest(request)) return response.status(403).json({ error: "Same-origin request required." });
    if (request.body?.contentConsent !== true) return response.status(400).json({ error: "Explicit Gmail content-processing consent is required." });
    try {
      const { clientId, redirectUri } = requireGoogleConfig();
      const state = randomBytes(32).toString("base64url");
      const verifier = randomBytes(32).toString("base64url");
      const challenge = createHash("sha256").update(verifier).digest("base64url");
      setStateCookie(response, sealState({ ownerId: identity.ownerId, state, verifier, expiresAt: Date.now() + 10 * 60 * 1000 }), 600);
      const query = new URLSearchParams({
        client_id: clientId, redirect_uri: redirectUri, response_type: "code",
        scope: `openid email ${GMAIL_READONLY_SCOPE}`, access_type: "offline", prompt: "consent",
        include_granted_scopes: "false", state, code_challenge: challenge, code_challenge_method: "S256",
      });
      return response.json({ authorizationUrl: `https://accounts.google.com/o/oauth2/v2/auth?${query.toString()}` });
    } catch {
      return response.status(503).json({ error: "Gmail OAuth is not configured on the Buddy backend." });
    }
  });

  app.get("/api/gmail/connect/callback", callbackLimit, async (request, response) => {
    const identity = getAuthenticatedOAuthIdentity(request);
    const state = unsealState(readCookies(request)[STATE_COOKIE]);
    const code = typeof request.query.code === "string" ? request.query.code : "";
    const returnedState = typeof request.query.state === "string" ? request.query.state : "";
    clearStateCookie(response);
    if (!identity || !state || state.ownerId !== identity.ownerId || state.state !== returnedState || !code) {
      return response.status(400).json({ error: "Gmail OAuth state or owner session did not verify." });
    }
    try {
      const { clientId, clientSecret, redirectUri } = requireGoogleConfig();
      const tokenResponse = await fetch("https://oauth2.googleapis.com/token", {
        method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({
          client_id: clientId, client_secret: clientSecret, code, code_verifier: state.verifier,
          redirect_uri: redirectUri, grant_type: "authorization_code",
        }),
      });
      if (!tokenResponse.ok) return response.status(502).json({ error: "Google Gmail authorization exchange failed." });
      const token = await tokenResponse.json() as GoogleTokenResponse;
      const scopes = (token.scope || "").split(/\s+/).filter(Boolean);
      if (!token.access_token || !token.refresh_token || !scopes.includes(GMAIL_READONLY_SCOPE) ||
          scopes.some((scope) => GMAIL_WRITE_SCOPES.has(scope))) {
        return response.status(400).json({ error: "Google did not grant read-only Gmail access, or the returned grant includes a write-capable Gmail scope. Revoke the old grant and reconnect." });
      }
      const profileResponse = await fetch("https://openidconnect.googleapis.com/v1/userinfo", {
        headers: { Authorization: `Bearer ${token.access_token}` },
      });
      if (!profileResponse.ok) return response.status(502).json({ error: "Google mailbox identity could not be verified." });
      const profile = await profileResponse.json() as { email?: string; email_verified?: boolean };
      if (profile.email_verified !== true || !profile.email) {
        return response.status(403).json({ error: "A verified Google mailbox identity is required." });
      }
      const encrypted = encryptRefreshToken(token.refresh_token);
      const mailbox = mailboxKey(profile.email);
      await withOwner(identity.ownerId, async (tx) => {
        const previousResult = await tx.execute(sql`SELECT mailbox_key FROM buddy_gmail_connections
          WHERE owner_id = ${identity.ownerId} AND revoked_at IS NULL FOR UPDATE`);
        const previous = resultRows(previousResult as QueryResult<{ mailbox_key: string }>)[0];
        if (previous && previous.mailbox_key !== mailbox) {
          await tx.execute(sql`DELETE FROM buddy_gmail_sync_notifications
            WHERE owner_id = ${identity.ownerId} AND mailbox_key = ${previous.mailbox_key}`);
          await tx.execute(sql`DELETE FROM buddy_gmail_processed_threads
            WHERE owner_id = ${identity.ownerId} AND mailbox_key = ${previous.mailbox_key}`);
          await tx.execute(sql`DELETE FROM buddy_gmail_sync_state
            WHERE owner_id = ${identity.ownerId} AND mailbox_key = ${previous.mailbox_key}`);
          await tx.execute(sql`DELETE FROM buddy_gmail_triage_results
            WHERE owner_id = ${identity.ownerId} AND mailbox_key = ${previous.mailbox_key}`);
        }
        await tx.execute(sql`INSERT INTO buddy_gmail_connections
          (owner_id, mailbox_key, refresh_token_ciphertext, refresh_token_iv, refresh_token_tag, scopes, content_consent_at, connected_at, updated_at, revoked_at)
          VALUES (${identity.ownerId}, ${mailbox}, ${encrypted.ciphertext}, ${encrypted.iv}, ${encrypted.tag}, ${scopes}, NOW(), NOW(), NOW(), NULL)
          ON CONFLICT (owner_id) DO UPDATE SET
            mailbox_key = EXCLUDED.mailbox_key,
            refresh_token_ciphertext = EXCLUDED.refresh_token_ciphertext,
            refresh_token_iv = EXCLUDED.refresh_token_iv,
            refresh_token_tag = EXCLUDED.refresh_token_tag,
            scopes = EXCLUDED.scopes, content_consent_at = NOW(), connected_at = NOW(), updated_at = NOW(), revoked_at = NULL, reauth_required_at = NULL`);
      });
      return response.redirect("/buddy.html?gmail=connected");
    } catch (error) {
      console.error("[gmail-oauth] connection failed", error instanceof Error ? error.message : "unknown");
      return response.status(503).json({ error: "Gmail connection could not be saved. Check the server-side Gmail configuration." });
    }
  });

  app.get("/api/gmail/triage", apiLimit, async (request: Request, response: Response) => {
    const identity = getAuthenticatedOAuthIdentity(request);
    if (!identity) return response.status(401).json({ error: "Authentication required." });
    response.setHeader("Cache-Control", "no-store, private");
    try {
      const connection = await withOwner(identity.ownerId, async (tx) => {
        const result = await tx.execute(sql`SELECT mailbox_key FROM buddy_gmail_connections
          WHERE owner_id=${identity.ownerId} AND revoked_at IS NULL LIMIT 1`);
        return resultRows(result as QueryResult<{ mailbox_key: string }>)[0];
      });
      if (!connection) return response.json({ results: [] });
      const result = await withOwner(identity.ownerId, async (tx) => tx.execute(sql`SELECT
        thread_id, latest_message_id, intent, payload_ciphertext, payload_iv, payload_tag,
        confidence, audit_sha256, created_at
        FROM buddy_gmail_triage_results
        WHERE owner_id=${identity.ownerId} AND mailbox_key=${connection.mailbox_key}
        ORDER BY created_at DESC LIMIT 100`));
      const rows = resultRows(result as QueryResult<{
        thread_id: string; latest_message_id: string; intent: string;
        payload_ciphertext: string; payload_iv: string; payload_tag: string;
        confidence: number; audit_sha256: string; created_at: Date;
      }>).map((row) => ({
        thread_id: row.thread_id,
        latest_message_id: row.latest_message_id,
        intent: row.intent,
        ...decryptTriagePayload(identity.ownerId, connection.mailbox_key, row) as { executive_summary: string; action_items: unknown[] },
        confidence: row.confidence,
        audit_sha256: row.audit_sha256,
        created_at: row.created_at,
      }));
      return response.json({ results: rows });
    } catch {
      return response.status(503).json({ error: "Gmail triage results are unavailable." });
    }
  });

  app.post("/api/internal/gmail/worker/connection", workerLimit, async (request: Request, response: Response) => {
    response.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(request)) return response.status(401).json({ error: "Worker authentication failed." });
    try {
      const ownerId = String(request.body?.ownerId ?? "");
      if (!OWNER_ID.test(ownerId)) return response.status(400).json({ error: "Invalid owner identity." });
      const row = await withOwner(ownerId, async (tx) => {
        const result = await tx.execute(sql`SELECT mailbox_key, scopes, reauth_required_at
          FROM buddy_gmail_connections WHERE owner_id=${ownerId} AND revoked_at IS NULL LIMIT 1`);
        return resultRows(result as QueryResult<{ mailbox_key: string; scopes: string[]; reauth_required_at: Date | null }>)[0];
      });
      if (!row) return response.status(404).json({ error: "Gmail connection missing." });
      if (row.reauth_required_at) return response.status(409).json({ error: "Gmail reauthorization required." });
      if (!Array.isArray(row.scopes) || !row.scopes.includes(GMAIL_READONLY_SCOPE) ||
          row.scopes.some((scope) => GMAIL_WRITE_SCOPES.has(scope))) {
        return response.status(409).json({ error: "Gmail connection is not read-only." });
      }
      return response.json({ connection: { mailbox_key: row.mailbox_key, granted_scopes: row.scopes } });
    } catch {
      return response.status(503).json({ error: "Gmail worker connection lookup failed." });
    }
  });

  app.post("/api/internal/gmail/worker/access-token", workerLimit, async (request: Request, response: Response) => {
    response.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(request)) return response.status(401).json({ error: "Worker authentication failed." });
    try {
      const ownerId = String(request.body?.ownerId ?? "");
      if (!OWNER_ID.test(ownerId)) return response.status(400).json({ error: "Invalid owner identity." });
      const accessToken = await getGmailAccessToken(ownerId);
      return response.json({ accessToken });
    } catch {
      return response.status(409).json({ error: "Gmail access token unavailable; owner reauthorization may be required." });
    }
  });

  app.post("/api/internal/gmail/worker/triage-result", workerLimit, async (request: Request, response: Response) => {
    response.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(request)) return response.status(401).json({ error: "Worker authentication failed." });
    try {
      const ownerId = String(request.body?.ownerId ?? "");
      const mailboxKeyValue = String(request.body?.mailboxKey ?? "");
      const threadId = String(request.body?.threadId ?? "");
      const latestMessageId = String(request.body?.latestMessageId ?? "");
      const intent = String(request.body?.intent ?? "");
      const summary = request.body?.executiveSummary;
      const items = request.body?.actionItems;
      const confidence = Number(request.body?.confidence);
      const auditHash = String(request.body?.auditSha256 ?? "");
      const allowedIntents = new Set(["Action-Required", "Scheduling", "Invoices-Receipts", "Leads", "Waiting-On", "Newsletter", "Personal", "Spam-Risk", "Needs-Review"]);
      if (!OWNER_ID.test(ownerId) || !/^[a-f0-9]{64}$/.test(mailboxKeyValue) ||
          !/^[A-Za-z0-9_-]{1,256}$/.test(threadId) || !/^[A-Za-z0-9_-]{1,256}$/.test(latestMessageId) ||
          !allowedIntents.has(intent) || typeof summary !== "string" || !summary.trim() || summary.length > 2000 ||
          !Array.isArray(items) || items.length > 20 || !Number.isFinite(confidence) || confidence < 0 || confidence > 1 ||
          !/^[a-f0-9]{64}$/.test(auditHash)) return response.status(400).json({ error: "Invalid minimized Gmail triage receipt." });
      const actionItems = items.map((item: any) => {
        if (!item || typeof item.summary !== "string" || !item.summary.trim() || item.summary.length > 500) {
          throw new Error("invalid_action_item");
        }
        return {
          summary: item.summary.trim(),
          due_date: typeof item.due_date === "string" ? item.due_date.slice(0, 40) : null,
          amount: typeof item.amount === "string" ? item.amount.slice(0, 40) : null,
          currency: typeof item.currency === "string" ? item.currency.slice(0, 8) : null,
        };
      });
      const encrypted = encryptTriagePayload(ownerId, mailboxKeyValue, {
        executive_summary: summary.trim(),
        action_items: actionItems,
      });
      const activeConnection = await withOwner(ownerId, async (tx) => {
        const result = await tx.execute(sql`SELECT 1 FROM buddy_gmail_connections
          WHERE owner_id=${ownerId} AND mailbox_key=${mailboxKeyValue}
            AND revoked_at IS NULL AND reauth_required_at IS NULL LIMIT 1`);
        return resultRows(result as QueryResult<{ "?column?": number }>).length === 1;
      });
      if (!activeConnection) return response.status(409).json({ error: "Gmail mailbox is not active for this owner." });
      const saved = await withOwner(ownerId, async (tx) => {
        const result = await tx.execute(sql`INSERT INTO buddy_gmail_triage_results
          (owner_id, mailbox_key, thread_id, latest_message_id, intent, payload_ciphertext, payload_iv, payload_tag, confidence, audit_sha256)
          SELECT ${ownerId}, ${mailboxKeyValue}, ${threadId}, ${latestMessageId}, ${intent},
            ${encrypted.ciphertext}, ${encrypted.iv}, ${encrypted.tag}, ${confidence}, ${auditHash}
          WHERE EXISTS (SELECT 1 FROM buddy_gmail_connections
            WHERE owner_id=${ownerId} AND mailbox_key=${mailboxKeyValue} AND revoked_at IS NULL AND reauth_required_at IS NULL)
          ON CONFLICT (owner_id, mailbox_key, thread_id, latest_message_id) DO NOTHING
          RETURNING id`);
        return resultRows(result as QueryResult<{ id: number }>).length === 1;
      });
      if (!saved) return response.status(200).json({ stored: true, duplicate: true });
      return response.status(201).json({ stored: true, duplicate: false });
    } catch {
      return response.status(400).json({ error: "Gmail triage receipt could not be validated or stored." });
    }
  });

  app.post("/api/internal/gmail/worker/watch-renew", workerLimit, async (request: Request, response: Response) => {
    response.setHeader("Cache-Control", "no-store");
    if (!workerAuthorized(request)) return response.status(401).json({ error: "Worker authentication failed." });
    try {
      const ownerId = String(request.body?.ownerId ?? "");
      if (!OWNER_ID.test(ownerId)) return response.status(400).json({ error: "Invalid owner identity." });
      const watch = await setupGmailWatch(ownerId);
      return response.json({ renewed: true, expiration: watch.expiration });
    } catch {
      return response.status(503).json({ error: "Gmail watch renewal failed." });
    }
  });

  app.post("/api/gmail/watch", apiLimit, async (request, response) => {
    const identity = getAuthenticatedOAuthIdentity(request);
    if (!identity) return response.status(401).json({ error: "Authentication required." });
    if (!isSameOriginRequest(request)) return response.status(403).json({ error: "Same-origin request required." });
    try {
      const watch = await setupGmailWatch(identity.ownerId);
      return response.status(201).json({ enabled: true, expiration: watch.expiration });
    } catch {
      return response.status(503).json({ error: "Gmail push watch could not be configured. Verify the Pub/Sub topic and Gmail publisher grant." });
    }
  });

  app.post("/api/gmail/disconnect", apiLimit, async (request, response) => {
    const identity = getAuthenticatedOAuthIdentity(request);
    if (!identity) return response.status(401).json({ error: "Authentication required." });
    if (!isSameOriginRequest(request)) return response.status(403).json({ error: "Same-origin request required." });
    try {
      const row = await withOwner(identity.ownerId, async (tx) => {
        const result = await tx.execute(sql`SELECT mailbox_key, refresh_token_ciphertext, refresh_token_iv, refresh_token_tag
          FROM buddy_gmail_connections WHERE owner_id = ${identity.ownerId} AND revoked_at IS NULL LIMIT 1`);
        return resultRows(result as QueryResult<{ mailbox_key: string; refresh_token_ciphertext: string; refresh_token_iv: string; refresh_token_tag: string }>)[0];
      });
      if (!row) return response.json({ disconnected: true });
      const refreshToken = decryptRefreshToken(row.refresh_token_ciphertext, row.refresh_token_iv, row.refresh_token_tag);
      const revoke = await fetch("https://oauth2.googleapis.com/revoke", {
        method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ token: refreshToken }),
      });
      if (!revoke.ok) return response.status(502).json({ error: "Google token revocation failed; the local connection was retained for a safe retry." });
      await withOwner(identity.ownerId, async (tx) => {
        await tx.execute(sql`DELETE FROM buddy_gmail_sync_notifications
          WHERE owner_id = ${identity.ownerId} AND mailbox_key = ${row.mailbox_key}`);
        await tx.execute(sql`DELETE FROM buddy_gmail_processed_threads
          WHERE owner_id = ${identity.ownerId} AND mailbox_key = ${row.mailbox_key}`);
        await tx.execute(sql`DELETE FROM buddy_gmail_sync_state
          WHERE owner_id = ${identity.ownerId} AND mailbox_key = ${row.mailbox_key}`);
        await tx.execute(sql`DELETE FROM buddy_gmail_connections WHERE owner_id = ${identity.ownerId}`);
      });
      return response.json({ disconnected: true });
    } catch {
      return response.status(503).json({ error: "Gmail could not be disconnected safely." });
    }
  });
}
