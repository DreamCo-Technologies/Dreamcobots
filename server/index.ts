import express, { type Request, Response, NextFunction } from "express";
import { serveStatic } from "./static";
import { createServer } from "http";
import { attachRequestIdToErrors, observeRequests, sendReadiness } from "./observability";
import { buildRuntimeMode, createRouteRuntimeStatus } from "./runtime-status";

const app = express();
const httpServer = createServer(app);
const processStartedAt = Date.now();
const routeRuntime = createRouteRuntimeStatus();

declare module "http" {
  interface IncomingMessage {
    rawBody: unknown;
  }
}

async function initStripe() {
  if (!process.env.STRIPE_SECRET_KEY && !process.env.STRIPE_LIVE_SECRET_KEY) {
    console.warn('Stripe secrets are not configured; billing routes will remain unavailable.');
    return;
  }

  try {
    const [{ getUncachableStripeClient }, { seedStripeProducts }] = await Promise.all([
      import('./stripeClient'),
      import('./seed-stripe-products'),
    ]);
    await getUncachableStripeClient();
    console.log('Stripe client configured.');

    seedStripeProducts()
      .then(() => console.log('Stripe products ready'))
      .catch((err: any) => console.warn('Stripe product seeding skipped:', err.message));
  } catch (error) {
    console.error('Failed to initialize Stripe:', error);
  }
}

app.get('/api/health', (_req, res) => {
  const stripeConfigured = Boolean(process.env.STRIPE_SECRET_KEY || process.env.STRIPE_LIVE_SECRET_KEY);
  const stripeWebhookConfigured = Boolean(process.env.STRIPE_WEBHOOK_SECRET);
  const databaseConfigured = Boolean(process.env.DATABASE_URL);
  const openaiConfigured = Boolean(
    process.env.AI_INTEGRATIONS_OPENAI_API_KEY ||
    process.env.OPENAI_API_KEY ||
    process.env.OPENAI_ADMIN_KEY
  );
  const routeRuntimeSnapshot = routeRuntime.snapshot();
  res.status(200).json({
    ok: true,
    service: 'dreamco-buddy',
    environment: process.env.NODE_ENV || 'development',
    uptimeSeconds: Math.floor((Date.now() - processStartedAt) / 1000),
    stripeConfigured,
    stripeWebhookConfigured,
    databaseConfigured,
    openaiConfigured,
    configurationReady: stripeConfigured && stripeWebhookConfigured && databaseConfigured && openaiConfigured,
    runtimeMode: buildRuntimeMode(databaseConfigured, routeRuntimeSnapshot),
    routeRuntimeInitialized: routeRuntimeSnapshot.initialized,
    routeRuntimeFailure: routeRuntimeSnapshot.failureCode,
    timestamp: new Date().toISOString(),
  });
});


app.post(
  '/api/stripe/webhook',
  express.raw({ type: 'application/json' }),
  async (req, res) => {
    const signature = req.headers['stripe-signature'];
    if (!signature) {
      return res.status(400).json({ error: 'Missing stripe-signature' });
    }

    try {
      const { WebhookHandlers } = await import('./webhookHandlers');
      const sig = Array.isArray(signature) ? signature[0] : signature;
      if (!Buffer.isBuffer(req.body)) {
        console.error('STRIPE WEBHOOK ERROR: req.body is not a Buffer');
        return res.status(500).json({ error: 'Webhook processing error' });
      }

      const event = await WebhookHandlers.processWebhook(req.body as Buffer, sig);
      res.status(200).json({ received: true, eventId: event.id, eventType: event.type });
    } catch (error: any) {
      console.error('Webhook error:', error.message);
      res.status(400).json({ error: 'Webhook processing error' });
    }
  }
);

const standardJsonBodyParser = express.json({
  verify: (req, _res, buf) => {
    req.rawBody = buf;
  },
});

// The voice endpoint owns its parser and authentication middleware. Skip the
// global 100 KB JSON parser so OAuth is checked before its bounded 50 MB parser.
app.use((req, res, next) => {
  // These routes install bounded parsers only after their own auth middleware.
  if (/^\/api\/conversations\/\d+\/voice$/.test(req.path) || req.path === "/api/buddy/analyze-image") return next();
  return standardJsonBodyParser(req, res, next);
});

const standardUrlEncodedBodyParser = express.urlencoded({ extended: false });
app.use((req, res, next) => {
  if (req.path === "/api/buddy/analyze-image") return next();
  return standardUrlEncodedBodyParser(req, res, next);
});
app.use(observeRequests());
app.use(attachRequestIdToErrors());

app.get('/api/ready', async (_req, res) => {
  const routeRuntimeSnapshot = routeRuntime.snapshot();
  let databaseHealthy = false;
  if (process.env.DATABASE_URL && routeRuntimeSnapshot.initialized) {
    try {
      const { pool } = await import("./db");
      await pool.query("SELECT 1");
      databaseHealthy = true;
    } catch {
      databaseHealthy = false;
    }
  }
  sendReadiness(res, routeRuntimeSnapshot, databaseHealthy);
});

export function log(message: string, source = "express") {
  const formattedTime = new Date().toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
  });

  console.log(`${formattedTime} [${source}] ${message}`);
}

(async () => {
  await initStripe();

  try {
    const { registerRoutes } = await import("./routes");
    await registerRoutes(httpServer, app);
    routeRuntime.markInitialized();
    console.log("DreamCo full route runtime initialized.");
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : String(error);
    routeRuntime.markUnavailable();
    console.warn(`DreamCo full route runtime unavailable; health/static mode remains available: ${message}`);
  }

  app.use((err: any, _req: Request, res: Response, next: NextFunction) => {
    const status = err.status || err.statusCode || 500;
    const message = err.message || "Internal Server Error";

    console.error("Internal Server Error:", err);

    if (res.headersSent) {
      return next(err);
    }

    return res.status(status).json({ message });
  });

  // CI readiness probes can exercise the real HTTP route without requiring
  // a production frontend build or a development Vite server.
  if (process.env.DREAMCO_DISABLE_STATIC !== "1") {
    if (process.env.NODE_ENV === "production") {
      serveStatic(app);
    } else {
      const { setupVite } = await import("./vite");
      await setupVite(httpServer, app);
    }
  }

  const port = parseInt(process.env.PORT || "5000", 10);
  const host = process.env.HOST || "0.0.0.0";
  httpServer.listen(
    {
      port,
      host,
      reusePort: host !== "127.0.0.1",
    },
    () => {
      log(`serving on ${host}:${port}`);
    },
  );

  if (process.env.DREAMCO_DISABLE_AUTO_SYNC !== "1") {
    import("./github-sync")
      .then(({ scheduleAutoSync }) => {
        scheduleAutoSync();
      })
      .catch((error: unknown) => {
        const message = error instanceof Error ? error.message : String(error);
        console.warn(`GitHub auto-sync scheduler unavailable: ${message}`);
      });
  }
})();
